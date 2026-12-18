# AD-1426 S4 (#2074): armed, the crew can ask whether other crew members' memories corroborate a claim and who holds them, by callsign and department, without their content

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-17 (oracle run; Revision 1 at the end)
**Amended by:** the orchestrator (main session), 2026-12-18 (review round 1, a size finding: one redundant line deleted from the test file of section 7; Revision 2 note at the end)
**Status:** drafted; **oracle executed** (section 19, Revision 1). What the oracle could not run is listed in section 19, "Not run here". **Owning issue:** #2074 (AD-1426), a slice of epic #2073 (AD-1425). The PR refers to it with `Refs #2074`.
**Base:** origin/main `19bab3ec4f8c98107b1c115591b27baf7524e675` (2026-12-17, S1 and S2 merged). Every line anchor below is from that tree. S3 (`prompts/ad-1426-s3-*`, drafted beside this one) is applied first; it shares only `PROGRESS.md`, `DECISIONS.md` and the regenerated ledger pair with S4 (and, if S3 also edits them, the two shared-text anchors of Sections 7 and 8: see section 5). S4's tracker blocks anchor on line 1 of `PROGRESS.md` and on the Era V heading of `DECISIONS.md`; an entry S3 inserts below either anchor leaves it matching once.
**Number:** AD-1426, the Captain's allocation in the title of #2074. No new number; `scripts/ad_ceiling.py` was not run (nothing is allocated).
**Kind and severity:** new capability behind the existing flag. With `belief_revision.enabled` off (the default) nothing is registered and the dispatcher offers nothing new. Armed, crew in six departments may call a read tool; it writes to no store and moves no confidence, recall weight or trust value.
**License posture:** no new dependency; all code is ProbOS's own.
**Dependencies:** S1 (PR #2179) and S2 (PR #2187), both merged. Independent of S3.
**Size** (measured, section 19): 337 production and data lines added (the new module, 249 lines; +88 -32 in 7 files) and 420 test lines (the new file, 414; +6 -3 in one existing test file), plus 1 regenerated line in `docs/development/config-reference.md` and 2 in `docs/development/config-facade-baseline.yaml`: about 757 before the trackers, over the 600-line guide. Kept as one slice: the test file is most of the excess, and its three store-backed cases (C1 field by field, C2 the executor, C3 the boot) are what show the privacy, identity and wiring properties; a split would land the tool without them.
**Estimated tests:** 9 functions, 26 collected cases, in one new file; `tests/test_ad1356_s2_tool_effect_table.py` keeps its count. None removed.
**Line endings:** every edited tracked file is `i/lf w/crlf` (`git ls-files --eol`, 12 files, section 16). Match after normalising. New text is ASCII except the moved summary line of Section 2, whose em dash (U+2014) is the base's own byte sequence and is kept.
**Scope:** S4 only: the tool, its registration, its offer, its tier, the summary extraction, the two keyword changes to `check_corroboration`. One Builder milestone, one review round per the orchestrator's rules, one gate.

## 0. What S1 decided, cited and not re-decided

From `prompts/ad-1426-s1-belief-shadow-ledger.md`, section 1, the **S4** paragraph (line 69), re-verified at `19bab3ec`:

| S1 decision | Where it lives now |
|---|---|
| Module `tools/corroboration_tool.py`, modelled on `drill_query` | `tools/drill_query_tool.py:36` (`TOOL_ID`), `:365-389` (`register_drill_query_tool`) |
| Registered in `ProbOSRuntime.start` only while `belief_revision.enabled` is true | `config_models/knowledge.py:427-436`; registration site, section 0 change below |
| Listed in `_GATED_TOOL_IDS`; offered like `drill_query` | `cognitive/agentic_dispatch.py:152-159`, `:3701-3712`, `:3833` |
| Read-only in plan mode and in the effect table | `cognitive/agent_mode.py:68-85` (`:80`), `tools/effect_tiers.py:29-38` |
| Grant: the six crew departments, ensign upward, as `drill_query` | `drill_query_tool.py:42-44`, `:382-388` |
| One `check_corroboration` call; a pure formatter extracted from `get_verification_context`, which then calls it | `cognitive/social_verification.py:337`, `:701-732` |
| Returns `is_corroborated`, `corroboration_score`, `corroborating_agent_count`, `independent_anchor_count`, `cascade_risk`, the holders and their departments | `social_verification.py:26-41` |
| A holder is a callsign: `matching_agents` holds ids, despite the field comment | `:405-407` (ids), `:39` (the comment) |
| Never returns episode content, episode ids or `anchor_summary` | `:481-489` (`anchor_summary`), `:66-69` and `:299-306` (ancestry ids) |
| A sentinel test over peers' `user_input` and `reflection` | C1 (section 7), widened to every field (rule j) |

**Two S1 plans are changed here, with the reasons.**
1. **Registration point.** S1 placed it beside `drill_query` (`runtime.py:3826-3833`). That is after `finalize_startup` (`runtime.py:3788`), which starts the proactive loop (`startup/finalize.py:4773`), so agent turns run before the tool exists. S4 registers it just before Phase 8 (`runtime.py:3785`), after every input it needs: `callsign_registry` (`:766`), `identity_registry` (`:2916`), `_social_verification` (`:3145`), `tool_registry` (`:3503`), `ontology` (`:3581`). C3 checks this on the real startup function.
2. **Holder identity.** S1 said "resolve each id to its callsign through the registry". The agent registry is keyed by slot id. An episode carries the sovereign id (`episodic.py:472-478`) or, when stored before the certificate or by a group fan-out, the slot id (`social_verification.py:79-83`). So the tool names a holder through the identity registry: the certificate, by sovereign id (`identity.py:773`) or by slot id (`:787`), gives the agent type. The callsign registry gives the live callsign (`crew_profile.py:780-782`), and the ontology, then the standing orders, give the department (the order `agentic_dispatch.py:556-560` reads them in). The same two-id fact changes the service: section 3, "Identity".

## 1. Interface (named first)

| Item | Value |
|---|---|
| Tool | `probos.tools.corroboration_tool.CorroborationQueryTool` (new); id `corroboration_query`; `ToolType.INFRA_SERVICE` |
| Parameter | `claim`: a `str`, trimmed, 1 to `MAX_CLAIM_CHARS` = 500 characters. No other parameter |
| Answer | text lines (section 3) and `metadata`: `is_corroborated`, `corroboration_score`, `corroborating_agent_count`, `independent_anchor_count`, `cascade_risk`, `holders` (list of `{callsign, department}`), `unnamed_holders` |
| Errors | `corroboration_query_invalid: ...` (the caller's: `UNKNOWN_PARAMETER`, `INVALID_CLAIM`); `corroboration_query could not run: ...` (`NO_ASKER`, `UNAVAILABLE`) |
| Registration | `register_corroboration_tool(tool_registry, *, enabled, service, identity_registry, callsign_registry, ontology) -> bool` |
| Constants | `TOOL_ID`, `MAX_CLAIM_CHARS = 500`, `RECALL_K = 10`, `DEPARTMENTS`, `RANK_PERMISSIONS` (equal to `drill_query`'s), `PRIVACY_NOTE` and the four error texts |
| Service | `SocialVerificationService.check_corroboration(..., identity_registry: Any = None)` (new keyword); module functions `_holder_key(agent_id, identity_registry) -> str` and `verification_summary(result) -> str` (new; the latter is the extracted formatter) |
| Offer | `_GATED_TOOL_IDS` gains the id; `WorkItemAgenticExecutor._run_reserved` gains a `corroboration_ids` block and adds it to `tool_ids` |
| Tier | `ROUTINE_TOOL_IDS` and `PLAN_MODE_TOOL_IDS` gain the id (so `LOOKUP_TOOL_IDS`, `earlier_lookup.py:42`, does too) |
| Settings | none new. The description of `belief_revision.enabled` names the tool; the config reference and facade baseline are regenerated |

## 2. Problem

| Item | Evidence (main `19bab3ec`) | Defect |
|---|---|---|
| The corroboration check has no production caller | `social_verification.py:349-352` (BF-920 docstring); section 17, A1 and A2 | Design point 2 of #2074: an agent cannot ask whether a claim is corroborated |
| The requester is left out under one id only | `:362-366` (`requesting_agent_id not in ep.agent_ids`) | A crew member's episodes carry its sovereign id or its slot id (`:79-83`); the dispatcher passes the slot id (`tools/registry.py:496`). Its own memories stored under the other id would corroborate its own claim |
| A holder is counted once per stored id | `:405-407`, `:421`, `:448` | An agent with episodes under both ids counts twice in `corroborating_agent_count` and in the score's agent ratio |
| `matching_agents` is commented "Callsigns" | `:39` | It holds ids (`:405-407`) |

## 3. Solution (the decision; the conditions are stated here and in the docstrings only)

- **The tool.** `invoke` refuses an undeclared parameter (`UNKNOWN_PARAMETER`) and a claim that is not a `str` or is empty or longer than 500 characters after trimming (`INVALID_CLAIM`). Both errors carry the caller's mark (`tools/protocol.py:97`, `:106-115`). It also refuses a call whose context has no non-empty `str` `agent_id` (`NO_ASKER`, no mark: `ToolRegistry.check_and_invoke` always sets it, `registry.py:495-501`). Every refusal returns before the service is called. Otherwise it makes one `check_corroboration(asker, claim, k=RECALL_K, identity_registry=...)` call and names the holders. A raised `Exception` is logged as a warning and gives `UNAVAILABLE`, which says the answer is no answer about the claim. `CancelledError` propagates.
- **The answer** (an example: C1's):
  ```
  Corroboration of your claim in other crew members' memories: the check read up to 10 crew memories nearest to the claim, yours among them, and left yours out.
  [VERIFIED: 3 crew independently observed this across 3 departments]
  Corroborated: yes (score 0.71).
  Memories with an independent anchor: 4. Cascade risk (an echo without independent evidence): no.
  Holders: Bones (medical), Scotty (engineering).
  Holders with no callsign on record, not named: 1.
  What they remember is not shown (AD-567f); ask a holder directly to learn more.
  ```
  (The score is illustrative: C1's measured score was 0.765, with 4 independently anchored memories (P4). C1 pins the lines that do not depend on embedding scores.)
- **Privacy (A3; rule j, field by field).** AD-567f is the authority: "agents learn WHETHER corroborating evidence exists and WHO has it, but never see other agents' episode content" (`social_verification.py:7-8`, `:323-324`). What the tool does with each field:

  | Field | Holds | The tool |
  |---|---|---|
  | `CorroborationResult.query`, `requesting_agent_id` | the asker's own claim and id | not shown |
  | `corroborating_agent_count`, `independent_anchor_count`, `corroboration_score`, `is_corroborated`, `cascade_risk` | aggregates | shown |
  | `total_matching_episodes`, `anchor_independence_score` | aggregates | not shown (not in S1's list; the first is a count of peers' memories) |
  | `matching_agents` | holder ids (sovereign or slot) | each shown only as callsign and department; an id with no certificate or no callsign is counted, not shown |
  | `matching_departments` | anchor departments | shown only as their number, in the summary line |
  | `anchor_summary.shared_channels` | channel names, `dm` and `captain_chat` among them (`types.py:542`, `routers/chat.py:846`) | not read |
  | `anchor_summary.unique_participants` | callsigns of the people in peers' conversations (`types.py:547`) | not read |
  | `anchor_summary.provenance_validation` (`ProvenanceValidationResult`) | pair counts and `ancestry_details` with episode ids (`:66`, `:299-306`) | not read |
  | `anchor_summary` time span, origins, anomaly count | aggregates | not read |
  | the summary line (`verification_summary`) | the count and the number of departments | shown |
  | `ToolResult.metadata` | the shown figures and `{callsign, department}` pairs | no id, text or channel |

  The answer text is built only from the shown fields (`_answer`, `_metadata`); C1 plants a marker in every peer field (text, reflection, episode id, channel id, thread, participant, trigger) and checks that the serialised output and metadata hold no marker, no holder id and no birth callsign. Mutants T5 and T7 to T10 and V1 to V3 are its leak paths.
  **Outside the tool's answer:** when the claim is corroborated, the service emits its AD-567f `corroboration_verified` event with the asker's id, the first 100 characters of the asker's claim, the holder ids (an id with no certificate among them) and the two scores (`:526-542`; payload keys measured by P5: `requesting_agent`, `claim_preview`, `corroborating_agents`, `corroboration_score`, `anchor_independence_score`), and a recall may emit AD-607a's anomaly events with an episode id (`episodic.py:1593-1597`). These go to the runtime's event emitter (`startup/cognitive_services.py:748`), not to the asking agent's turn. No code in `src` subscribes to `corroboration_verified` (section 17, A4), and `events.db` does not persist it: it is in AD-1195's `GRANDFATHERED` set, which has no declared persistence class (`event_persistence.py:119`, `:211`).
- **Holders and private conversations (rule j: a decision for the Captain before arming, not before merging).** A holder's name tells the asker that the named peer holds a memory matching the claim: recall similarity at or above the memory's relevance threshold (`episodic.py:3634`), and anchor confidence at or above `corroboration_min_confidence` (`social_verification.py:369-375`). The tool does not say which conversation it came from. It may come from a direct message, including one with the Captain (anchor channel `dm`, `cognitive/dm/reply_pipeline.py:2650`; `captain_chat`, `routers/chat.py:846`), or from a Ward Room DM channel, whose episodes are anchored as Ward Room episodes. Measured (P8, the real `WardRoomService` DM path): a DM thread and its reply are stored as one episode each, under the author's sovereign id only, with anchor `channel` `ward_room`, `channel_id` the DM channel's id, `participants` the author's callsign only and `source_origin_id` `wr-thread:<id>` or `wr-post:<id>`; no anchor says the channel is a DM (the reply's text holds the channel name `dm-...`). The global `EpisodicMemory.recall` returned both to a third agent's query, and the tool, asked by that agent, answered `Holders: Bones (medical), Scotty (engineering).`: both parties of the DM. AD-567f's text and #2074 design point 2 ("who holds it") both permit naming the holder. Neither addresses private conversations, and BF-923's metric reads keep a DM "private to its two parties" (`tests/test_bf923_episodic_recall_callers.py:363-394`). S4 builds what the issue states: holders from every channel, no channel shown. That exposes nothing while the flag is off, and arming is already the Captain's decision. **Decision for the Captain, before arming:** (A, recommended) a follow-on slice makes private-conversation memories count toward no holder and no score, filtering on the Ward Room channel type (read through the anchor's `channel_id`, since P8 shows the anchor itself says `ward_room`) and the chat anchors (`dm`, `captain_chat`) rather than one anchor string; (B) keep AD-567f as written. Why A: a holder's name is a fact about a private conversation; Collaborative Memory's two-tier design keeps a private fragment out of every other agent's read view (section 18).
- **Identity (rule l).** The asker's id is the slot id the dispatcher passes (`registry.py:496`; the identity resolution at `agentic_dispatch.py:3057-3063` keeps it). Given `identity_registry`, `check_corroboration` leaves out every episode that carries any of BF-963's `_owner_keys` for that id (the slot id and the sovereign id it maps to, `social_verification.py:76-93`). It also counts each holder under `_holder_key`, the sovereign id its slot maps to. Without the keyword, which is every existing caller, both steps are as at the base (`frozenset({requesting_agent_id}).isdisjoint(ids)` is `requesting_agent_id not in ids` for a list of `str`, and `_holder_key(aid, None)` is `aid`). C1 plants the asker's memories under both ids and Bones's under both.
- **Failure semantics (question 2).**

  | Case | Result |
  |---|---|
  | `belief_revision.enabled` off | not registered (`register_corroboration_tool` returns False); not offered (`registry.get` is None at the offer); a call the model names anyway is refused by the loop because it was not offered (BF-965, `agentic_dispatch.py:3846-3848`); a direct registry call gets `Tool 'corroboration_query' not found` (`registry.py:417-418`). C2, C3 |
  | `runtime._social_verification` is None (`social_verification.enabled` off, or its construction raised, `cognitive_services.py:741-750`) | not registered, so the same as off |
  | The episodic memory is unavailable (None, so `recall` raises) | `UNAVAILABLE` and a warning |
  | The memory has not started or is empty | `recall` returns `[]` (`episodic.py:3583-3591`); the answer is "not corroborated, holders none". Not distinguished: the runtime starts the memory before the proactive loop (blind spot 4) |
  | `check_corroboration` raises | `UNAVAILABLE`, warning with the asker's id, no mark. C6 |
  | Slow | no time bound (rule g, below) |
  | No certificate or no callsign for a holder id | counted in "Holders with no callsign on record, not named: n" |
  | Empty, blank, over-long or non-`str` claim; extra parameter | `INVALID_CLAIM` / `UNKNOWN_PARAMETER`, no recall. C4, C5 |
  | No asking agent in the context | `NO_ASKER`, no recall. C5 |
- **Inputs (rule e).** `claim`: NaN, infinity, a 400-digit integer, `7`, `True`, a list, a dict and `None` are not `str`, so they are refused. `""` and whitespace are refused once trimmed. 501 and 10,000 characters are refused, not cut, because a cut claim is a different claim. Exactly 500 characters after trimming is accepted. The claim is passed trimmed and never echoed in the answer. `params` that is not a dict reads as `{}`, so the claim is missing and refused. `enabled` is read for truth; `register_corroboration_tool` refuses a None registry or service. All tested in C4, C5 and C8.
- **Cost and concurrency (rules f, g).** One call makes one `recall(claim, k=10)` (counted in C1, C2, C3 and C5). That is one embedding of the claim and one ChromaDB query of `min(k*3, count)` candidates, or `k*10` with AD-873 rerank on (`episodic.py:3596`), plus the AD-979c keyword search when hybrid recall is on (`:3673-3674`). The embedding and the query run synchronously on the event loop: `asyncio.wait_for` could not interrupt them, so the tool sets no time bound, and the 500-character cap and the fixed k bound the work. The rest of the check is quadratic in at most 10 episodes (`:224-251`, `:278-306`, `:425-444`). The tool keeps no state between calls, so concurrent calls each run their own recall (C5 counts 2 for 2). Measured cost (P2, a real `EpisodicMemory`, 20 calls each): median 10 to 17 ms, maximum 19 ms, with hybrid recall off, and median 14 to 23 ms, maximum 25 ms, with it on, at 200 and at 2,000 memories, for 20- and 500-character claims; one recall per call (40 for 40).
- **Wiring (rule d).** `ProbOSRuntime.start` registers before Phase 8 (section 0, change 1). The dispatcher reads the same registry (`agentic_dispatch.py:2991`, `runtime.tool_registry`) when it builds each turn's offer, so a turn offers the tool only after registration, and registration happens only when the flag is on. No path offers a tool that is not registered: the offer block checks `registry.get` first, and `_GATED_TOOL_IDS` drops a persisted Captain grant for the id (`agentic_dispatch.py:146-151`).
- **Trust and confidence.** The tool, the two service changes and the registration call no trust or confidence method (section 11 asks the reviewer to confirm by reading the diff).

**What the Captain sees and does after the merge (question 4).** Nothing changes: `belief_revision.enabled` is off, so the tool is not registered. Armed and restarted, the vessel log has `AD-1426 S4: corroboration_query registered for the six crew departments (belief_revision.enabled is on)`, and an agent in those departments, ensign upward, finds the tool in its list and gets answers like the example above. To check read-only, look for that log line, then for an agent's `corroboration_query` call in its tool trace. Before arming, the Captain takes the private-conversation decision above.

Heavier designs rejected:
- **A new setting**: `belief_revision.enabled` already gates the trial. A tool that names holders belongs to the same Captain decision.
- **Naming holders through `IdentityService`** (`identity_service.py:79-95`): it gives the same callsign, but by a method name the public-text scan rejects in new text (section 4). The identity registry's two lookups give the certificate directly.
- **A time bound** (`asyncio.wait_for`): it cannot interrupt the synchronous embedding and query (above).
- **Echoing the claim, `total_matching_episodes` or any `anchor_summary` field**: the first adds nothing the asker lacks. The others count or describe peers' memories (channels, participants, episode ids).
- **A larger k to make up for the asker's own memories**: it would make each call costlier, for a case the answer already states ("yours among them"; blind spot 2).

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2074.`. Subjects follow `#2074: <text> (Refs #2074)` and carry no `AD-` or `BF-` token.

1. **Contract.** Text: `Build prompt for the crew corroboration tool`. Path: `prompts/ad-1426-s4-corroboration-tool.md`.
2. **Apply** sections 6 and 7, then run section 8.
3. **Review** (section 11).
4. **Commits.**
   - **Code.** Text: `Armed, the crew can ask whether a claim is corroborated by other crew members' memories and who holds them`. Paths (12):
     - `src/probos/tools/corroboration_tool.py` (new)
     - `src/probos/cognitive/social_verification.py`
     - `src/probos/cognitive/agentic_dispatch.py`
     - `src/probos/cognitive/agent_mode.py`
     - `src/probos/tools/effect_tiers.py`
     - `src/probos/runtime.py`
     - `src/probos/config_models/knowledge.py`
     - `docs/development/config-profiles.yaml`
     - `docs/development/config-reference.md` (regenerated: `python -P scripts/gen_config_reference.py`)
     - `docs/development/config-facade-baseline.yaml` (regenerated: `python -P scripts/check_config_facade.py --update-baseline`)
     - `tests/test_ad1426_s4_corroboration_tool.py` (new)
     - `tests/test_ad1356_s2_tool_effect_table.py`
   - **Trackers.** Text: `Trackers: the crew corroboration tool`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `scripts/gen_ad_ledger.py` after P-T1 and P-T2, then `--check`).
5. **Gate** (section 10), then the PR (section 12).

Commit, tracker and PR text must not contain the substrings fix, clos or resolv in any case, nor any status word `scripts/gen_ad_ledger.py:126-132` matches (retired, abandoned, withdrawn, superseded, deferred, postponed, closed, shipped, staged, landed, open), in any case. New source and test text avoids the three substrings too. So the tool text says "nearest", not the word that holds "clos". The test file uses no `pytest.fixture` decorator and no `LogCaptureFixture` annotation (C6 annotates `caplog: Any`). No new line names `IdentityService`'s lookup method or `resolve_sovereign_id_from_slot`: `_owner_keys`, already in `social_verification.py`, wraps the latter.

## 5. Application: may and may not

- **May:** apply the blocks of sections 6 and 7; run the focused command, the preflight, the config-reference regeneration, `check_config_facade.py --update-baseline` then `--check`, the mutation campaign, the probes of section 19, `gen_ad_ledger.py` (then `--check`), `git diff --check`.
- **May not:** edit `config/system.yaml`, `ui/`, `src/probos/event_registry/`, `ward_room/`, `startup/finalize.py`, `cognitive/belief_shadow.py`, `cognitive/episodic.py`, `identity.py`, `tools/registry.py`, `tools/drill_query_tool.py`, or any file not in section 4. Do not arm the flag in any tracked config; do not read or write `%LOCALAPPDATA%\ProbOS\data`; do not run the broad gate except as section 10 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising. **Except** the two shared-text anchors: the `belief_revision.enabled` description (Section 7) and the `config-profiles.yaml` row (Section 8). If S3 has already changed either, keep S3's text and add S4's sentence after S3's, unchanged. Record the applied text in the build report; do not stop;
  - a focused test red outside the new file;
  - a red preflight check; a config facade `--check` that fails after `--update-baseline`; or an `--update-baseline` diff other than exactly two `schema_sha256` lines: the one under `BeliefRevisionConfig` (`config-facade-baseline.yaml:827`) and the one under `SystemConfig` (`:3484` block). The digest is of `model_json_schema`, which holds each field's description;
  - a premise of C1 that does not hold: `seed` returning fewer than 6, or the recall returning fewer than the 6 seeded memories. Report the measured values; do not loosen the assertions;
  - C3 red for a reason outside the registration (a boot failing on `SystemConfig()`): report the line;
  - `CorroborationQueryTool` with more than 12 methods and properties, or the new module other than its 249-line block;
  - a mutant marked killed below that survives.

## 6. Implementation

### Section 1: the tool (`src/probos/tools/corroboration_tool.py`, new file, full text)

```python
"""AD-1426 (#2074) S4: ``corroboration_query``, the crew's corroboration check.

An agent gives one claim and learns whether other crew members hold memories that corroborate it, how independently,
and who holds them. A call that passes its input checks makes one ``SocialVerificationService.check_corroboration``
call, which runs one recall of up to ``RECALL_K`` crew memories nearest to the claim, the asker's among them. Given the
identity registry, the service leaves out the asker's memories under its slot id and the sovereign id that slot maps
to (BF-963) and counts each holder once, under its sovereign id.

AD-567f's privacy rule (``social_verification.py:7-8``) is the authority: agents learn whether corroborating evidence
exists and who has it, not what it is. The answer is built from the result's ``is_corroborated``,
``corroboration_score``, ``corroborating_agent_count``, ``independent_anchor_count``, ``cascade_risk``, the number of
``matching_departments`` and ``matching_agents``. A holder id is shown only as a callsign and a department, read
through its birth certificate's agent type; an id with no certificate or no callsign is counted and not shown. The
tool reads no episode text, episode id, channel, participant or ``anchor_summary``.

The tool writes to no store. The recall and the service may emit their existing live events (AD-607a's recall anomaly
events; AD-567f's ``corroboration_verified`` for a corroborated claim).
"""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Any

from probos.cognitive.social_verification import verification_summary
from probos.tools.protocol import ToolResult, ToolType, refuse_undeclared_params

if TYPE_CHECKING:
    from probos.cognitive.social_verification import CorroborationResult, SocialVerificationService
    from probos.crew_profile import CallsignRegistry
    from probos.identity import AgentIdentityRegistry
    from probos.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

TOOL_ID = "corroboration_query"
MAX_CLAIM_CHARS = 500
RECALL_K = 10  # check_corroboration's default, passed so that the figure the answer states is the call's
# drill_query's scope (tools/drill_query_tool.py): the six crew departments, read from ensign up.
DEPARTMENTS = ("engineering", "science", "medical", "security", "operations", "bridge")
RANK_PERMISSIONS = {"ensign": "read", "lieutenant": "read", "commander": "read", "senior_officer": "read"}

PRIVACY_NOTE = "What they remember is not shown (AD-567f); ask a holder directly to learn more."
# tools/protocol.py: an error that starts with "corroboration_query_invalid:" is the caller's, not a tool defect.
UNKNOWN_PARAMETER = f"{TOOL_ID}_invalid: this tool takes only claim; remove any other parameter."
INVALID_CLAIM = f"{TOOL_ID}_invalid: claim must be text of 1 to {MAX_CLAIM_CHARS} characters; state one claim."
NO_ASKER = (
    f"{TOOL_ID} could not run: the call named no asking agent, so the asker's own memories could not be left out."
)
UNAVAILABLE = (
    f"{TOOL_ID} could not run: the corroboration check failed (the error is in the vessel log). This says nothing "
    "about the claim."
)


def _refused(error: str, started: float) -> ToolResult:
    return ToolResult(error=error, duration_ms=(time.monotonic() - started) * 1000.0)


def _answer(result: CorroborationResult, holders: list[tuple[str, str]], unnamed: int) -> str:
    """The answer: what the check read, the AD-567f summary line, the figures and the holders."""
    named = ", ".join(f"{callsign} ({department})" for callsign, department in holders) or "none"
    lines = [
        f"Corroboration of your claim in other crew members' memories: the check read up to {RECALL_K} crew "
        "memories nearest to the claim, yours among them, and left yours out.",
        verification_summary(result),
        f"Corroborated: {'yes' if result.is_corroborated else 'no'} (score {result.corroboration_score:.2f}).",
        f"Memories with an independent anchor: {result.independent_anchor_count}. Cascade risk (an echo without "
        f"independent evidence): {'yes' if result.cascade_risk else 'no'}.",
        f"Holders: {named}.",
    ]
    if unnamed:
        lines.append(f"Holders with no callsign on record, not named: {unnamed}.")
    lines.append(PRIVACY_NOTE)
    return "\n".join(lines)


def _metadata(result: CorroborationResult, holders: list[tuple[str, str]], unnamed: int) -> dict[str, Any]:
    """The answer's figures for the tool trace: the fields the text shows, and no id."""
    return {
        "is_corroborated": result.is_corroborated,
        "corroboration_score": result.corroboration_score,
        "corroborating_agent_count": result.corroborating_agent_count,
        "independent_anchor_count": result.independent_anchor_count,
        "cascade_risk": result.cascade_risk,
        "holders": [{"callsign": callsign, "department": department} for callsign, department in holders],
        "unnamed_holders": unnamed,
    }


class CorroborationQueryTool:
    """AD-1426 S4: the corroboration check (module docstring). Satisfies the AD-423a ``Tool`` protocol structurally.

    ``service`` is the runtime's ``SocialVerificationService``. ``identity_registry`` maps a holder id to its birth
    certificate and the asker's slot to its sovereign id; ``callsign_registry`` and ``ontology`` give a holder's live
    callsign and department. Each of those three may be None: with no identity registry every holder is counted and
    not named, and the asker's own memories are left out under its slot id alone.
    """

    def __init__(
        self,
        *,
        service: SocialVerificationService,
        identity_registry: AgentIdentityRegistry | None,
        callsign_registry: CallsignRegistry | None,
        ontology: Any,
    ) -> None:
        self._service = service
        self._identities = identity_registry
        self._callsigns = callsign_registry
        self._ontology = ontology

    @property
    def tool_id(self) -> str:
        return TOOL_ID

    @property
    def name(self) -> str:
        return "Corroboration Query"

    @property
    def tool_type(self) -> ToolType:
        return ToolType.INFRA_SERVICE

    @property
    def description(self) -> str:
        return (
            "Check whether other crew members hold memories that corroborate a claim, and how independently: "
            "corroborated or not, a score, how many of the matching memories have an independent anchor, whether it "
            "looks like an echo without independent evidence (cascade risk), and who holds them, by callsign and "
            "department. It shows no memory's content; ask a holder directly to learn more. Your own memories are "
            f"left out. It reads up to {RECALL_K} crew memories nearest to the claim. claim: one statement of at most "
            f"{MAX_CLAIM_CHARS} characters."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "required": ["claim"],
            "properties": {
                "claim": {
                    "type": "string",
                    "minLength": 1,
                    "maxLength": MAX_CLAIM_CHARS,
                    "description": "The one statement to check, in plain words.",
                },
            },
        }

    @property
    def output_schema(self) -> dict[str, Any]:
        return {
            "type": "string",
            "description": "Lines: the summary, the figures and the holders by callsign and department.",
        }

    async def invoke(self, params: dict[str, Any], context: dict[str, Any] | None = None) -> ToolResult:
        """One check (module docstring). An input the tool refuses gives an error starting
        ``corroboration_query_invalid:``; a call with no asking agent, or a check that raises, gives an error without
        that mark. Each refusal returns before the service is called."""
        started = time.monotonic()
        if refuse_undeclared_params(self, params) is not None:
            return _refused(UNKNOWN_PARAMETER, started)
        raw = params if type(params) is dict else {}
        claim = raw.get("claim")
        text = claim.strip() if type(claim) is str else ""
        if not text or len(text) > MAX_CLAIM_CHARS:
            return _refused(INVALID_CLAIM, started)
        asker = context.get("agent_id") if type(context) is dict else None
        if type(asker) is not str or not asker:
            return _refused(NO_ASKER, started)
        try:
            result = await self._service.check_corroboration(
                asker, text, k=RECALL_K, identity_registry=self._identities,
            )
            holders, unnamed = self._holders(result.matching_agents)
        except Exception:
            logger.warning("AD-1426 S4: the corroboration check failed for agent %s", asker[:64], exc_info=True)
            return _refused(UNAVAILABLE, started)
        return ToolResult(
            output=_answer(result, holders, unnamed),
            duration_ms=(time.monotonic() - started) * 1000.0,
            metadata=_metadata(result, holders, unnamed),
        )

    def _holders(self, agent_ids: list[str]) -> tuple[list[tuple[str, str]], int]:
        """Each holder id as (callsign, department), sorted, and the number of ids with no certificate or callsign.
        An id is looked up as a sovereign id, then as a slot id; the callsign is the live one for the certificate's
        agent type, else the certificate's own."""
        named: list[tuple[str, str]] = []
        unnamed = 0
        for agent_id in agent_ids:
            cert = None
            if self._identities is not None:
                cert = self._identities.get_by_uuid(agent_id) or self._identities.get_by_slot(agent_id)
            if cert is None:
                unnamed += 1
                continue
            live = self._callsigns.get_callsign(cert.agent_type) if self._callsigns is not None else ""
            callsign = live or cert.callsign
            if not callsign:
                unnamed += 1
                continue
            named.append((callsign, self._department(cert.agent_type)))
        return sorted(named), unnamed

    def _department(self, agent_type: str) -> str:
        """The ontology's department for ``agent_type``, else the standing orders', else ``no department`` (the order
        ``agentic_dispatch`` reads them in for an agent's own identity)."""
        from probos.cognitive.standing_orders import get_department  # at call time, as agentic_dispatch imports it

        found = self._ontology.get_agent_department(agent_type) if self._ontology is not None else None
        return found or get_department(agent_type) or "no department"


def register_corroboration_tool(
    tool_registry: ToolRegistry | None,
    *,
    enabled: bool,
    service: SocialVerificationService | None,
    identity_registry: AgentIdentityRegistry | None,
    callsign_registry: CallsignRegistry | None,
    ontology: Any,
) -> bool:
    """AD-1426 S4: register ``corroboration_query``. False, registering nothing, when ``enabled`` is false (the runtime
    passes ``belief_revision.enabled``), ``tool_registry`` or ``service`` is None, or the registry already holds
    ``TOOL_ID``; True otherwise.

    The scope is ``DEPARTMENTS`` with read for every rank in ``RANK_PERMISSIONS``, as ``drill_query``'s. The
    registry's permission check gives NONE outside that scope before it reads the Captain's grants
    (``drill_query_tool.py:376-377``).
    """
    if not enabled or tool_registry is None or service is None or tool_registry.get(TOOL_ID) is not None:
        return False
    tool_registry.register(
        CorroborationQueryTool(
            service=service, identity_registry=identity_registry, callsign_registry=callsign_registry,
            ontology=ontology,
        ),
        provider="social_verification",
        tags=[TOOL_ID, "corroboration", "read_only"],
        allowed_departments=DEPARTMENTS,
        default_permissions=dict(RANK_PERMISSIONS),
    )
    logger.info("AD-1426 S4: %s registered for the six crew departments (belief_revision.enabled is on)", TOOL_ID)
    return True
```

### Section 2: the service (`src/probos/cognitive/social_verification.py`)

**2a.** The field comment. SEARCH:

```python
    matching_agents: list[str]  # Callsigns of corroborating agents (not content!)
```

REPLACE:

```python
    matching_agents: list[str]  # Ids of corroborating agents, not callsigns (AD-1426 S4); never content
```

**2b.** The two helpers, before the class. SEARCH:

```python
class SocialVerificationService:
    """AD-567f: Cross-agent claim verification and cascade detection.
```

REPLACE:

```python
def _holder_key(agent_id: str, identity_registry: Any) -> str:
    """AD-1426 S4: the sovereign id the identity registry maps slot ``agent_id`` to, else ``agent_id`` (BF-963: an
    episode keeps a slot id when it was stored before the certificate)."""
    cert = identity_registry.get_by_slot(agent_id) if identity_registry is not None else None
    return cert.agent_uuid if cert is not None else agent_id


def verification_summary(result: CorroborationResult) -> str:
    """The short verification summary of ``result``: cascade risk, verified or unverified (under 200 chars).

    AD-1426 S4: extracted from ``get_verification_context``, which returns it, so the crew tool gives the same line.
    """
    if result.cascade_risk:
        return (
            f"[CASCADE RISK: {result.corroborating_agent_count} crew echo this "
            f"claim but none have independent evidence]"
        )

    if result.is_corroborated:
        dept_count = len(result.matching_departments)
        return (
            f"[VERIFIED: {result.corroborating_agent_count} crew independently "
            f"observed this across {dept_count} department{'s' if dept_count != 1 else ''}]"
        )

    return "[UNVERIFIED: no independent corroboration found — treat as unconfirmed]"


class SocialVerificationService:
    """AD-567f: Cross-agent claim verification and cascade detection.
```

**2c.** The signature and docstring. SEARCH:

```python
        k: int = 10,
        min_confidence: float | None = None,
    ) -> CorroborationResult:
        """Check if a claim is independently corroborated by other agents.

        Privacy: returns metadata (who, when, where) but never episode content.

        BF-920: no production caller. Kept, not wired, for the agent-invocable
        verification tool AD-567f deferred
        (prompts/archive/ad-567f-social-verification-protocol.md); do not
        reason from it as a live path.
        """
```

REPLACE:

```python
        k: int = 10,
        min_confidence: float | None = None,
        identity_registry: Any = None,
    ) -> CorroborationResult:
        """Check if a claim is independently corroborated by other agents.

        Privacy: returns metadata (who, when, where) but never episode content.

        AD-1426 S4 (#2074): the crew tool ``corroboration_query``
        (``tools/corroboration_tool.py``) calls this; it is registered only
        while ``belief_revision.enabled`` is true. Given ``identity_registry``,
        the requester's own episodes are left out under each id BF-963's
        ``_owner_keys`` gives, and each matching agent is counted once, under
        ``_holder_key``. Without it, as before: left out under
        ``requesting_agent_id`` and counted under each id as stored.
        """
```

**2d.** The exclusion. SEARCH:

```python
        # 2. Exclude requesting agent's own episodes
        other_episodes = [
            ep for ep in episodes
            if requesting_agent_id not in getattr(ep, "agent_ids", [])
        ]
```

REPLACE:

```python
        # 2. Exclude requesting agent's own episodes (AD-1426 S4: under each of its ids, given the registry)
        own = (
            frozenset({requesting_agent_id})
            if identity_registry is None
            else _owner_keys(requesting_agent_id, identity_registry)
        )
        other_episodes = [
            ep for ep in episodes
            if own.isdisjoint(getattr(ep, "agent_ids", []))
        ]
```

**2e.** One count per agent. SEARCH:

```python
        for ep in qualified:
            for aid in getattr(ep, "agent_ids", []):
                agent_set.add(aid)
```

REPLACE:

```python
        for ep in qualified:
            for aid in getattr(ep, "agent_ids", []):
                agent_set.add(_holder_key(aid, identity_registry))
```

**2f.** The formatter's caller. SEARCH (the last line holds the base's em dash):

```python
        BF-920: no production caller; this is the formatter for the deferred
        verification tool (see ``check_corroboration``). Not a live path.
        """
        try:
            result = await self.check_corroboration(agent_id, claim)
        except Exception:
            return "[VERIFICATION UNAVAILABLE]"

        if result.cascade_risk:
            return (
                f"[CASCADE RISK: {result.corroborating_agent_count} crew echo this "
                f"claim but none have independent evidence]"
            )

        if result.is_corroborated:
            dept_count = len(result.matching_departments)
            return (
                f"[VERIFIED: {result.corroborating_agent_count} crew independently "
                f"observed this across {dept_count} department{'s' if dept_count != 1 else ''}]"
            )

        return "[UNVERIFIED: no independent corroboration found — treat as unconfirmed]"
```

REPLACE:

```python
        BF-920: no production caller. Its text is ``verification_summary``'s,
        which the AD-1426 S4 crew tool also gives.
        """
        try:
            result = await self.check_corroboration(agent_id, claim)
        except Exception:
            return "[VERIFICATION UNAVAILABLE]"
        return verification_summary(result)
```

### Section 3: the offer (`src/probos/cognitive/agentic_dispatch.py`)

**3a.** SEARCH:

```python
        "read_record",  # BF-1015 S1
        "drill_query",  # AD-628i S3
    }
)
```

REPLACE:

```python
        "read_record",  # BF-1015 S1
        "drill_query",  # AD-628i S3
        "corroboration_query",  # AD-1426 S4
    }
)
```

**3b.** SEARCH:

```python
                drill_query_ids = ["drill_query"]

        # AD-1140: offer the commons-write tool when startup registered it
```

REPLACE (the literal list is what `tests/test_ad1156_plan_execute_mode.py:939` scans for; keep it literal):

```python
                drill_query_ids = ["drill_query"]

        # AD-1426 S4 (#2074): offer the corroboration check when the runtime registered it (belief_revision.enabled).
        # Permission-checked like drill_query, so an agent outside its departments does not see it.
        corroboration_ids: list[str] = []
        if registry is not None and registry.get("corroboration_query") is not None:
            if registry.check_permission(
                agent_id,
                "corroboration_query",
                ToolPermission.READ,
                agent_department=department,
                agent_rank=rank,
            ):
                corroboration_ids = ["corroboration_query"]

        # AD-1140: offer the commons-write tool when startup registered it
```

**3c.** SEARCH:

```python
                *drill_query_ids,
                *publish_ids, *work_pull_ids, *browser_ids, *self_query_ids,
```

REPLACE:

```python
                *drill_query_ids, *corroboration_ids,
                *publish_ids, *work_pull_ids, *browser_ids, *self_query_ids,
```

### Section 4: the tier (`src/probos/cognitive/agent_mode.py`, `src/probos/tools/effect_tiers.py`)

**4a.** `agent_mode.py`. SEARCH:

```python
    "drill_query",  # AD-628i S3: reads the drill calendar; no write path
    "self_query",
```

REPLACE:

```python
    "drill_query",  # AD-628i S3: reads the drill calendar; no write path
    "corroboration_query",  # AD-1426 S4: one recall over the crew's memories; writes to no store
    "self_query",
```

**4b.** `effect_tiers.py`. SEARCH:

```python
#: AD-1356 S2, three code readers, read_record (BF-1015 S1: one Ship's Records entry, through
#: ``RecordsStore.read_entry``, confined by the store and not by the read policy) and drill_query
#: (AD-628i S3: the drill calendar as this run holds it in memory).
ROUTINE_TOOL_IDS: Final[frozenset[str]] = frozenset({
    "event_log_query", "oracle_query", "self_query", "search_capabilities", "use_skill",
    "work_item_status", "read_owned_steps", "recall_artifact", "message_receipts", "load_tools",
    "codebase_query", "codebase_read_source", "read_file",
    "read_record", "drill_query",
})
```

REPLACE:

```python
#: AD-1356 S2, three code readers, read_record (BF-1015 S1: one Ship's Records entry, through
#: ``RecordsStore.read_entry``, confined by the store and not by the read policy), drill_query
#: (AD-628i S3: the drill calendar as this run holds it in memory) and corroboration_query (AD-1426 S4: one
#: recall over the crew's memories; it names who holds a match and shows no memory's content).
ROUTINE_TOOL_IDS: Final[frozenset[str]] = frozenset({
    "event_log_query", "oracle_query", "self_query", "search_capabilities", "use_skill",
    "work_item_status", "read_owned_steps", "recall_artifact", "message_receipts", "load_tools",
    "codebase_query", "codebase_read_source", "read_file",
    "read_record", "drill_query", "corroboration_query",
})
```

### Section 5: the registration (`src/probos/runtime.py`)

SEARCH:

```python
        self.crew_enrollment = await enroll_boot_crew(runtime=self, boot_started_at=self._start_time_wall)

        # Phase 8: Finalization (AD-517)
```

REPLACE (the comment does not contain the text `finalize_startup(`, which `tests/test_bf908_crew_scope_token.py:951` finds by index):

```python
        self.crew_enrollment = await enroll_boot_crew(runtime=self, boot_started_at=self._start_time_wall)

        # AD-1426 S4 (#2074): the crew's corroboration check (register_corroboration_tool's docstring says when it is
        # registered). Here, before Phase 8 starts the proactive loop, so the loop's first turn can be offered it.
        from probos.tools.corroboration_tool import register_corroboration_tool

        register_corroboration_tool(
            self.tool_registry,
            enabled=self.config.belief_revision.enabled,
            service=self._social_verification,
            identity_registry=self.identity_registry,
            callsign_registry=self.callsign_registry,
            ontology=self.ontology,
        )

        # Phase 8: Finalization (AD-517)
```

### Section 6: the effect-table test (`tests/test_ad1356_s2_tool_effect_table.py`)

A new routine member must be named here, or ET1 fails; that is the table's purpose, not a silent count. **6a.** SEARCH:

```python
DRILL_READER = frozenset({"drill_query"})  # AD-628i S3
```

REPLACE:

```python
DRILL_READER = frozenset({"drill_query"})  # AD-628i S3
CORROBORATION_READER = frozenset({"corroboration_query"})  # AD-1426 S4
```

**6b.** SEARCH:

```python
    """Routine: the ten tools agent work called directly before S2, three code readers, read_record (BF-1015 S1) and drill_query (AD-628i S3); the two path readers are
```

REPLACE:

```python
    """Routine: the ten tools agent work called directly before S2, three code readers, read_record (BF-1015 S1), drill_query (AD-628i S3) and corroboration_query (AD-1426 S4); the two path readers are
```

**6c.** SEARCH:

```python
    assert ROUTINE_TOOL_IDS == BEFORE_S2 | CODE_READERS | RECORD_READER | DRILL_READER
```

REPLACE:

```python
    assert ROUTINE_TOOL_IDS == BEFORE_S2 | CODE_READERS | RECORD_READER | DRILL_READER | CORROBORATION_READER
```

**6d.** SEARCH:

```python
    assert routine_tool_ids(reads_confined=False) == BEFORE_S2 | {"codebase_query"} | RECORD_READER | DRILL_READER
```

REPLACE:

```python
    assert routine_tool_ids(reads_confined=False) == (
        BEFORE_S2 | {"codebase_query"} | RECORD_READER | DRILL_READER | CORROBORATION_READER
    )
```

### Section 7: the setting's description (`src/probos/config_models/knowledge.py`; shared-text anchor)

SEARCH:

```python
            "no link and leaves every path as before. No confidence, recall weight or agent's trust value moves."
        ),
    )
```

REPLACE:

```python
            "no link and leaves every path as before. No confidence, recall weight or agent's trust value moves. "
            "Armed, the crew tool corroboration_query (S4) is also registered for the six crew departments: it says "
            "whether other crew members' memories corroborate a claim and who holds them, by callsign and department, "
            "and shows none of their content."
        ),
    )
```

Then `python -P scripts/gen_config_reference.py` (one line of `config-reference.md:733` changes) and `python -P scripts/check_config_facade.py --update-baseline`, then `--check`.

### Section 8: the profile row (`docs/development/config-profiles.yaml`; shared-text anchor)

SEARCH:

```yaml
    row, and no trust value moves. Arming it starts the shadow trial of issue 2074 and, from S2, writes
    contradicted_by links on the vessel's episodes, so no profile arms it; supported cannot (research-treatment).
    The Captain decides when the trial starts.
```

REPLACE (a plain scalar continuation: no colon followed by a space):

```yaml
    row, and no trust value moves. Arming it starts the shadow trial of issue 2074, from S2 writes
    contradicted_by links on the vessel's episodes and from S4 registers the crew tool corroboration_query, which
    names the crew members whose memories match a claim, so no profile arms it; supported cannot (research-treatment).
    The Captain decides when the trial starts.
```

### Section 9: trackers (P-T1, P-T2)

**P-T1** (`PROGRESS.md`, after line 1 and its blank line; an entry S3 put there stays below S4's). SEARCH:

```markdown
# ProbOS Progress

```

REPLACE (substitute `YYYY-MM-DD`):

```markdown
# ProbOS Progress

**AD-1426 S4 (YYYY-MM-DD), #2074 -- armed, the crew can ask whether a claim is corroborated by other crew members' memories and who holds them, by callsign and department, without their content.**
- **Change.** New tool `corroboration_query` (`tools/corroboration_tool.py`): one claim of at most 500 characters, one `SocialVerificationService.check_corroboration` call, and an answer with the corroboration summary, the score, the count of independently anchored memories, the cascade risk and the holders by callsign and department. `check_corroboration` gains `identity_registry`: given it, the asker's own memories are left out under its slot and sovereign ids and each holder is counted once. `verification_summary` is the line `get_verification_context` returned, now shared with the tool. `ProbOSRuntime.start` registers the tool before the proactive loop starts, when `belief_revision.enabled` is on and social verification is built; the agentic executor offers it to the six crew departments from ensign up; it is a routine read in the effect table and in plan mode. Conditions: the contract's section 3 and the module docstring. Contract `prompts/ad-1426-s4-corroboration-tool.md`.
- **The Captain sees.** Nothing while `belief_revision.enabled` is off (the default). Armed and restarted, the vessel log has `AD-1426 S4: corroboration_query registered`, and crew in those departments can call the tool.
- **Before arming.** The Captain decides whether a peer's direct-message memories may make that peer a named holder (the contract's section 3, "Holders and private conversations").
- Tests `tests/test_ad1426_s4_corroboration_tool.py` (9 functions, 26 cases, new); `tests/test_ad1356_s2_tool_effect_table.py` names the new routine member.

```

**P-T2** (`DECISIONS.md`, at the head of Era V; an entry S3 put there stays below S4's). SEARCH:

```markdown
## Era V — Civilization (Phases 31-36)

```

REPLACE (substitute `YYYY-MM-DD`; the heading line keeps the base's em dash):

```markdown
## Era V — Civilization (Phases 31-36)

### AD-1426 S4 -- the crew's corroboration check names who holds a matching memory and shows none of it (YYYY-MM-DD, #2074)
- **The rule.** `corroboration_query` answers from one `check_corroboration` call: whether a claim is corroborated, its score, how many matching memories have an independent anchor, the cascade risk, and the holders by live callsign and department. The answer is built from those figures alone; an id with no certificate or callsign is counted, not named. The asker's own memories are left out under its slot and sovereign ids. Conditions: the contract's section 3 and the module docstring of `tools/corroboration_tool.py`.
- **Why.** AD-567f's privacy rule permits whether and who, and #2074 design point 2 asks for exactly that. The tool is registered before the proactive loop starts, so the loop's first turn can be offered it.
- **Rejected.** A new setting (the trial's flag gates it); an answer that echoes the claim, the matching-episode count or the anchor summary (the summary names the channels and participants of peers' conversations); a time bound on the call (the recall's embedding and query are synchronous, so a timeout cannot interrupt them; the 500-character cap and k = 10 bound the work).
- **For the Captain before arming.** Whether memories from direct messages make their holder a named holder. Recommended: they do not, in a follow-on slice.

```

## 7. Tests (new file, full text: `tests/test_ad1426_s4_corroboration_tool.py`)

```python
"""AD-1426 S4 (#2074): ``corroboration_query`` says whether crew memories corroborate a claim and who holds them.

The answer names holders by callsign and department and carries none of their memories' content, ids, channels or
participants (A3). Where a step crosses a store the real one is used: a ChromaDB-backed EpisodicMemory under tmp_path
(S2's setup), a started AgentIdentityRegistry and a CallsignRegistry read from profile files. The agentic executor is
the consumer that offers the tool to an agent's turn.
"""

from __future__ import annotations

import asyncio
import json
import logging
import math
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import probos.startup.finalize as finalize_module
from probos.cognitive.agent_mode import PLAN_MODE_TOOL_IDS
from probos.cognitive.agentic_dispatch import _GATED_TOOL_IDS, WorkItemAgenticExecutor
from probos.cognitive.decomposer import _CAPABILITY_GAP_RE
from probos.cognitive.dm.earlier_lookup import LOOKUP_TOOL_IDS
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.social_verification import CorroborationResult, SocialVerificationService, verification_summary
from probos.cognitive.swe_harness.tool_call import TextBlock, ToolCallRequest, ToolUseBlock
from probos.config import BeliefRevisionConfig, SocialVerificationConfig, SystemConfig
from probos.crew_profile import CallsignRegistry
from probos.identity import AgentIdentityRegistry
from probos.runtime import ProbOSRuntime
from probos.tools import corroboration_tool as module
from probos.tools import drill_query_tool
from probos.tools.corroboration_tool import (
    DEPARTMENTS,
    INVALID_CLAIM,
    MAX_CLAIM_CHARS,
    NO_ASKER,
    PRIVACY_NOTE,
    RANK_PERMISSIONS,
    RECALL_K,
    TOOL_ID,
    UNAVAILABLE,
    UNKNOWN_PARAMETER,
    CorroborationQueryTool,
    register_corroboration_tool,
)
from probos.tools.effect_tiers import TIER_ROUTINE, tool_tier
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission, is_caller_input_error
from probos.tools.registry import ToolPermissionDenied, ToolRegistry
from probos.types import AnchorFrame, Episode, LLMResponse
from tests.test_ad1139_oracle_query_tool import _NoToolLLM, _agentic_runtime

CLAIM = "the port nacelle coolant pressure dropped during the alpha watch"
MARK = "SENTINEL"  # in every peer field the answer must not carry: text, reflection, id, channel, thread, participants
SHIP = "ad1426-s4-ship"
VESSEL = "Ad1426s4"
# (slot id, agent type, birth callsign, live callsign). Troi asks; get_department maps each type.
CREW = (
    ("troi-0", "counselor", "Deanna", "Troi"),
    ("bones-0", "surgeon", "Leonard", "Bones"),
    ("scotty-0", "engineering_officer", "Montgomery", "Scotty"),
)
EMPTY_ANSWER = "\n".join([
    f"Corroboration of your claim in other crew members' memories: the check read up to {RECALL_K} crew memories "
    "nearest to the claim, yours among them, and left yours out.",
    "[UNVERIFIED: no independent corroboration found \u2014 treat as unconfirmed]",
    "Corroborated: no (score 0.00).",
    "Memories with an independent anchor: 0. Cascade risk (an echo without independent evidence): no.",
    "Holders: none.",
    PRIVACY_NOTE,
])


class _Recalls:
    """An episodic memory that answers ``episodes`` (or raises ``error``) and counts its recalls."""

    def __init__(self, episodes: tuple[Episode, ...] = (), error: BaseException | None = None) -> None:
        self.episodes, self.error, self.calls = episodes, error, 0

    async def recall(self, query: str, k: int = 5) -> list[Episode]:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return list(self.episodes)


def _plain(memory: _Recalls) -> CorroborationQueryTool:
    """The tool over a real service on ``memory``, with no registries."""
    service = SocialVerificationService(episodic_memory=memory, config=SocialVerificationConfig())
    return CorroborationQueryTool(service=service, identity_registry=None, callsign_registry=None, ontology=None)


def _memory_of(owner: str, n: int, *, department: str, channel: str = "ward_room") -> Episode:
    """A memory matching CLAIM held by ``owner``, with MARK in its text, reflection, id, channel id, thread, trigger and
    participants. Each ``n`` is its own duty cycle and thread, ten minutes apart, so the memories are independent."""
    return Episode(
        id=f"{MARK}-episode-{n}",
        timestamp=1_000.0 + 600.0 * n,
        user_input=f"{CLAIM} ({MARK}-text-{n})",
        reflection=f"{MARK}-reflection-{n}",
        agent_ids=[owner],
        anchors=AnchorFrame(
            duty_cycle_id=f"dc-{n}", channel=channel, channel_id=f"{MARK}-channel-{n}", department=department,
            participants=[f"{MARK}-participant-{n}"], trigger_agent=f"{MARK}-trigger-{n}", trigger_type="observation",
            thread_id=f"{MARK}-thread-{n}",
        ),
    )


@asynccontextmanager
async def _crew(tmp_path: Path) -> AsyncIterator[SimpleNamespace]:
    """Three certified crew, profiles naming their live callsigns, and a seeded memory: Troi (the asker) under her slot
    id and her sovereign id; Bones under his sovereign id and his slot id; Scotty under his sovereign id, from a direct
    message; and an id with no certificate."""
    identities = AgentIdentityRegistry(data_dir=tmp_path / "identity")
    memory = EpisodicMemory(db_path=tmp_path / "episodes.db", max_episodes=200, relevance_threshold=0.3)
    await identities.start(instance_id=SHIP, vessel_name=VESSEL, version="1")
    await memory.start()
    try:
        profiles = tmp_path / "profiles"
        profiles.mkdir()
        uuids: dict[str, str] = {}
        for slot, agent_type, born, live in CREW:
            cert = await identities.issue_birth_certificate(
                agent_type=agent_type, callsign=born, instance_id=SHIP, vessel_name=VESSEL, department="crew",
                post_id=agent_type, baseline_version="v1", slot_id=slot,
            )
            uuids[slot] = cert.agent_uuid
            (profiles / f"{agent_type}.yaml").write_text(f"callsign: {live}\n", encoding="utf-8")
        callsigns = CallsignRegistry()
        callsigns.load_from_profiles(str(profiles))
        assert await memory.seed([
            _memory_of("troi-0", 0, department="bridge"),
            _memory_of(uuids["troi-0"], 1, department="bridge"),
            _memory_of(uuids["bones-0"], 2, department="medical"),
            _memory_of("bones-0", 3, department="medical"),
            _memory_of(uuids["scotty-0"], 4, department="engineering", channel="dm"),
            _memory_of("ghost-7", 5, department="science"),
        ]) == 6  # premise
        service = SocialVerificationService(episodic_memory=memory, config=SocialVerificationConfig())
        yield SimpleNamespace(
            memory=memory, uuids=uuids, service=service, identities=identities, callsigns=callsigns,
            tool=CorroborationQueryTool(
                service=service, identity_registry=identities, callsign_registry=callsigns, ontology=None,
            ),
        )
    finally:
        await memory.stop()
        await identities.stop()


class _AskLLM:
    """One corroboration_query call with CLAIM, then a final answer; ``requests`` holds every request the loop sent."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def complete(self, request: Any, **_kwargs: object) -> LLMResponse:
        self.requests.append(request)
        if len(self.requests) == 1:
            call = ToolCallRequest(name=TOOL_ID, arguments={"claim": CLAIM}, id="corroboration-call")
            return LLMResponse(content="", tokens_used=1, content_blocks=[ToolUseBlock(tool_call=call)])
        return LLMResponse(content="checked", tokens_used=1, content_blocks=[TextBlock(text="checked")])


async def _turn(llm: Any, runtime: Any, agent_id: str, department: str) -> Any:
    return await WorkItemAgenticExecutor(llm_client=llm).run(
        agent_id=agent_id, instructions="Work the task.", task_text="Is the coolant reading corroborated?",
        runtime=runtime, department=department, rank="ensign", max_iterations=3, tier="standard",
    )


# --- A3: holders named, nothing else ------------------------------------------------------------------------------


async def test_the_answer_names_each_holder_once_and_carries_no_content_id_channel_or_participant(  # C1
    tmp_path: Path,
) -> None:
    """Field by field: the output and metadata, serialised, hold no MARK, no holder id and no birth callsign. Troi is
    not a holder of her own claim under either id (rule l); Bones, stored under two ids, is one holder and one count."""
    async with _crew(tmp_path) as crew:
        with patch.object(crew.memory, "recall", wraps=crew.memory.recall) as recall:
            result = await crew.tool.invoke({"claim": f"  {CLAIM}  "}, {"agent_id": "troi-0"})
        uuids = crew.uuids
    assert result.error is None, result.error
    assert recall.await_count == 1 and recall.await_args.args == (CLAIM,) and recall.await_args.kwargs == {"k": RECALL_K}
    lines = result.output.splitlines()
    assert lines[1] == "[VERIFIED: 3 crew independently observed this across 3 departments]"
    assert "Holders: Bones (medical), Scotty (engineering)." in lines
    assert "Holders with no callsign on record, not named: 1." in lines and lines[-1] == PRIVACY_NOTE
    assert result.metadata["holders"] == [
        {"callsign": "Bones", "department": "medical"}, {"callsign": "Scotty", "department": "engineering"},
    ]
    assert (result.metadata["corroborating_agent_count"], result.metadata["unnamed_holders"]) == (3, 1)
    shown = json.dumps({"output": result.output, "metadata": result.metadata})
    banned = [MARK, "ghost-7", "Troi", "Deanna", "Leonard", "Montgomery", *uuids, *uuids.values()]
    assert [word for word in banned if word in shown] == []


# --- the consumer: the agentic executor's offer, grant and permission ----------------------------------------------


async def test_the_executor_offers_the_tool_in_scope_once_registered_and_hands_its_answer_on(tmp_path: Path) -> None:  # C2
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        async with _crew(tmp_path) as crew:
            registry = ToolRegistry()
            registry.set_permission_store(permissions)
            runtime = _agentic_runtime(tool_registry=registry, permission_store=permissions)
            before = _NoToolLLM()
            await _turn(before, runtime, "troi-0", "bridge")
            assert before.requests[0].tools == []  # not registered (the flag off): not offered
            missing = await registry.check_and_invoke("troi-0", TOOL_ID, {"claim": CLAIM}, agent_department="bridge")
            assert missing.error == f"Tool '{TOOL_ID}' not found"
            assert register_corroboration_tool(
                registry, enabled=True, service=crew.service, identity_registry=crew.identities,
                callsign_registry=crew.callsigns, ontology=None,
            )
            llm = _AskLLM()
            with patch.object(crew.memory, "recall", wraps=crew.memory.recall) as recall:
                outcome = await _turn(llm, runtime, "troi-0", "bridge")
            offered = {tool["function"]["name"]: tool["function"]["description"] for tool in llm.requests[0].tools}
            assert "It shows no memory's content" in offered[TOOL_ID]
            assert recall.await_count == 1 and len(llm.requests) == 2
            answer = llm.requests[1].prompt
            assert "Holders: Bones (medical), Scotty (engineering)." in answer
            assert MARK not in answer and "Troi (" not in answer
            assert outcome.denied_tools == [] and outcome.stopped_reason == "complete"
            outsider = _NoToolLLM()
            await _turn(outsider, runtime, "guest-1", "hospitality")
            assert outsider.requests[0].tools == []
    finally:
        await permissions.stop()


# --- wiring: registered before the proactive loop starts, and only when armed -------------------------------------


@pytest.mark.parametrize("armed", [True, False], ids=["armed", "off"])
async def test_the_runtime_registers_the_tool_before_phase_8_only_when_armed(  # C3
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: Any, armed: bool,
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
    config = SystemConfig(belief_revision=BeliefRevisionConfig(enabled=armed))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    with caplog.at_level(logging.INFO, logger="probos.tools.corroboration_tool"):
        await rt.start()
    try:
        assert seen == [armed]  # at Phase 8's entry, before the proactive loop starts
        assert ("AD-1426 S4: corroboration_query registered" in caplog.text) is armed
        registration = rt.tool_registry.get(TOOL_ID)
        assert (registration is not None) is armed
        if armed:
            before = memory.recall.await_count
            answered = await registration.tool.invoke({"claim": CLAIM}, {"agent_id": "asker-1"})
            assert answered.error is None and answered.output == EMPTY_ANSWER
            assert memory.recall.await_count - before == 1  # the runtime's own service, one recall
            assert memory.recall.await_args.args == (CLAIM,) and memory.recall.await_args.kwargs == {"k": RECALL_K}
    finally:
        await rt.stop()


# --- inputs (rule e) ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "params",
    [
        {}, {"claim": None}, {"claim": ""}, {"claim": "  \n\t "}, {"claim": "x" * (MAX_CLAIM_CHARS + 1)},
        {"claim": "x" * 10_000}, {"claim": math.nan}, {"claim": math.inf}, {"claim": 10**400}, {"claim": 7},
        {"claim": True}, {"claim": [CLAIM]}, {"claim": {"text": CLAIM}},
    ],
    ids=["missing", "none", "empty", "blank", "501", "10000", "nan", "inf", "huge-int", "int", "bool", "list", "dict"],
)
async def test_a_claim_the_tool_refuses_is_the_callers_error_and_reads_no_memory(params: dict[str, Any]) -> None:  # C4
    memory = _Recalls()
    result = await _plain(memory).invoke(params, {"agent_id": "asker-1"})
    assert result.error == INVALID_CLAIM and is_caller_input_error(TOOL_ID, result.error)
    assert result.output is None and memory.calls == 0


async def test_the_bounds_an_extra_parameter_a_missing_asker_and_concurrent_calls() -> None:  # C5
    memory = _Recalls()
    tool = _plain(memory)
    edge = await tool.invoke({"claim": " " + "x" * MAX_CLAIM_CHARS + " "}, {"agent_id": "asker-1"})
    assert edge.error is None and edge.output == EMPTY_ANSWER and memory.calls == 1  # 500 after trimming: accepted
    extra = await tool.invoke({"claim": CLAIM, "k": 50}, {"agent_id": "asker-1"})
    assert extra.error == UNKNOWN_PARAMETER and is_caller_input_error(TOOL_ID, extra.error)
    for context in (None, {}, {"agent_id": ""}, {"agent_id": 5}):
        missing = await tool.invoke({"claim": CLAIM}, context)
        assert missing.error == NO_ASKER and not is_caller_input_error(TOOL_ID, missing.error)
    assert memory.calls == 1  # neither an extra parameter nor a missing asker reached the recall
    both = await asyncio.gather(*(tool.invoke({"claim": CLAIM}, {"agent_id": "asker-1"}) for _ in range(2)))
    assert [answer.output for answer in both] == [EMPTY_ANSWER, EMPTY_ANSWER] and memory.calls == 3  # one recall each


# --- failure ------------------------------------------------------------------------------------------------------


async def test_a_failing_check_says_it_could_not_run_and_a_cancellation_propagates(caplog: Any) -> None:  # C6
    with caplog.at_level(logging.WARNING, logger="probos.tools.corroboration_tool"):
        failed = await _plain(_Recalls(error=RuntimeError("store down"))).invoke({"claim": CLAIM}, {"agent_id": "asker-1"})
    assert failed.error == UNAVAILABLE and failed.output is None and not is_caller_input_error(TOOL_ID, failed.error)
    assert "the corroboration check failed for agent asker-1" in caplog.text
    with pytest.raises(asyncio.CancelledError):
        await _plain(_Recalls(error=asyncio.CancelledError())).invoke({"claim": CLAIM}, {"agent_id": "asker-1"})


# --- the extracted summary (rule k) -------------------------------------------------------------------------------


def _result(count: int, departments: list[str], *, corroborated: bool, cascade: bool) -> CorroborationResult:
    return CorroborationResult(
        query=CLAIM, requesting_agent_id="asker-1", corroborating_agent_count=count, independent_anchor_count=0,
        total_matching_episodes=count, anchor_independence_score=0.0, corroboration_score=0.5,
        is_corroborated=corroborated, cascade_risk=cascade, matching_agents=[], matching_departments=departments,
        anchor_summary={},
    )


# What get_verification_context returned at 19bab3ec for each branch (social_verification.py:714-732).
_SUMMARIES: dict[str, tuple[CorroborationResult | None, str]] = {
    "cascade": (
        _result(3, ["medical"], corroborated=True, cascade=True),
        "[CASCADE RISK: 3 crew echo this claim but none have independent evidence]",
    ),
    "one-department": (
        _result(2, ["medical"], corroborated=True, cascade=False),
        "[VERIFIED: 2 crew independently observed this across 1 department]",
    ),
    "two-departments": (
        _result(2, ["medical", "science"], corroborated=True, cascade=False),
        "[VERIFIED: 2 crew independently observed this across 2 departments]",
    ),
    "unverified": (
        _result(0, [], corroborated=False, cascade=False),
        "[UNVERIFIED: no independent corroboration found \u2014 treat as unconfirmed]",
    ),
    "unavailable": (None, "[VERIFICATION UNAVAILABLE]"),
}


@pytest.mark.parametrize("case", list(_SUMMARIES))
async def test_the_extracted_summary_is_what_the_verification_context_gave_byte_for_byte(case: str) -> None:  # C7
    result, line = _SUMMARIES[case]
    service = SocialVerificationService(episodic_memory=_Recalls(), config=SocialVerificationConfig())
    branch = AsyncMock(return_value=result) if result is not None else AsyncMock(side_effect=RuntimeError("down"))
    service.check_corroboration = branch  # type: ignore[method-assign]  # the branch's input; the text is downstream
    assert await service.get_verification_context("asker-1", CLAIM) == line
    if result is not None:
        assert verification_summary(result) == line


# --- registration, grant and classification -----------------------------------------------------------------------


async def test_registration_needs_the_flag_and_the_service_and_scopes_the_tool_to_the_crew() -> None:  # C8
    service = SocialVerificationService(episodic_memory=_Recalls(), config=SocialVerificationConfig())
    parts: dict[str, Any] = {"identity_registry": None, "callsign_registry": None, "ontology": None}
    permissions = ToolPermissionStore()
    await permissions.start()
    try:
        registry = ToolRegistry()
        registry.set_permission_store(permissions)
        assert register_corroboration_tool(None, enabled=True, service=service, **parts) is False
        assert register_corroboration_tool(registry, enabled=False, service=service, **parts) is False
        assert register_corroboration_tool(registry, enabled=True, service=None, **parts) is False
        assert registry.get(TOOL_ID) is None
        assert register_corroboration_tool(registry, enabled=True, service=service, **parts) is True
        assert register_corroboration_tool(registry, enabled=True, service=service, **parts) is False
        for department in DEPARTMENTS:
            for rank in RANK_PERMISSIONS:
                assert registry.check_permission(
                    f"{department}-1", TOOL_ID, ToolPermission.READ, agent_department=department, agent_rank=rank,
                ), (department, rank)
        with pytest.raises(ToolPermissionDenied):
            await registry.check_and_invoke(
                "guest-1", TOOL_ID, {"claim": CLAIM}, agent_department="hospitality", agent_rank="ensign",
            )
    finally:
        await permissions.stop()


def test_the_tool_is_a_gated_routine_lookup_plan_mode_may_call_and_no_text_reads_as_a_gap() -> None:  # C9
    assert TOOL_ID == "corroboration_query"
    assert tool_tier(TOOL_ID, reads_confined=False) == TIER_ROUTINE
    assert TOOL_ID in PLAN_MODE_TOOL_IDS and TOOL_ID in _GATED_TOOL_IDS and TOOL_ID in LOOKUP_TOOL_IDS
    assert (DEPARTMENTS, RANK_PERMISSIONS) == (drill_query_tool.DEPARTMENTS, drill_query_tool.RANK_PERMISSIONS)
    texts = {name: value for name, value in vars(module).items() if name.isupper() and type(value) is str}
    texts["description"] = _plain(_Recalls()).description
    assert {"PRIVACY_NOTE", "UNKNOWN_PARAMETER", "INVALID_CLAIM", "NO_ASKER", "UNAVAILABLE"} <= set(texts)
    assert [name for name, text in texts.items() if _CAPABILITY_GAP_RE.search(text)] == []
```

## 8. Checks and mutation table

**Focused command** (after applying, and on the frozen candidate as the consolidated focused check):

```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1426_s4_corroboration_tool.py tests/test_social_verification.py tests/test_bf920_cross_agent_verification.py tests/test_ad628i_drill_query_tool.py tests/test_ad1139_oracle_query_tool.py tests/test_ad1356_s2_tool_effect_table.py tests/test_ad1356_s4_who_decides.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1347_s3_execution.py tests/test_bf1013_s2_earlier_turn_lookup.py tests/test_bf1015_s1_read_record.py tests/test_ad1140_publish_finding.py tests/test_ad1153_browser_agentic_loop.py tests/test_ad1239_mcp_before_the_browser.py tests/test_ad1279_fault_finds_its_trace.py tests/test_ad1323_continue_extension_e2e.py tests/test_ad1240_tool_result_delivery.py tests/test_ad1378_s0_synth_tool.py tests/test_ad1378_s1_hearing_tool.py tests/test_ad722b_5a_federation_telemetry_relay.py tests/test_bf908_crew_scope_token.py tests/test_issue1419_failed_start_rollback.py tests/test_ad828_startup_incomplete.py tests/test_ad1375_s1a_conclusions_and_census.py tests/test_ad1426_s1_belief_shadow.py tests/test_ad1426_s2_episode_contradictions.py tests/test_config_reference_current.py tests/test_ad1185_config_profiles.py tests/test_ad1270e1_config_facade.py tests/test_layer_boundaries.py tests/test_ad1184_ad_ledger.py -q -n 0 -p no:randomly
```

**How the set is built** (rule i, section 17 A8): the new file; the service's two test files; `drill_query`'s file (C9 compares to its scope) and the oracle-tool file (C2 imports its helpers); every file that imports `ROUTINE_TOOL_IDS`, `ELEVATED_TOOL_IDS`, `PLAN_MODE_TOOL_IDS`, `_GATED_TOOL_IDS` or `LOOKUP_TOOL_IDS` (13 files, the table below); the files that read `_run_reserved` or `ProbOSRuntime.start` as source by index or regex and could see the new text (`test_ad1156`, `test_ad1239`, `test_ad1279`, `test_ad722b`, `test_bf908`, `test_issue1419`, `test_ad828`); the stasis census (new module); S1's and S2's files (they boot armed runtimes, which now register the tool); the config, ledger and layer gates. Measured in the oracle (section 19): the first 17 files took 327.62 s at `-n 0` on a shared host, and the boot-heavy files more than 300 s; record the build's total in the build report.

| File that pins a tool set or tier (rule i) | Changes? | Why |
|---|---|---|
| `test_ad1356_s2_tool_effect_table.py` | yes (Section 6) | `:100` and `:104` pin `ROUTINE_TOOL_IDS` member by member: a new member fails ET1 until named, by design |
| `test_ad1156_plan_execute_mode.py` | no | `:936-950`: the offer's literal `_ids = ["..."]` lists must equal `PLAN_MODE_TOOL_IDS | _WITHHELD`; Section 3b's literal and Section 4a's member keep both sides equal |
| `test_ad1347_s3_execution.py` | no | `:587` subset (`ROUTINE - code readers <= PLAN_MODE`), held by 4a and 4b together; `:588` disjoint from four ids |
| `test_ad1356_s4_who_decides.py` | no | `:106` subset of the union; `:109` equality of two functions of the same set |
| `test_bf1013_s2_earlier_turn_lookup.py` | no | `:217` `LOOKUP_TOOL_IDS == ROUTINE | ELEVATED`, which `earlier_lookup.py:42` defines |
| `test_bf1015_s1_read_record.py`, `test_ad628i_drill_query_tool.py` | no | membership of their own ids |
| `test_ad1140_publish_finding.py`, `test_ad1153_browser_agentic_loop.py` | no | `:1115-1116` subset; `:622` `browser` not gated |
| `test_ad1240_tool_result_delivery.py`, `test_ad1323_continue_extension_e2e.py` | no | membership of one id; equality with the set object itself |
| `test_ad1378_s0_synth_tool.py`, `test_ad1378_s1_hearing_tool.py` | no | their own ids are absent from each set |
| `docs/development/stasis-census.md` | no | the new module has no line matching `test_ad1375_s1a_conclusions_and_census.py:28-32` (it measures with `time.monotonic()`) |

**Preflight:** `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1426-s4`. It runs the nine checks (`run_test_gate.py:1226-1257`). What this slice can change:

| Check | Expected |
|---|---|
| import origin | unchanged |
| config reference | changes one line (`config-reference.md:733`); green after the regeneration |
| config profiles | the row's text only; green |
| config facade | two `schema_sha256` lines (section 5); green after `--update-baseline` |
| AD ledger | green after `gen_ad_ledger.py` |
| seam contracts | unchanged: no seam names a touched symbol (section 17, A7) |
| architecture fitness | no new row. `tools` is not a layer (`architecture-baseline.yaml:12-17`), so there is no layer-import finding. The new class has 10 members and the module 249 lines, under the srp triggers (`check_architecture_principles.py:187-188`). No `connect` and no `create_task`. The existing srp rows for `_run_reserved` and `ProbOSRuntime.start` carry triggers, not magnitudes |
| store registry | unchanged (no store) |
| compile | green |

**Collected cases:** new file 26 (9 functions; C3 has 2, C4 13, C7 5); every other file unchanged.

**B1, red on base** (the new test file applied to the base source): collection fails, because the module imports `probos.tools.corroboration_tool` and `verification_summary`, which do not exist at the base. Executed (section 19): `ImportError: cannot import name 'verification_summary'`, 1 error at collection.

**Mutation table.** This is the plan of the campaign of record; the oracle call runs it. Each mutant replaces one line in place (after normalising CRLF), with a `.mutbak` sibling restored in `finally`. K1: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1426_s4_corroboration_tool.py -q -n 0 -p no:randomly`. Run the unmutated baseline first. An anchor not found is INERT. Give each run a timeout and classify it from the summary line: S2 measured that a run which prints its failures may stay alive after a failing armed boot (S2 section 8), and such a run is KILLED.

| # | File | Anchor | Mutant | Property | Killed by |
|---|---|---|---|---|---|
| T1 | corroboration_tool.py | `        text = claim.strip() if type(claim) is str else ""` | `        text = str(claim).strip()` | a non-`str` claim is refused | C4 |
| T2 | corroboration_tool.py | `        if not text or len(text) > MAX_CLAIM_CHARS:` | `        if not text:` | the length cap | C4 |
| T3 | corroboration_tool.py | `        if type(asker) is not str or not asker:` | `        if False:` | no asker, no check | C5 |
| T4 | corroboration_tool.py | `        except Exception:` | `        except ValueError:` | a failing check is `UNAVAILABLE` | C6 |
| T5 | corroboration_tool.py | `                asker, text, k=RECALL_K, identity_registry=self._identities,` | `                asker, text, k=RECALL_K,` | **rule l: the asker under both ids; one count per agent** | C1 |
| T6 | corroboration_tool.py | `            callsign = live or cert.callsign` | `            callsign = cert.callsign` | the live callsign | C1 |
| T7 | corroboration_tool.py | `            named.append((callsign, self._department(cert.agent_type)))` | `            named.append((agent_id, self._department(cert.agent_type)))` | **A3: no holder id** | C1 |
| T8 | corroboration_tool.py | `                unnamed += 1` (1st occurrence, the `cert is None` branch) | `                named.append((agent_id, "?"))` | **A3: an unnamed id is not shown** | C1 |
| T9 | corroboration_tool.py | `    lines.append(PRIVACY_NOTE)` | `    lines.append(PRIVACY_NOTE + str(result.anchor_summary))` | **A3: no channel, participant or episode id in the text** | C1 |
| T10 | corroboration_tool.py | `        "unnamed_holders": unnamed,` | `        "unnamed_holders": unnamed, "summary": result.anchor_summary,` | **A3: none in the metadata** | C1 |
| T11 | corroboration_tool.py | `    if not enabled or tool_registry is None or service is None or tool_registry.get(TOOL_ID) is not None:` | `    if tool_registry is None or service is None or tool_registry.get(TOOL_ID) is not None:` | **A1: off registers nothing** | C8, C3[off] |
| T12 | corroboration_tool.py | `        allowed_departments=DEPARTMENTS,` | `        allowed_departments=None,` | the department scope | C8, C2 |
| T13 | corroboration_tool.py | `        return found or get_department(agent_type) or "no department"` | `        return "no department"` | the holder's department | C1 |
| V1 | social_verification.py | `            else _owner_keys(requesting_agent_id, identity_registry)` | `            else frozenset({requesting_agent_id})` | **rule l: the asker's sovereign-id memories left out** | C1 |
| V2 | social_verification.py | `                agent_set.add(_holder_key(aid, identity_registry))` | `                agent_set.add(aid)` | one count per agent | C1 |
| V3 | social_verification.py | `    return cert.agent_uuid if cert is not None else agent_id` | `    return agent_id` | the slot id maps to the sovereign id | C1 |
| V4 | social_verification.py | `            f"observed this across {dept_count} department{'s' if dept_count != 1 else ''}]"` | `            f"observed this across {dept_count} departments]"` | **rule k: the summary byte for byte** | C7 |
| V5 | social_verification.py | `        return verification_summary(result)` | `        return str(result.is_corroborated)` | the context returns the summary | C7 |
| D1 | agentic_dispatch.py | `                corroboration_ids = ["corroboration_query"]` | `                corroboration_ids = []` | the offer | C2 |
| D2 | agentic_dispatch.py | `                *drill_query_ids, *corroboration_ids,` | `                *drill_query_ids,` | the offer reaches the turn | C2 |
| D3 | agentic_dispatch.py | `        "corroboration_query",  # AD-1426 S4` | `        # mutant: not gated` | a persisted grant cannot offer it | C9 |
| E1 | effect_tiers.py | `    "read_record", "drill_query", "corroboration_query",` | `    "read_record", "drill_query",` | routine tier | C9 |
| E2 | agent_mode.py | `    "corroboration_query",  # AD-1426 S4: one recall over the crew's memories; writes to no store` | `    # mutant: not in plan mode` | plan mode may call it | C9 |
| W1 | runtime.py | `            enabled=self.config.belief_revision.enabled,` | `            enabled=False,` | the runtime passes the flag | C3[armed] |
| W2 | runtime.py | `            service=self._social_verification,` | `            service=None,` | the runtime passes its service | C3[armed] |

Not in the table, with the reason: the dispatcher's `check_permission` call in Section 3b has no line unique to it; C2's outsider and T12 cover the scope. The registration's position before Phase 8 is not a one-line mutant; C3's `seen == [armed]` pins it, and the oracle runs probe P6 for it.

**Operation counts (rule f).** C1, C2 and C3 assert one `recall` per call, and C5 asserts one per call for two concurrent calls and none for each refused input. Measured (P3): one recall for one service check in C1's scenario, and 40 for 40 tool calls at each P2 setting.

## 9. Phases (the orchestrator; checkpoint after each)

1. **Preconditions.** `git rev-parse HEAD`; `git diff --stat HEAD` shows only this contract (and S3's files if S3 is applied first). Each SEARCH of section 6 matches exactly once, except as section 5 allows. A Glob for `src/probos/tools/corroboration_tool.py` and `tests/test_ad1426_s4*` returns nothing; a Grep for `corroboration_query|verification_summary|_holder_key` in `src` returns nothing.
2. **Apply.** Checkpoints: `pytest --collect-only -q tests/test_ad1426_s4_corroboration_tool.py` lists 26; `gen_config_reference.py` then `--check` passes; `check_config_facade.py --update-baseline` changes exactly the two digest lines of section 5, then `--check` passes.
3. **Focused command and preflight** (section 8).
4. **Mutation campaign** T1 to T13, V1 to V5, D1 to D3, E1, E2, W1, W2 (25 rows): section 19 is the campaign of record. Compare the LF-normalised sha256 of each file in its table; rerun only the rows naming a file that differs. Restore every file and confirm with `git diff --stat` that the tree matches the end of step 2.
5. **Trackers.** Substitute `YYYY-MM-DD` in P-T1 and P-T2; run `gen_ad_ledger.py`, then `--check`, then `git diff --check`.
6. **Stage** the section 4 paths by name. Checkpoint: `git diff --cached --stat` lists exactly 16 files (12 code, data, test and generated; 4 trackers), none with more than 200 deletions.

## 10. Gate (main session only)

1. Merge main into the branch first, then regenerate the ledger pair (`gen_ad_ledger.py`, then `--check`) and, if main moved `config.py` or `config_models/`, rerun `gen_config_reference.py`, `check_config_facade.py --update-baseline` and `--check`.
2. Run the focused command on the frozen candidate.
3. Run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --preflight-only --label ad-1426-s4` and repair each cheap failure; then make both commits locally.
4. Read **Selected gate status** in `.github/agents/orchestrator.agent.md`. While it does not read `in effect from ...`, run `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1426-s4 --receipt logs/gates/ad-1426-s4.receipt.json` without `--workers`.
5. Before the merge into main, `d:/ProbOS/.venv/Scripts/python.exe scripts/nightly_status.py --check-merge`. Exit 3 means the PR waits.

Any change after the gate invalidates it.

## 11. Review (`git diff --cached`)

Brief the Diff Reviewer with properties to verify:
- With `belief_revision.enabled` off (the default), `register_corroboration_tool` registers nothing, the offer block adds nothing (its first test is `registry.get`), and every other block of `_run_reserved` is unchanged.
- The answer text and `metadata` are built only from `is_corroborated`, `corroboration_score`, `corroborating_agent_count`, `independent_anchor_count`, `cascade_risk`, `len(matching_departments)` (inside `verification_summary`) and callsign and department pairs. Nothing reads `anchor_summary`, `query`, `total_matching_episodes` or any episode. No holder id reaches the output.
- `check_corroboration` without `identity_registry` behaves as at the base: the exclusion is `requesting_agent_id not in ids` (as `frozenset({id}).isdisjoint(ids)`), and `_holder_key(aid, None)` is `aid`. With it, the asker is left out under `_owner_keys` and each holder is counted under its sovereign id.
- `verification_summary` holds the three branch texts of the base's `get_verification_context`, byte for byte (the em dash included), and `get_verification_context` returns it after the same `try`.
- Every refusal in `invoke` returns before the service is called; a raised `Exception` gives `UNAVAILABLE` and a warning; `CancelledError` propagates.
- `ProbOSRuntime.start` registers before `finalize_startup` is entered, after `_social_verification`, `identity_registry`, `callsign_registry`, `tool_registry` and `ontology` are set (section 16).
- The new code calls no trust method, confidence writer or store writer.
- Every condition stated in a docstring, comment, the setting's description, the profile row, the tool's description and the trackers is the check the code makes (rule a): no "never", "only" or "cannot" without a cited line.
- The consumers that must accept the change: `WorkItemAgenticExecutor._run_reserved` and its plan-mode classification test; `ToolRegistry.check_and_invoke` (permission before invoke, context `agent_id`); the effect table and `earlier_lookup.LOOKUP_TOOL_IDS`; `SocialVerificationService`'s existing tests; the config reference, profile and facade checks; the stasis census; S1's and S2's armed boots.

## 12. PR body

> AD-1426 S4 (`Refs #2074`). Armed (`belief_revision.enabled`, default false), the runtime registers the crew tool `corroboration_query` before the proactive loop starts. An agent in the six crew departments, ensign upward, gives one claim and learns whether other crew members' memories corroborate it, the score, how many have an independent anchor, whether it reads as an echo, and who holds them, by callsign and department. One call makes one `SocialVerificationService.check_corroboration` call. Given the identity registry (a new keyword), the asker's own memories are left out under its slot and sovereign ids and each holder is counted once. The summary line `get_verification_context` returned is now `verification_summary`, shared with the tool byte for byte. The privacy conditions are in the contract's section 3 (`prompts/ad-1426-s4-corroboration-tool.md`) and the module docstring. A test plants a marker in peers' memory text, reflections, ids, channels, threads and participants, and checks that neither the tool result nor the agent's next request carries it. Off, nothing is registered and the dispatcher offers nothing new. Tests: `tests/test_ad1426_s4_corroboration_tool.py` (9 functions, 26 cases); `tests/test_ad1356_s2_tool_effect_table.py` names the new routine member. Review: <rounds and outcome>. Gate: `ad-1426-s4`, <full | selected, <n> targets | full fall-back: <reasons>>; receipt `logs/gates/ad-1426-s4.receipt.json`. **The flag stays off after the merge. Before arming it, the Captain decides whether a peer's direct-message memories may make that peer a named holder (contract section 3).** Live check once armed and restarted: the vessel log line `AD-1426 S4: corroboration_query registered`.

## 13. What this does not change

- `check_cascade_risk`, the Ward Room's cascade path and every other caller of `SocialVerificationService` (none passes `identity_registry`).
- `EpisodicMemory`, recall and its weights; trust; the belief shadow ledger and S1 to S3's paths; `drill_query`.
- `config/system.yaml` and every profile: nothing arms the flag. No new setting.
- The private-conversation filter (section 3, the Captain's decision) and the apply step of #2074 design point 4.
- `ui/` and the event registry.

## 14. Tracking

- `PROGRESS.md` (P-T1), `DECISIONS.md` (P-T2), the ledger pair (regenerated).
- `docs/development/roadmap.md`: no row (no BF).
- #2074: with S1 to S4 merged, the orchestrator checks the issue's acceptance lines A1 to A4 against the four contracts before changing its state, and ticks epic #2073's checklist line for #2074.

## 15. Acceptance criteria

- The 26 new cases pass and every focused file stays green.
- **A3:** the tool returns corroboration status and holders by callsign and department. Its output and metadata carry no peer memory text, reflection, episode id, channel, thread, participant or holder id (C1; T7 to T10, V1 to V3 killed); the agent's next request carries none (C2).
- **A1 (S4's surface):** off, nothing is registered or offered (C2, C3[off]; T11 killed); a direct call gets "not found" (C2).
- **Rule l:** the asker is not a holder of its own claim under either id (C1; T5, V1 killed).
- **Rule k:** the extracted summary is the base's text for each branch (C7; V4, V5 killed).
- **Rule d:** the tool is registered at Phase 8's entry on an armed boot (C3; W1, W2 killed).
- The preflight is green; the facade baseline changes in the two digest lines of section 5 and nowhere else.
- T1 to T13, V1 to V5, D1 to D3, E1, E2, W1 and W2 KILLED.
- No file outside section 4 changed.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-17, origin/main `19bab3ec`)

| Claim | Location |
|---|---|
| Base commit | `git log --oneline -3`: `19bab3ec4 Merge pull request #2187 ...` |
| `drill_query`: id, scope, error marks, `_refused`, `invoke`, register | `tools/drill_query_tool.py:36`, `:42-44`, `:70-77`, `:200-201`, `:285-305`, `:365-389` (`:376-377` the scope sentence) |
| AD-567f privacy principle | `cognitive/social_verification.py:7-8`, `:323-324` |
| `CorroborationResult` fields; the "Callsigns" comment | `:26-41`, `:39` |
| `ProvenanceValidationResult`; ancestry ids | `:59-66`, `:254-261`, `:299-306` |
| BF-963 `_owner_keys` | `:76-93` |
| `check_corroboration` signature, BF-920 docstring, recall, exclusion, anchor gate | `:337-344`, `:345-353`, `:360`, `:362-366`, `:369-375` |
| Aggregation (ids into `agent_set`), count, score | `:398-421`, `:405-407`, `:447-457` |
| `anchor_summary` | `:481-489` |
| Events: provenance; corroboration with `claim_preview` and ids | `:491-509`; `:526-542` (`:535`, `:536`) |
| `get_verification_context` | `:701-732` |
| The service is built with the emitter when `social_verification.enabled` | `startup/cognitive_services.py:740-750`; `config_models/knowledge.py:403-421` (`enabled: bool = True`, `expose_episode_content: bool = False`) |
| `BeliefRevisionConfig` | `config_models/knowledge.py:424-441` (`:432-434` the description's last two strings) |
| Runtime order | `runtime.py:766` (`callsign_registry`), `:2916` (`identity_registry`), `:3145` (`_social_verification`), `:3503` (`tool_registry`), `:3581` (`ontology`), `:3781-3788` (enrolment, Phase 8, `finalize_startup`), `:3826-3833` (`drill_query`'s registration) |
| The proactive loop starts in Phase 8 | `startup/finalize.py:4773` |
| Dispatcher: gated ids, department order, registry, identity, drill offer, union, BF-965 and plan mode | `cognitive/agentic_dispatch.py:146-159`, `:556-560`, `:2991`, `:3057-3063`, `:3701-3712`, `:3828-3839`, `:3846-3855` |
| Registry: not found before permission; context `agent_id` | `tools/registry.py:417-418`, `:421-468`, `:495-501` |
| Caller-input mark; `refuse_undeclared_params` | `tools/protocol.py:97`, `:106-115`, `:196-218` |
| Effect table; lookup set | `tools/effect_tiers.py:29-38`; `cognitive/dm/earlier_lookup.py:42` |
| Plan-mode allowlist | `cognitive/agent_mode.py:68-85` |
| Identity lookups; certificate fields; issuing | `identity.py:773-794`, `:167-177`, `:893-903`, `:946-959` |
| Live callsign | `crew_profile.py:780-782` |
| Departments | `cognitive/standing_orders.py:46`, `:63`, `:75`, `:80-82`; `ontology/departments.py:65-73` |
| Sovereign id for episodes; slot mapping | `cognitive/episodic.py:472-478`, `:481-492` |
| Recall: cost, threshold, hybrid; anomaly events; `seed` | `episodic.py:3536-3557`, `:3583-3601`, `:3634`, `:3673-3674`; `:1566-1597`; `:1906-1912` |
| Anchor fields | `types.py:527-568` (`:542` channel, `:547` participants, `:554` thread) |
| Private-channel anchors | `cognitive/dm/reply_pipeline.py:2650` (`channel="dm"`), `routers/chat.py:846` (`channel="captain_chat"`) |
| BF-923: a DM is private to its two parties | `tests/test_bf923_episodic_recall_callers.py:363-394` |
| `corroboration_verified` has no persistence class | `event_persistence.py:119` (`GRANDFATHERED`), `:211` |
| Capability-gap pattern | `cognitive/decomposer.py:52-59` |
| Source scans of the touched functions | `tests/test_ad1156_plan_execute_mode.py:936-950`; `tests/test_ad1239_mcp_before_the_browser.py:313-316`; `tests/test_ad722b_5a_federation_telemetry_relay.py:2050-2056`; `tests/test_bf908_crew_scope_token.py:944-951`; `tests/test_issue1419_failed_start_rollback.py:161-164` |
| The effect-table pins | `tests/test_ad1356_s2_tool_effect_table.py:44-45`, `:93`, `:100`, `:104`, `:124` |
| Stasis census patterns | `tests/test_ad1375_s1a_conclusions_and_census.py:28-32` |
| Test helpers reused | `tests/test_ad1139_oracle_query_tool.py:119-129` (`_NoToolLLM`), `:231-256` (`_agentic_runtime`); `tests/test_ad628i_drill_query_tool.py:92-103`, `:436-477` (the pattern of C2); `tests/test_ad1426_s2_episode_contradictions.py:46-57`, `:492-510` (the patterns of `_crew` and C3); `tests/test_ad1346_admission_service.py:122-143` (the identity registry's two-step start) |
| Preflight checks; architecture gates and layers | `scripts/run_test_gate.py:1226-1257`; `scripts/check_architecture_principles.py:160-168`, `:187-188`; `docs/development/architecture-baseline.yaml:12-17` |
| Ledger status words | `scripts/gen_ad_ledger.py:126-132` |
| Config documents | `docs/development/config-reference.md:727-734`; `config-profiles.yaml:719-734`; `config-facade-baseline.yaml:822-830` |
| Tracker anchors | `PROGRESS.md:1-3`; `DECISIONS.md:11-13` |
| Line endings | `git ls-files --eol` on the 12 edited tracked files: all `i/lf w/crlf` |

## 17. Absence Verified (2026-12-17 at `19bab3ec`)

| # | Claim | Run | Found | Holds |
|---|---|---|---|---|
| A1 | `get_verification_context` has no production caller | Grep `get_verification_context\(` in `src`, `tests` | `social_verification.py:701` (the definition); `tests/test_social_verification.py:459`, `:466`, `:489` | yes |
| A2 | `check_corroboration` has no production caller besides `get_verification_context` | Grep `check_corroboration\(` in `src` | `social_verification.py:337` (definition), `:715` (inside `get_verification_context`) | yes |
| A3 | The new names are free | Grep `corroboration_query\|verification_summary\|_holder_key` in `src`, `tests`, `config` | no match. (`render_verification` is taken by `probos.avatars.render_verification`, hence the name `verification_summary`) | yes |
| A4 | No code in `src` subscribes to `corroboration_verified` | Grep `CORROBORATION_VERIFIED\|corroboration_verified` over the repo | `events.py:650-651`, `event_registry/tool_use.py:14`, `event_persistence.py:211`, `social_verification.py:532`; tests `ad1433_eventtype_members.py:150`, `test_ad1195_event_persistence_contract.py:129`, `test_social_verification.py:592` | yes: declarations, the emitter and tests only |
| A5 | No test pins the text of `belief_revision.enabled`'s description | Grep `leaves every path as before\|recall weight or agent's trust value` in `tests` | none | yes |
| A6 | No doc or config lists the routine tool set | Grep `drill_query` outside `src`, `tests`, `logs` | prompts, `PROGRESS.md`, `DECISIONS.md`, `config/standing_orders/training_officer.md` (Tucker's orders name his tool), `docs/development/stasis-census.md:84` (a time-reader row, not a tool list) | yes |
| A7 | No seam contract names a touched symbol | Grep `social_verification\|drill_query\|check_corroboration\|tools/` in `docs/development/seams` | none | yes |
| A8 | The tests that pin tool sets are the 13 files of section 8 | Grep `ROUTINE_TOOL_IDS\|ELEVATED_TOOL_IDS\|PLAN_MODE_TOOL_IDS\|_GATED_TOOL_IDS\|LOOKUP_TOOL_IDS` in `tests` (files) | 13 files, each in section 8's table; Grep `drill_query` in `tests`: only `test_ad628i_drill_query_tool.py` and `test_ad1356_s2_tool_effect_table.py` | yes |
| A9 | `tools` is not an architecture layer | Read `architecture-baseline.yaml:12-17`; `tests/test_layer_boundaries.py:16-27` | layers substrate, mesh, consensus, cognitive, experience; `LAYER_MAP` has no `tools` | yes |
| A10 | No test reads `ProbOSRuntime.start`'s first `finalize_startup(` in a way S4's comment could move | Grep `getsource\(ProbOSRuntime.start\)` in `tests` | 9 files; `test_ad722b` indexes `finalize_startup` (S4's comment, after `organize_fleet` at `runtime.py:3051`, keeps the order) and `test_bf908` indexes `finalize_startup(` (S4's comment does not contain it) | yes |

## 18. Prior Art and Blind Spots (date used: 2026-12-17)

**Internal.** `docs/research/crew-belief-consistency.md` (§3, row 7 at `:62`, and §11 rank 1) is #2074's source and names this tool. `prompts/archive/ad-567f-social-verification-protocol.md` deferred it (cited at `social_verification.py:350-351`). BF-920 marked the path not live. BF-963 (`_owner_keys`) is the two-id fact this slice reuses. BF-923's DM rule is the precedent for the Captain's decision. AD-600's expertise directory (transactive memory, "who knows what") is the nearest crew-facing analogue; it is not reused, because it answers by expertise, not by memory of a claim.

**External (two searches; summaries from the search results, not the papers read in full).**
- *Collaborative Memory* (Rezazadeh et al., arXiv 2505.18279, ICML 2025): private memory visible only to its owner, shared memory by policy, and a per-agent read view built from current permissions. **Adapt** for the Captain's decision (option A): a private conversation's memory belongs to no other agent's read view, and a holder's name is part of that view. Not built here (section 3). https://arxiv.org/abs/2505.18279
- *PiSAs* (arXiv 2607.05318): shared memory in multi-user agent systems is a persistent cross-user leakage surface that privacy instructions alone do not remove. **Absorb** as the reason the privacy rule is enforced in code (the answer is built from named fields) and not in the tool's description. https://arxiv.org/abs/2607.05318
- `docs/research/reference-projects.md`: the "Governed Collaborative Memory" row (last reviewed 2026-10-25) was considered and not re-read: it governs which proposals enter shared memory, not who may learn of a private one. No other row bears on this slice.

**Blind spots (named, and what S4 does).**
1. **Existence disclosure.** This is the Captain's decision in section 3.
2. **Own memories crowd out peers.** The asker's memories count toward the 10 recalled before they are left out. An asker with many matching memories may then see "none" while peers hold matches. The answer says so ("yours among them"); a larger k was rejected (section 3).
3. **Embedding similarity is not agreement.** A peer's memory that contradicts the claim matches it as well as one that supports it, so "corroborated" means "others remember something close". This is the service's model, unchanged; the tool's text says "memories that corroborate", the service's own word. *Considered, deferred:* a stance check belongs with the trial of #2074 design point 4.
4. **An unstarted memory answers "none".** Recall returns `[]` without a collection (`episodic.py:3583-3584`). The runtime starts the memory before Phase 8, so a turn does not meet it; the tool does not tell the two apart.
5. **The event carries holder ids to the emitter.** Section 3, "Outside the tool's answer". It goes to the Captain's side, not to an agent.
6. **Rank inflation by asking.** A tool call counts as an agent's lookup (`earlier_lookup.py:42`); the tool moves no trust.

## 19. Oracle (executed results, 2026-12-17)

**Tree.** `G:\tmp\arch-oracle-2074s4`, detached at origin/main `19bab3ec` and clean before the run (the orchestrator's statement; the bridge does not allow `git -C <oracle>`, so this call did not re-check it). Interpreter `d:/ProbOS/.venv/Scripts/pytest.exe` with `-o pythonpath=G:/tmp/arch-oracle-2074s4/src -o addopts= -n 0 -q -p no:cacheprovider --rootdir G:/tmp/arch-oracle-2074s4`, run unlocked beside another lane's gate. A probe printed `probos` imported from `G:\tmp\arch-oracle-2074s4\src\probos\__init__.py`; the B1 run, pointed at this worktree's `src`, imported from there.

**Application.** Probe `G:\tmp\arch-probe-2074s4\test_probe_apply.py` parsed this contract's fenced blocks and applied them with an exact-match replace that refuses a SEARCH found zero or several times, after LF normalising, writing each file back with its own line endings. Order: S3's two tracker blocks (its section 6, "Section 7: trackers"), then this contract's 20 SEARCH/REPLACE pairs and 2 new files. All 22 SEARCHes matched exactly once; **P-T1 and P-T2 still match exactly once after S3's text is inserted**, and S4's entries land above S3's (`PROGRESS.md:3` and `:9`, `DECISIONS.md:13` and `:19` in the oracle). Every REPLACE reads back once; both new files equal their blocks byte for byte. Line counts from the probe's block arithmetic: new module 249 lines, new test file 414; `social_verification.py` +48 -25, `agentic_dispatch.py` +15 -1, `agent_mode.py` +1, `effect_tiers.py` +4 -3, `runtime.py` +13, `knowledge.py` +4 -1, `config-profiles.yaml` +3 -2, the effect-table test +6 -3, each tracker +6.

**Campaign of record.** Base tree `19bab3ec` plus the application above (S3's source files not applied: S3 and S4 share no source file). LF-normalised sha256 of the files the campaign and the runs below used (a Builder file that differs reruns the rows naming it):

| File | sha256 | Rows |
|---|---|---|
| `src/probos/tools/corroboration_tool.py` | `5966642358201e76ed09afb67bb5363455700370bd4a7ca10e389b17c2ba6d60` | T1 to T13 |
| `src/probos/cognitive/social_verification.py` | `507f8e3a2cdb327b062ccb465ef17e070b4c8204159ce1f17f86b07cfc116a29` | V1 to V5 |
| `src/probos/cognitive/agentic_dispatch.py` | `9c1cd1438dda0c563e7edafe1b515ca29eb05ef805dae92830e5e6898e1566a7` | D1 to D3 |
| `src/probos/cognitive/agent_mode.py` | `9faf6c0820229290666e601cf44d61190b5a49dafd668605ead2e18d4a1d625e` | E2 |
| `src/probos/tools/effect_tiers.py` | `34392559928cce55daba5fec7d944e91b282564351cadee4570f6d86c631e62c` | E1 |
| `src/probos/runtime.py` | `ea253faaee83ec2b22e669087ea95df70fb3eede194bda326af9d93b9ca6b194` | W1, W2 |
| `src/probos/config_models/knowledge.py` | `0799ab38815378fdf9aabf87ecc9111eef71bb9ef804efea9427e568b5ab2e01` | none |
| `docs/development/config-profiles.yaml` | `6095b7a5330c4bb7ab673e580ee16231266f7d5366ee2617aada6945e4892179` | none |
| `tests/test_ad1426_s4_corroboration_tool.py` | `dcfc22557fc3e8b838df67da4d4778d8e0f55f36248c89e5dcb07307e7533796` | all |
| `tests/test_ad1356_s2_tool_effect_table.py` | `0f37a67d715688f6665a5f2d54e66409d9c92af28ed69710d43f78cf07ee2699` | none |

**Results.**

| Run | Result |
|---|---|
| New file | **26 passed in 43.73 s**; C3[armed] 19.21 s, C3[off] 10.78 s, C1 8.75 s (the embedding model's first load), every other case under 0.2 s; the process exited by itself |
| B1: new file against the base `src` (this worktree) | 1 error at collection: `ImportError: cannot import name 'verification_summary' from 'probos.cognitive.social_verification'` |
| Focused command, part 1 (the first 17 files of section 8, the new file to `test_ad1378_s1_hearing_tool.py`) | **1257 passed, 2 skipped in 327.62 s** |
| Focused command, part 2 (`test_ad1279`, `test_ad1323`, `test_ad722b`, `test_bf908`, `test_issue1419`, `test_ad828`, `test_ad1375_s1a`) | stopped at its 300 s bound at about 95% of its cases, no failure printed before then |
| Focused command, part 3 (S1's and S2's files, `test_config_reference_current`, `test_ad1185_config_profiles`, `test_ad1270e1_config_facade`, `test_layer_boundaries`, `test_ad1184_ad_ledger`) | **337 passed, 5 failed in 80.26 s.** The 5 are the three generated files this call could not regenerate, as expected before phase 2: `config-reference.md` stale (1); the facade `--check` with exactly two problems, `facade-schema-digest` for `BeliefRevisionConfig` (`4ff2e745...` to `dfb6e73e03208492be96199c1447fbcefdfa2568479bd706d866eccbba3c5026`) and `SystemConfig` (`f9a38f62...` to `64ce1bf05bb475ad014300dee1437fcb72018bdfea1abe80ec930710aa24ec00`) (1); the AD ledger stale after the S3 and S4 tracker blocks (3). S1's and S2's armed boots, the profile check (the new row text) and the layer check are green |
| P7 text scans (`test_probe_text.py`): the new module, every REPLACE, the test file, the three commit texts and the PR body against fix, clos, resolv; P-T1, P-T2, the PR body and the commit texts against the ledger's status words (`\b`, as `gen_ad_ledger.py:126-132`) | 26 texts, **no hit** |

**Probes** (`test_probe_oracle.py`, `test_probe_base.py`).

| Probe | Result |
|---|---|
| P1, rule k (the base half, against this worktree's `src`) | `get_verification_context` at the base returned C7's five literals, equal as `str` and as UTF-8 bytes (the em dash included): cascade, one department, two departments, unverified, unavailable. C7 passes on the oracle, so base and candidate give the same five lines |
| P2, cost | a real `EpisodicMemory`, 20 tool calls per row: 200 memories, hybrid off: median 10.4 / 15.4 ms (20 / 500 characters), maximum 17.3; hybrid on: 13.8 / 16.7, maximum 20.3; 2,000 memories, hybrid off: 11.9 / 17.1, maximum 19.3; hybrid on: 15.6 / 22.5, maximum 24.9. Rerank off (the default, `config.py:984`); `config/system.yaml:137` arms hybrid recall. The four memories shared one vector store in one temporary directory (the seed counts show it: 200, 0, 1,800, 0), so the hybrid rows' keyword index may have held fewer documents than their vector store |
| P3, recall count | 1 recall for one `check_corroboration` in C1's scenario; 40 recalls for 40 tool calls in each P2 row |
| P4, what the tool leaves out (C1's scenario) | `matching_agents`: Scotty's and Bones's sovereign ids and `ghost-7`. `anchor_summary`: `shared_channels` `["dm", "ward_room"]`; `unique_participants` the four peers' participant markers (MARK four times); `provenance_validation.ancestry_details` `[]` (no pair shares an origin), so no episode id there. The marker reaches `anchor_summary` only through `unique_participants`. Without `identity_registry` (every existing caller) the same check counts 5 agents: Troi's sovereign id and Bones under both ids, the two base defects of section 2 |
| P5, the event | `corroboration_verified`, keys `requesting_agent` (`troi-0`), `claim_preview` (the claim), `corroborating_agents` (the three holder ids, `ghost-7` among them), `corroboration_score` (0.765), `anchor_independence_score` (1.0) |
| P6, rule d | armed boot (`SystemConfig` default but the flag, mock memory, as C3): the registration's log record is index 420 of 540 and `Startup [finalize]: starting` is 421, the next record. This boot does not start the proactive loop (`proactive_cognitive.enabled` false, no Ward Room), so the loop's own line is absent; `proactive_loop.start()` is inside `finalize_startup` (`startup/finalize.py:4773`), after that record. The probe passed in 25.5 s and its process then stayed alive (the aiosqlite pattern S2 measured); the bridge gives no way to stop it, so it ran until the 10-minute background limit |
| Inputs, rule e | C4 executed: NaN, infinity, `10**400`, `7`, `True`, a list, a dict, `None`, missing, `""`, blank, 501 and 10,000 characters are each refused with `INVALID_CLAIM` and no recall; C5: exactly 500 after trimming is accepted, an extra parameter gets `UNKNOWN_PARAMETER`, a missing or non-`str` asker gets `NO_ASKER`, all before the recall |

**P8, the Captain's question (evidence only).** Driven through the real `WardRoomService` (`get_or_create_dm_channel`, `create_thread`, `create_post`) with a real `EpisodicMemory` and identity registry: Bones opens a DM thread with Scotty and Scotty replies, both with the claim's words. The channel is `dm-bones-0-scotty-0`, type `dm`. Two episodes are stored, one per post, each under its author's sovereign id only. Their anchors: `channel` `ward_room`, `channel_id` the DM channel's id, `participants` the author's callsign only (`["Bones"]`, `["Scotty"]`), `source_origin_id` `wr-thread:<id>` and `wr-post:<id>`, `department` empty (this probe gave the Ward Room no ontology; the vessel's does). No anchor marks the episode as a DM; the reply's `user_input` holds the channel name `dm-bones-0-scotty-0`, the thread's holds an empty name. The global `EpisodicMemory.recall` returned both to a third agent's query. The tool, asked by Troi, answered `[CASCADE RISK: 2 crew echo this claim but none have independent evidence]` and `Holders: Bones (medical), Scotty (engineering).`: it names both parties of the private conversation and says they echo each other. **The recommendation stands and is firmer:** option A, filtering through the channel's type by `channel_id`, because the anchor's `channel` cannot tell a DM apart. The Captain-chat anchors (`dm`, `captain_chat`) were read, not run.

**Mutation campaign** (`test_probe_mutants.py`; each row one line, a child `pytest` bounded to 60 s, the file restored and its LF hash rechecked after each run; K1 without C3, the W rows C3 alone, T11 the whole file). Unmutated baseline: 24 passed (K1 without C3). A first campaign run is void: its children got `pythonpath` with backslashes, which `-o` splits as shell escapes, so they imported another `probos` tree and every row, the baseline included, errored at collection. The rows below are the second run.

| # | Result | Killing cases | Child run |
|---|---|---|---|
| T1 | KILLED | C4 [missing, none, nan, inf, huge-int, int, bool, list, dict] | 10.0 s |
| T2 | KILLED | C4 [501, 10000] | 11.3 s |
| T3 | KILLED | C5 | 11.8 s |
| T4 | KILLED | C6 | 9.4 s |
| T5 | KILLED | C1, C2 | 10.4 s |
| T6 | KILLED | C1, C2 | 12.5 s |
| T7 | KILLED | C1, C2 | 9.5 s |
| T8 | KILLED | C1, C2 | 9.6 s |
| T9 | KILLED | C1, C2, C5 | 10.8 s |
| T10 | KILLED | C1 | 10.5 s |
| T11 | KILLED | C8, C3[off] (whole file) | 46.9 s |
| T12 | KILLED | C8, C2 | 16.1 s |
| T13 | KILLED | C1, C2 | 21.1 s |
| V1 | KILLED | C1, C2 | 17.8 s |
| V2 | KILLED | C1, C2 | 16.3 s |
| V3 | KILLED | C1, C2 | 16.1 s |
| V4 | KILLED | C7[one-department] | 18.3 s |
| V5 | KILLED | C7[cascade, one-department, two-departments, unverified] | 15.3 s |
| D1 | KILLED | C2 | 12.5 s |
| D2 | KILLED | C2 | 10.3 s |
| D3 | KILLED | C9 | 14.1 s |
| E1 | KILLED | C9 | 12.6 s |
| E2 | KILLED | C9 | 9.7 s |
| W1 | KILLED | C3[armed] (C3 alone) | 40.7 s |
| W2 | KILLED | C3[armed] (C3 alone) | 34.5 s |

25 of 25 KILLED; none SURVIVED, INERT, INVALID or timed out. Every anchor matched exactly once (T8 at its first occurrence), every child exited by itself, and after each row the file's LF hash equalled the one in the campaign table above. Results file: `G:\tmp\arch-probe-2074s4\mutants2.txt`. **A Builder whose files match the hashes above does not rerun the campaign.**

**Decisions measured, not assumed.**
- *Privacy (A3, rule j).* The service's result does carry peer data the tool must leave out: participant markers in `anchor_summary.unique_participants`, the `dm` channel in `shared_channels`, holder ids in `matching_agents` (P4). C1 shows none reaches the answer or the metadata, and C2 shows none reaches the agent's next request.
- *Identity (rule l).* Without the new keyword the check counts 5 agents in C1's scenario, the asker among them; with it, 3 (P4). The two base defects of section 2 are real, and the keyword removes both.
- *Cost (rules f, g).* One recall per call and at most 25 ms per call at 2,000 memories (P2, P3): no time bound is needed beyond the claim cap and the fixed k.
- *Registration order (rule d).* Registered at Phase 8's entry, the record just before `finalize_startup` logs its start (P6; C3's `seen == [armed]`).
- *DM holders (the Captain's decision).* The tool names both parties of a Ward Room DM (P8). The decision stays the Captain's, before arming; the recommendation is A.

**Not run here** (the bridge allows only `pytest.exe` and `scripts/ad_ceiling.py` among interpreters): the preflight (`run_test_gate.py --preflight-only`), `gen_config_reference.py` and `check_config_facade.py --update-baseline` then `--check` (the facade `--check` did run inside `test_ad1270e1`, and its two digests are recorded above; the regenerated reference line is not), `gen_ad_ledger.py` and its `--check`, `git diff --check`, and `git diff --stat` on the oracle (the line counts above come from the probe's block arithmetic). The orchestrator runs them in phases 2, 3 and 5. The part of the focused command past its bound is also not run here; the build's focused run covers it.

## Revision 1, 2026-12-17 (after the oracle run of section 19; the decisions are the Architect's)

1. **The size was an estimate; it is measured and over the guide.** 337 production and data lines (module 249) and 420 test lines, about 757 before the trackers, not 590. Kept as one slice for the reason in the header. Changed: the header's size line; the hard stop "module above 240 lines", now "other than its 249-line block"; the architecture-fitness row, "about 215", now 249 (under the 500-line trigger, `check_architecture_principles.py:187`).
2. **The event's payload was understated.** `corroboration_verified` also carries `corroboration_score` and `anchor_independence_score`, and its holder ids include an id with no certificate (P5). Section 3, "Outside the tool's answer", now says so. No code changes: the event is the service's existing behaviour and goes to the runtime's emitter, not to an agent.
3. **The DM premise is measured, and option A's filter is made precise.** A Ward Room DM's episodes are anchored `ward_room`, not `dm`, and the tool names both parties (P8). Section 3 now states the measured anchors, and option A filters through the channel's type by `channel_id`.
4. **The draft's P4 expectation was partly refuted.** It expected the marker in the ancestry ids "if any pair shares an origin"; in C1 no pair does, `ancestry_details` is empty, and the marker reaches `anchor_summary` only through `unique_participants`. T10 is killed through that field alone (C1); T9 also by C1's last-line check, C2's marker check and C5's exact answer (table above). No test changed: C1 already plants the marker in the participants.
5. **Every claim marked *not executed* is now executed** or listed under "Not run here": B1 (section 8), the cost (section 3), the recall counts and the focused duration (section 8). C1's premises (six seeded memories recalled, past the anchor gate, corroborated, 3 holders over 3 departments), C2's (no other tool offered to an in-scope agent of `_agentic_runtime`), C3's (the runtime's service holds the memory passed in) and the `wraps=` recall counter all held: 26 passed.

6. **The facade expectation of section 5 holds.** The facade `--check` on the oracle reported exactly the two `schema_sha256` changes the hard stop names (`BeliefRevisionConfig`, `SystemConfig`), with the new digests in section 19; after `--update-baseline` the baseline should show exactly those two lines. The profile check accepted the new row text.
7. **Mutation outcomes are recorded.** 25 of 25 KILLED (section 19); the table of section 8 is unchanged, and the extra killers the run found (for example C2 for T5 to T8) are listed in section 19.

No code or test block changed in this revision; the oracle's files are the campaign of record.

## Revision 2, 2026-12-18 (an amendment by the orchestrator after review round 1, `gpt-6.1-sol`; a mechanical deletion, not a decision)

Review round 1 found one size finding and one scheduled finding. **Size (P3, deleted here):** `_crew` in the test file of section 7 started the identity registry twice, `await identities.start()` and then `await identities.start(instance_id=SHIP, vessel_name=VESSEL, version="1")`; the reviewer showed by execution that the second call alone gives the same state (one connection, callsign `Bones`, agent type `surgeon`), so the first line is deleted from the fenced block and from the test file. The deleted line is the only change: no assertion, case count (26), function count (9) or mutation row changes. The LF sha256 of the test file is therefore no longer the one pinned in section 19; every mutation row names that file, so the table is the campaign of record up to this one deleted line. **Scheduled, not repaired (P2, injected-only, not a regression):** a caller that passes the SOVEREIGN id as the requester, instead of the slot id the dispatcher passes (`tools/registry.py:496`), gets its own memory counted, as at the base (`_owner_keys` maps a slot id to its sovereign id and not the reverse); the tool's production path is unaffected. It is recorded on #2074 for a later change to `check_corroboration`.
