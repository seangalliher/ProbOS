# AD-1428 S3 (#2076): independent convergence: each converged reading of the group chat gate is assessed by rule over the evidence of the messages it compared; shadow stores it, enforce keeps a dependent convergence going up to the existing round caps

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-20 (re-anchored I-X3 on S4's re-anchored Q-X1)
**Revised by:** claude-architect (Claude Code, Opus 5.5), 2026-12-20 (round 1 repairs; round 2 repairs: the event-reader census, the recording condition, the evidence-read census, #2209)
**Status:** drafted; built only after the #2076 batch (S1 + S2 + S3b) has merged, and after S4 in the stack (section 13). Nothing here is executed. **Owning issue:** #2076 (AD-1428), a slice of epic #2073 (AD-1425). The PR refers to it with `Refs #2076`; the Captain's three decisions remain (decision 3 arms enforce), so #2076 stays in progress after this PR.
**Base:** main after the batch and S4 merge. Blocks on files the batch edits are written against the batch candidate (staged tree `d080a4b4faaea289ae232e7f712c280442707d6b` on base `862ea38d3ff45b04cdefdc14083d59ccb76a97f5`, read in `G:\tmp\arch-oracle-2076b`). S4 edits none of S3's source files; the two blocks that sit on lines S4 and #1929 also change (I-X3, I-K1/I-K2) carry a re-anchor rule (section 13).
**Number:** AD-1428, assigned in the title of #2076. No BF. No new number is allocated (the ceiling stated for this lane is AD-1433; `ad_ceiling.py` was not run in this call, which ran no python).
**Kind:** a behaviour slice with three modes. `group_chat.independent_convergence` is `off` by default: nothing is built and the fan-out's code path awaits nothing new. `shadow` assesses each converged reading of the AD-915 gate and stores it; no reply, speaker, turn, ending, trust value or credit changes (its evidence read reports AD-607 anomalies as every evidence read does: section 3, "Tasks"). `enforce` also changes when a chat ends, which the crew sees: the Captain arms it, after the baseline and the shadow data (#2076 decision 3).
**License posture:** no new dependency.
**Estimated size:** about 490 production lines (one new module about 355, of which about 70 are its docstring; edits about 135 in 17 SEARCH and REPLACE blocks across 5 files), 3 test-file blocks, about 680 test lines in one new file, 2 tracker blocks, two regenerated documents. Below the plan's "about 550"; section 3 says why there is no split.
**Estimated tests:** 27 new functions, 49 collected, in one new file; none changed or removed.
**Text:** all new text is ASCII. No added prose line (comment, docstring, log text, tracker, commit or PR text, this contract) holds the three banned stems; a code line that calls an existing API by its own name may (I-M1's sovereign id lookup, and the fakes' release method in the tests).

## 1. Interface

| Item | Value |
|---|---|
| Setting | `group_chat.independent_convergence: Literal["off", "shadow", "enforce"] = "off"` (`GroupChatConfig`, `config_models/experience.py`) |
| Module | `probos.cognitive.independent_convergence`: `IndependenceReading` (frozen; `independent`, `continues_chat`, `params()`), `WindowCounts`, `manifest_episode_ids`, `model_diversity`, `score_window`, `IndependentConvergence` (`mode`, `assess(window, *, round0)`, `record(*, thread_id, readings)`), `build_independent_convergence`; constants `MODES`, `ASSESSING_MODES`, `STATES`, `MODEL_STATES`, `MIN_ANCHORED_DEPARTMENTS`, `MAX_EPISODES_READ`, `ASSESS_TIMEOUT_SECONDS` |
| Store | S1's `DeliberationShadowStore` gains `record_independence(*, thread_id, readings) -> bool` and the table `independence_shadow_event` in `deliberation_shadow.db` (schema version stays 1) |
| Built at | `ProbOSRuntime.start`, right after `self.ontology` is set; only when the mode is not `off` and S1's store is running |
| Read at | `_fan_one_round`, after the facilitator's decision and before AD-955's room signals, only when the gate read converged; stored in one batch at the end of `group_chat_fanout` when the fan-out made at least one reading |
| Receipt label | `ad-1428-s3`, or `ad-1428-s3-s4` if it rides S4's gate (section 10) |

**The row** (`independence_shadow_event`, one per converged reading of the gate in a fan-out that is not a task room): `recorded_wall`, `thread_id`, `mode`, `state`, `round0`, `window_replies`, `voices`, `departments`, `episodes_asked`, `episodes_capped`, `episodes_counted`, `anchored_voices`, `anchored_departments`, `model_state`, `model_families`, `independent`, `continued`. No reply text, episode id, callsign or agent id.

## 2. Problem

| Item | Evidence (batch candidate) | Consequence |
|---|---|---|
| A group chat ends when its recent agent messages overlap in words | `chat_facilitator.py:338-357` (`is_converged`: mean pairwise Jaccard over at least `min_messages` turns of at least `min_agents` agents); `:370-372` (converged: only addressed members speak); `thread_fanout.py:609-613` (the gate reads the agent messages among the last `_CONVERGENCE_WINDOW` messages); `:1846-1847` (an empty round stops the cascade) | agreement stops the chat whatever it rests on |
| Agreement among same-thread voices is not corroboration | #2076 comment `7841348940`: AD-583's score never counts a same-thread pair as independent (`social_verification.py:154-167`), so a score over the posts is 0 by construction; "candidates 2 and 4 combined" score independence over the evidence the replies rest on | the score must read evidence, not posts |
| The plan's three signals | the same comment: department; the anchors of each reply's episodes through the #2074 links; model family through `model_registry.model_family`, "which counts as no diversity while one model sits behind every tier" | S3's rule |
| What a chat reply carries | `context_manifest.py:1-24`, `:211-224`: each `direct_message` reply's stored metadata holds `context_manifest.recall.episodes`, the author's own recalled episode ids with their source tags; `thread_fanout.py:819-820` (the fan-out sends `direct_message`), `:1036-1043` (the manifest is stored on the reply), `cognitive_agent.py:4742-4744` (group chat turns take the `direct_message` path), `:12572` (`note_episodes`) | the evidence the reply was given is on the stored message; no reply cites a source by rule (section 17, A2) |
| #2072 slice 2 (PR #2193, merge `88e0deaa`) | `types.py` `normalize_episode_source`: a source that names nothing is `unknown`; `episodic.py` stores and reads it so (the merge's diff) | an episode with no source reads `unknown`, and AD-1427's rule (`retraction_rule.py:307-323`) reads `unknown` as `no_source_recorded`: never counted |
| No reply records the model that wrote it | section 17, A2 | the model signal cannot be attributed to a reply |
| #2207 (BF-1092) | what `compute_anchor_independence` returns for fewer than two episodes is #2207's subject (`prompts/bf-1092-no-evidence-is-not-independence.md`) | S3 must not read "no evidence" as independent; it does not call that function (section 3) |

## 3. Solution

### The rule (its one home: the module docstring, I-M1)

- **Window:** the agent messages the gate compared, as stored (author id and metadata).
- **A reply's evidence:** the episode ids of its context manifest. The evidence the reply was given, not proof it used it.
- **Counted episode:** one `EpisodicMemory.get_by_ids(ids, for_evidence=True)` call; an episode counts for its author when `retraction_rule.episode_citation` accepts it for the author's ids with `captain_counts=False` (AD-1427's rule without its Captain allowance: the author's own, no message anchor, a counted source label). So an `unknown` (no source, #2072), `secondhand`, unrecognised-label, message-anchored, Captain-labelled, another agent's or missing episode never counts, whatever `belief_revision.captain_counts_as_source` says (round 1 decisions, below).
- **Signals:** department (the ontology department of the author's agent type, as the facilitator reads it, `thread_fanout.py:291-296`); anchored voice (an author with a counted episode whose `source_origin_id`, AD-662, no earlier voice's counted episode shares; an episode counted for one author is not counted again); model family (the families of the crew text tiers' models, read once at boot; recorded, never counted, because no reply names its model).
- **Independent:** a `measured` reading whose anchored voices come from at least two departments. Everything else, an `unread` lookup included, is not independent.
- **No model reads a reply.** LLM independence as S4's contract cites it (`docs/research/crew-belief-consistency.md:433`, `docs/research/mass-self-supervision-absorption.md:37`): every input is a stored id, a stored label, a registry lookup or configuration.

### compute_anchor_independence and #2207: not called, so #2207 does not ride this batch

S3 does not call `compute_anchor_independence` (`social_verification.py:206-251`), for three reasons read in its code: what it returns for fewer than two episodes is #2207's subject, so S3 must not depend on it either way; it scores pairs of episodes, and `_pair_independent` (`:154-167`) counts two episodes without anchors more than 60 s apart as independent (`_time_separated`, `:149-151`), a second way "no evidence" reads independent; and it reads no source label, so an `unknown` episode counts. S3's unit is the reply's author, and "an unknown source never counts" is AD-1427's episode rule, reused through the public `episode_citation` (`retraction_rule.py:337-351`) with its Captain allowance off. #2207's repair stays its own BF on its own schedule: nothing in S3 depends on it, and S3's tests pin no line of `social_verification.py`. Its second path (the time rule) is reported in section 20.

### Where the decision is made, and what enforce changes

The gate runs inside `_fan_one_round` (`thread_fanout.py:600-621`); an empty speaking order there makes the round return no reply and the cascade stop (`:1846-1847`). S3 hooks there, after the facilitator and before AD-955's room signals (`:623-650`, which read `speaking_order`):

- the gate read converged and the assessor exists: the assessor reads the window; the reading is kept for the fan-out's record;
- in `enforce`, a reading that is not independent replaces the gate's order with the order the same facilitator gives a room that has not converged, `facilitator.facilitate(signals, [])`: with no recent message `is_converged` returns False (`chat_facilitator.py:345-347`), so the addressed members come first and the others follow under the per-turn cap (`:373-376`). That order is computed inside the existing facilitation `try` (`:600-621`), so a failure there takes the existing AD-914 fallback and no reading is made.

**Bounds: why no chat can run unbounded.** S3 changes only which members a round dispatches when the gate read converged; it adds no loop and changes no stop condition. Each pass of the cascade loop (`thread_fanout.py:1771-1853`) either stops or counts toward a cap: a discussion turn stops at `max_agent_rounds` (`:1818-1821`), plus at most `max_address_extensions` rounds for a real address (`:1735`, `:1819-1822`); a broadcast turn stops once every participant has spoken (`:1815-1817`), and a member who has spoken is out of the pool (`:1801-1802`, `:585`); a round with no reply stops it (`:1846-1847`); no cascade runs unless `agent_reactivity_enabled` (`:1728`). Round 0 is one round. The state that proves it: T21 runs the S1 cascade (two rounds of cap) in enforce with a dependent convergence and reads six replies, exactly one round more than off, and the loop stops at `max_agent_rounds`.

**What a crew member can see in enforce:** more turns. A round the gate would have silenced now runs, up to the caps above; on a thread whose last messages converged dependently, round 0 now lets non-addressed members answer the Captain; an independent prior convergence still gives no reply unless someone is addressed, as today (#2209, BF-1093; section 20, item 1). No message, notice, prompt text or room signal is added; the crew is not told why a chat ran on. With AD-958 armed, its credit at the end reads the longer chat's replies (S3 adds no credit call; the Captain's decision 1).

### The mode setting and where the rows go

- **Setting:** `group_chat.independent_convergence`, a `Literal["off", "shadow", "enforce"]`, as `belief_revision.retraction_rule` is (`config_models/knowledge.py:459-468`). A Literal is outside the AD-1185 boolean census (`scripts/check_config_profiles.py:148-166`; `retraction_rule` has no flag row, section 17, A4), so no profile row or census count changes. Read once at boot.
- **Rows: a third table in S1's `deliberation_shadow.db`**, with S3b's migration rule: additive, `CREATE TABLE IF NOT EXISTS`, a new file gets it in `start()`'s version-0 transaction, a version-1 file gets it from `_WRITE_PROBE` after the column check, schema version stays 1, so code without S3 ignores the table and the order of merging does not matter.

| Option | What it costs | Verdict |
|---|---|---|
| A. Its own store file | a declaration, an AD-1346 census row, two reset-list lines, a builder, a retention setting with its profile and facade bookkeeping: S3b counted 11 blocks for that (S3b section 3, option B) | rejected: about +60 lines and a second lifecycle for one row per converged reading |
| B. The event log | its retention is 7 days (S3b section 2) | rejected: no baseline |
| C. A third table in S1's store (chosen) | 8 blocks in S1's store; the store's eighth direct method (below the repository's trigger of 15, S3b section 3) | chosen |

- **S1's store is required for both modes.** `build_independent_convergence` builds nothing, with a WARNING, while S1's store is not running. So enforce runs only with a started store, and a fan-out with at least one converged reading attempts one recording batch after its rounds, dispatch and credit (a fan-out with no converged reading, the ordinary unconverged chat, makes no reading and no record: `thread_fanout.py:1903-1904` requires readings, so a missing row is normal, not a failed write); a write the store does not complete is lost and the chat is unaffected (the limit's one home: the module docstring, "Modes"). What the Captain gives up: enforce without the baseline's store; the plan requires the baseline before enforce anyway. No write is added before dispatch: it would put a database write on the reply path of every converged round.

### Credit census (S2), awaits, tasks, deadlines

- **No credit call.** The module and the edits call and name no `record_outcome`, `record_outcome_once` or `record_interaction`, so S2's census cases pass with the table unchanged (both in the focused run, section 9). T21 asserts no trust event in enforce with AD-958 off.
- **Off adds no await:** the runtime attribute is None, the fan-out passes None to both rounds (T23) and the end hook is skipped.
- **Tasks:** S3 starts no task: `assess` and `record` are awaited in the fan-out, and `asyncio.wait_for` bounds the lookup (T27). The evidence read's AD-607 reports are the memory layer's events (module docstring, "The evidence read"); the runtime publishes them in tasks it keeps (`runtime.py:2012-2014`), as for every event. **Who receives them (section 17, A8), three kinds:** (1) *a live stream consumer*: the HXI event hub registers one live listener with no event-type filter (`api.py:182-184`; the runtime hands it every event, `runtime.py:2041-2052`), accepts each event (`ws_event_stream.py:464-542`), the crew-session projector returns `publish` for any type it does not own (`crew_session_live.py:347`), and the hub finalizes one frame per event for every connected client (`ws_event_stream.py:568-591`, `:605-638`); the HXI receives it (`ui/src/hooks/useWebSocket.ts:38-43`) and its store only advances the stream sequence for these types (`ui/src/store/useStore.ts:3317-3379`; no `ui/src` line names them); (2) *a grandfathered list entry*: `event_persistence.py:299-303` lists them in `GRANDFATHERED` (no declared class: `persistence_of` is None and `is_routed` False, `:472-479`), so `events.db` writes no row for them; (3) *an unwired status table*: `/security memory` reads `runtime.memory_security_registry` (`commands_status.py:240-263`), which no production code constructs, so it prints "not available". JetStream's `SYSTEM_EVENTS` stream (`startup/nats.py:58-63`, one hour, 50,000 messages) carries them as it carries every event: a transport, not a reader. No reply, speaker, turn, ending, trust value or credit reads them. **The telemetry allowance, re-derived:** a Captain or a dashboard sees more frames of existing types in the live stream, none rendered; the same reports the ordinary recall reads (`episodic.py:1633-1642`) and the four other evidence reads (A9) already make for the same episodes. Per converged reading at most `MAX_EPISODES_READ` ids, at most three reports each (`episodic.py:1595`, `:1606`, `:1614`); a burst past the hub's bounds (256 ingress items, 32 frames or 2 MiB per client, `ws_event_stream.py:27-30`) takes the hub's existing repair: one resync marker for a client, or a disconnect with code 1013 when a resync is already pending, after which the client reconnects (`:450-456`, `:671-690`). That is more than round 1 stated (it named no live consumer); it is bounded and repaired by the hub, and the round 2 decision below keeps it.
- **Store rules:** `record_independence` holds S1's writer lock from its connection to its release, writes in one transaction with its prune, inside `RECORD_TIMEOUT_SECONDS`, and raises no `Exception` (S1's module docstring rules; T18, T19).
- **The lookup** is one `get_by_ids` call of at most `MAX_EPISODES_READ` ids per converged reading. Its body is one synchronous ChromaDB call (`episodic.py:2463-2472`), so the deadline bounds only an implementation that awaits; a ChromaDB failure there returns no episode (`:2470-2472`), which reads as not found (the docstring says so).

### Size, and no split

About 490 production lines. The enforce part is the two lines that replace the order and the `continues_chat` property; everything else (the reading, the store, the hook, the setting) is what shadow needs. A shadow-first split (S3c shadow, S3d enforce) was weighed and rejected: it would land the same setting twice (the Literal would gain `enforce` later, with a second facade and regeneration round), duplicate the fan-out test harness, and lose the property that shadow runs exactly the enforce path minus the order change, which is what makes the shadow data predict enforce. Enforce stays dormant until the Captain sets it.

Heavier designs rejected (one line each):
- **A model reading of stance or support in replies:** the LLM-independence principle.
- **Reading explicit `episode:<id>` citations in reply text:** they are shown only while `citations_shown` holds (`retraction_rule.py:75-85`) and the legend asks for them when settling a conflict, so a chat reply almost never has one. Considered, not in S3.
- **A per-reply model id** (to make the model signal count): a change to the agent's result metadata and the manifest. Considered, not in S3.
- **Telling the crew why a chat ran on:** prompt text, which the LLM-independence rule rules out as a control. Not in S3.

**Edge cases, each with a test:** manifest shapes (T1); model states (T2); the counting rule (T3 to T6); the truth table (T7); the cap and the lookup arguments (T8); a lookup not wired, raising or stalled (T9); an assessment that raises (T10); a cancellation (T11); the real #2072 readback (T12); the builder and the boot (T13 to T15); the store (T16 to T19); the real fan-out in shadow, enforce dependent, enforce independent, off, a task room and round 0 (T20 to T25); the Captain allowance on (T26); the evidence read through the real memory security filter (T27).

### Round 1 decisions (2026-12-20)

**Captain-labelled episodes (review finding 1).** `_episode_reason` returns counted for a Captain-labelled episode (trigger agent `captain` on `dm` or `feedback`) under the allowance before it reads the message channels or the label (`retraction_rule.py:314-315`, then `:316-323`). The allowance defaults to False (`config_models/knowledge.py:469-477`).

| Option | Correct | Cost | Rank |
|---|---|---|---|
| A. S3 calls `episode_citation(..., captain_counts=False)` and reads no allowance | the Captain's words heard by two agents are one source, not two agents' own evidence; the figure means what the docstring says | one argument; the constructor and `score_window` lose a parameter; T26 | **1 (chosen)** |
| B. S3 repeats AD-1427's channel and label checks before the citation | same outcome | duplicates `_CAPTAIN_CHANNELS`, `_MESSAGE_CHANNELS` and the label set; drifts when AD-1427 changes | 2 |
| C. Keep AD-1427's allowance and amend the claims | no: arming the allowance for settlements would make a Captain DM episode with no source anchor a voice, and an empty origin anchors (`_origin`) | text only, but the figure stops measuring independent evidence | 3 |

`retraction_rule.py` is unchanged; AD-1427's policy stands for settlements.

**The evidence read's events (review finding 2).** `get_by_ids(..., for_evidence=True)` applies AD-607's verdict, which emits an event per anomaly (`episodic.py:1595`, `:1606`, `:1614`) through the emitter the runtime wires (`startup/cognitive_services.py:93`).

| Option | Correct | Cost | Rank |
|---|---|---|---|
| A. Amend the claims: S3 starts no task; the read reports what one evidence read reports | yes: it is AD-1427's read (`retraction_rule.py:402`); the reports are not deduplicated, so an episode another read reported can be reported again; they reach the live event stream as frames, and the grandfathered list and the unwired status table name them (A8; round 2 decision below) | text in the docstring, section 3, trackers and PR; T27 | **1 (chosen)** |
| B. A side-effect-free evidence read on `EpisodicMemory` | yes for S3 | edits `episodic.py` (section 5, may not), adds a public read BF-984's coverage test must list, and lets a reader apply AD-607's verdict without reporting what it found: a weaker audit channel, which is the Captain's call | 2 |
| C. Read ownership, anchors and source from the stored manifest | no: the manifest holds each episode's id and source tag only (`context_manifest.py:211-224`), so ownership, channel, trigger and origin cannot be read, and AD-607's drops would count | the rule and the anchor signal | 3 |
| D. `for_evidence=False` | no: AD-1293's and AD-607's drops would count | the reviewer's own exclusion | 4 |

### Round 2 decisions (2026-12-20)

**The live stream (review finding 1).** The round 1 ranking rested on a census with no live consumer; the corrected census (section 3, "Tasks"; A8) adds the HXI live stream, so the ranking is taken again on that evidence.

| Option | Correct | Cost | Rank |
|---|---|---|---|
| A. Accept and state: S3's read reports what one evidence read reports, and those reports reach the live stream | yes: the frames are AD-607's audit channel doing what it does for every recall read and the four other evidence reads (A9); the hub's bounds and resync are its designed overload path; no control is weakened | text only (section 3, A8, sections 11 to 13, I-K1, PR); more live frames, and in a burst a resync or a reconnect the hub already handles | **1 (chosen)** |
| B. A side-effect-free evidence read on `EpisodicMemory` | yes for S3 | edits `episodic.py` (section 5, may not); a read that applies AD-607's verdict without reporting it weakens an audit channel, which is the Captain's call; BF-984's coverage test must list it | 2 |
| C. Read ownership, anchors and source from the stored manifest | no (round 1, option C) | the rule and the anchor signal | 3 |

Considered, not in S3: reading each id once per fan-out (the windows of successive converged readings overlap, so an id can be read once per reading): an S3 code change at the last round that no claim requires; the shadow data show whether bursts happen before enforce is armed.

## 4. Operation order and commits

Stage explicit paths only. Before each commit run `git diff --cached --stat` and stop on any unexpected file or any file with more than 200 deletions. Every commit body ends with `Refs #2076.`; subjects carry no `AD-` or `BF-` token. Tracker and commit text hold none of the status words `scripts/gen_ad_ledger.py:126-132` matches.

1. **Contract.** Subject: `Build prompt for independent convergence (#2076)`. Path: `prompts/ad-1428-s3-independent-convergence.md`.
2. **Apply** sections 6 and 7 (two milestones, section 9), regenerate the two documents, then run section 8.
3. **One Diff Reviewer round** (section 11). This slice changes crew-visible behaviour in enforce, so the Copilot GPT Diff Reviewer reviews it (CLAUDE.md, reviewer model independence).
4. **Commits.**
   - **Code.** Subject: `Group chats assess whether a convergence rests on independent evidence, off by default`. Paths:
     - `src/probos/cognitive/independent_convergence.py` (new)
     - `src/probos/cognitive/deliberation_shadow_store.py`
     - `src/probos/routers/thread_fanout.py`
     - `src/probos/runtime.py`
     - `src/probos/config_models/experience.py`
     - `src/probos/cognitive/storage_declarations.py`
     - `tests/test_ad1428_s3_independent_convergence.py` (new)
     - `tests/test_ad1152_agentic_correlation.py`
     - `tests/test_ad1270e2c_experience_models.py`
     - `tests/test_ad1270e1_config_facade.py`
     - `docs/development/config-reference.md` (regenerated: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/gen_config_reference.py`)
     - `docs/development/config-facade-baseline.yaml` (regenerated: `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py --update-baseline`)
   - **Trackers.** Subject: `Trackers: independent convergence (#2076)`. Paths: `PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md` (the last two regenerated by `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, then `--check`).
5. **Gate** (section 10), then the PR (section 12).

## 5. Application: may and may not

- **May:** apply the blocks of sections 6 and 7; run the focused commands, checks and regenerations of section 8, the mutation campaign, `gen_ad_ledger.py`, `git diff --check`.
- **May not:** edit `config/system.yaml` (arming is the Captain's: decision 2 for S1's store, decision 3 for enforce); edit `cognitive/chat_facilitator.py`, `cognitive/retraction_rule.py`, `cognitive/social_verification.py`, `cognitive/episodic.py` or `cognitive/context_manifest.py`; change S1's `append`, `record`, `start` or `read`, or S3b's `record_retractions`; read or write `%LOCALAPPDATA%\ProbOS\data`; run the broad gate except as section 10 says.
- **Hard stops (to the Architect):**
  - a SEARCH that does not match exactly once after normalising line endings. I-X3, I-K1 and I-K2 are expected to need re-anchoring after S4 and #1929 (section 13): apply their rule, do not guess another;
  - a focused test red outside the new file;
  - T25's or T20's premise line red (the gate's behaviour differs from the reading in section 3), or T26's or T27's premise red (AD-1427's allowance or AD-607's provenance rule reads differently);
  - `DeliberationShadowStore` with more than 8 direct methods (the property counts);
  - a mutant marked killed below that survives.

## 6. Implementation

### I-M1: the module (new file, full text), `src/probos/cognitive/independent_convergence.py`

```python
"""AD-1428 S3 (#2076): whether a converged group chat rests on independent evidence, read by rule.

The AD-915 gate (``ChatFacilitator.is_converged``) reads word overlap: when the recent agent messages of a room
overlap enough, only addressed members speak, and a round with no reply stops the chat. Agreement is not
corroboration: voices that agree because they read one another, or that rest on no evidence of their own, converge
as readily as voices that each observed the matter. At each converged reading of the gate in a group chat fan-out,
this module reads the evidence behind the messages the gate compared and says whether the convergence is
independent. No model reads a reply.

The conditions, stated here once:

- **Modes** (``group_chat.independent_convergence``). ``off`` (the default): nothing is built and the fan-out runs as
  before. ``shadow``: each converged reading is assessed and stored at the end of the fan-out; the gate's decision
  stands, so no reply, speaker, turn, ending, trust value or credit changes. ``enforce``: as shadow, and a reading
  that is not independent replaces the gate's order with the order the facilitator gives a room that has not
  converged (the addressed members first, then the others under the per-turn cap), so the chat ends by its other
  stops. Both modes need the deliberation shadow store (``group_chat.deliberation_metrics_enabled``): without it
  nothing is built and a WARNING says so at boot. With it, a fan-out with at least one converged reading attempts
  one recording batch after its rounds, its dispatch and its credit (a fan-out with none records nothing); a write the store does not complete (it raised, or a lock outlasted the deadline) returns
  False with a WARNING, the fan-out goes on, and that fan-out's readings are lost while the order enforce chose
  stands. A task room is never assessed, as AD-958 and the deliberation shadow skip it.
- **The window.** The agent messages among the last ``_CONVERGENCE_WINDOW`` messages the gate read, as stored, each
  with its author id and its metadata. ``round0`` is True for the first round of a fan-out, whose window ends before
  the message that opened it.
- **A reply's evidence.** The episode ids of the reply's context manifest (AD-1357, ``metadata["context_manifest"]
  ["recall"]["episodes"]``): the author's own episodes that recall put in the reply's memory section. It is the
  evidence the reply was given, not proof that it used it; a chat reply cites no source by rule. A reply without a
  manifest, whose recall ``ran`` is not True, or whose manifest was stored as a stub (it names ``unrecorded``), has
  no evidence, whatever episode entries it also holds. At most
  ``MAX_EPISODES_READ`` distinct ids of a window are looked up, in window order; ``episodes_capped`` says whether
  more were named.
- **A counted episode.** One ``EpisodicMemory.get_by_ids(..., for_evidence=True)`` call fetches the ids. An episode
  counts for its author when ``retraction_rule.episode_citation`` accepts it for the author's ids (the author id and
  the sovereign id the identity registry maps it to) with AD-1427's Captain allowance off: it is the author's,
  carries no message anchor, and its source label is one AD-1427 counts (``direct``, ``ship_records``,
  ``briefing``, ``reflection``). The allowance stays off whatever ``belief_revision.captain_counts_as_source`` says:
  an episode the runtime labelled as the Captain's words (trigger agent ``captain`` on the ``dm`` or ``feedback``
  channel) records what one person said, however many agents heard it, so it is no agent's own evidence. An episode
  with no source reads ``unknown`` (BF-1043, #2072) and never counts; nor does a secondhand one, one with another
  label, a Captain-labelled one, another agent's, one not found, or one the call did not return. An episode counted
  for one author is not counted again for a later one.
- **The evidence read.** The call is an evidence read, as AD-1427's is: AD-607's recall verdict applies, so an
  episode an ``enforce_*`` memory security setting drops reads as not found, and the memory layer reports each
  anomaly it finds as an event, as it does for every evidence read. The reports are not deduplicated, so an episode
  that another read reported can be reported again. The runtime publishes those events in its own tasks; this module
  starts none.
- **The three signals.** *Department*: the ontology department of the author's agent type, read as the facilitator
  reads it; an author whose department cannot be read has none. *Anchors*: an author is an anchored voice when at
  least one of its counted episodes has no ``source_origin_id`` (AD-662) or one that no counted episode of an
  earlier author in window order has. *Model family*: the families (``model_registry.model_family``) of the models
  behind the crew text tiers, read once at boot: ``single_family``, ``several_families``, or ``unknown`` (a tier
  with no model, a family not known, or no tier). No reply records the model that wrote it, so no reply can be given
  a family: this signal is recorded and never counts toward independence. While one family sits behind every tier
  there is no model diversity, and with several there is none a reply can be shown to have.
- **Independent** when the reading is ``measured`` and the anchored voices come from at least
  ``MIN_ANCHORED_DEPARTMENTS`` departments. Anything else is not independent: an ``unread`` reading, no counted
  episode, anchored voices in one department, departments not read.
- **States.** ``measured``: the lookup ran, or there was no id to look up. ``unread``: the episodic memory is not
  wired, the call raised or outlasted ``ASSESS_TIMEOUT_SECONDS``, or the assessment itself raised; each is logged as
  a WARNING. An unread reading still counts what it could read without the lookup.
- **The row** (``independence_shadow_event`` in ``deliberation_shadow.db``): ``IndependenceReading.params()`` after
  the wall time and the thread id; ``independent`` and ``continued`` (``continues_chat``) are stored as 0 or 1.

What the figures do not claim: that a reply used its evidence, or that the evidence supports what the replies agree
on (AD-1427's support reader is that reading); that the voices did not read one another (every message of a chat
shares its thread); that two departments make two independent minds; that a ChromaDB failure inside
``get_by_ids``, which returns no episode, differs from an episode not found. The lookup's body is one synchronous
ChromaDB call of at most ``MAX_EPISODES_READ`` ids on the event loop; the deadline bounds only an implementation
that awaits.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from probos.cognitive.context_manifest import CONTEXT_MANIFEST_METADATA_KEY
from probos.cognitive.model_registry import model_family
from probos.cognitive.retraction_rule import episode_citation
from probos.cognitive.verifier_independence import VerifierJudgePolicy

if TYPE_CHECKING:
    from probos.cognitive.deliberation_shadow_store import DeliberationShadowStore

logger = logging.getLogger(__name__)

MODES: Final = ("off", "shadow", "enforce")
ASSESSING_MODES: Final = ("shadow", "enforce")
STATES: Final = ("measured", "unread")
MODEL_STATES: Final = ("single_family", "several_families", "unknown")
MIN_ANCHORED_DEPARTMENTS: Final = 2
MAX_EPISODES_READ: Final = 128
ASSESS_TIMEOUT_SECONDS: Final = 2.0


@dataclass(frozen=True)
class IndependenceReading:
    """One converged reading of the gate; the module docstring states what each figure means."""

    mode: str
    state: str
    round0: bool
    window_replies: int
    voices: int
    departments: int
    episodes_asked: int
    episodes_capped: bool
    episodes_counted: int
    anchored_voices: int
    anchored_departments: int
    model_state: str
    model_families: int

    @property
    def independent(self) -> bool:
        """``measured``, with anchored voices from at least ``MIN_ANCHORED_DEPARTMENTS`` departments."""
        return self.state == "measured" and self.anchored_departments >= MIN_ANCHORED_DEPARTMENTS

    @property
    def continues_chat(self) -> bool:
        """In enforce, a reading that is not independent: the round dispatches as for a room that has not converged."""
        return self.mode == "enforce" and not self.independent

    def params(self) -> tuple[Any, ...]:
        """The reading as the store's insert takes it after the wall time and the thread id (booleans as 0 or 1)."""
        return (
            self.mode, self.state, int(self.round0), self.window_replies, self.voices, self.departments,
            self.episodes_asked, int(self.episodes_capped), self.episodes_counted, self.anchored_voices,
            self.anchored_departments, self.model_state, self.model_families, int(self.independent),
            int(self.continues_chat),
        )


@dataclass(frozen=True)
class WindowCounts:
    """What ``score_window`` counts over one window."""

    voices: int
    departments: int
    episodes_counted: int
    anchored_voices: int
    anchored_departments: int


def manifest_episode_ids(metadata: object) -> tuple[str, ...]:
    """The distinct non-empty ``str`` episode ids of a stored reply's context manifest, in order; () for any other
    shape: no manifest, a stub (``context_manifest.storable`` names ``unrecorded``), or recall whose ``ran`` is not
    True, whatever entries it also holds."""
    manifest = metadata.get(CONTEXT_MANIFEST_METADATA_KEY) if isinstance(metadata, dict) else None
    if not isinstance(manifest, dict) or "unrecorded" in manifest:
        return ()
    recall = manifest.get("recall")
    if not isinstance(recall, dict) or recall.get("ran") is not True:
        return ()
    episodes = recall.get("episodes")
    if not isinstance(episodes, list):
        return ()
    ids = (entry.get("id") for entry in episodes if isinstance(entry, dict))
    return tuple(dict.fromkeys(episode_id for episode_id in ids if type(episode_id) is str and episode_id))


def model_diversity(models: Iterable[object]) -> tuple[str, int]:
    """The model signal (module docstring): its state and the number of distinct known families."""
    listed = list(models)
    families = [model_family(model) if isinstance(model, str) else None for model in listed]
    known = {family for family in families if family is not None}
    if not listed or None in families:
        return "unknown", len(known)
    return ("single_family" if len(known) == 1 else "several_families"), len(known)


def _origin(episode: Any) -> str:
    origin = getattr(getattr(episode, "anchors", None), "source_origin_id", "")
    return origin if type(origin) is str else ""


def score_window(
    window: Sequence[tuple[str, tuple[str, ...]]],
    found: Mapping[str, Any] | None,
    *,
    department_of: Callable[[str], str],
    owner_ids: Callable[[str], frozenset[str]],
) -> WindowCounts:
    """The signals of the module docstring over ``window`` (author id and evidence ids per message, in window order)
    and ``found`` (episode id to episode; None when the lookup was not made)."""
    evidence: dict[str, list[str]] = {}
    for author, ids in window:
        evidence.setdefault(author, []).extend(ids)
    departments = {author: department_of(author) for author in evidence}
    seen_episodes: set[str] = set()
    seen_origins: set[str] = set()
    anchored: list[str] = []
    for author, ids in evidence.items():
        own = owner_ids(author)
        counted: list[Any] = []
        for episode_id in dict.fromkeys(ids):
            episode = found.get(episode_id) if found is not None else None
            if episode is None or episode_id in seen_episodes:
                continue
            # The Captain allowance stays off (module docstring, "A counted episode").
            if episode_citation(episode, own, captain_counts=False):
                counted.append(episode)
                seen_episodes.add(episode_id)
        origins = [_origin(episode) for episode in counted]
        if any(not origin or origin not in seen_origins for origin in origins):
            anchored.append(author)
        seen_origins.update(origin for origin in origins if origin)
    return WindowCounts(
        voices=len(evidence),
        departments=len({department for department in departments.values() if department}),
        episodes_counted=len(seen_episodes),
        anchored_voices=len(anchored),
        anchored_departments=len({departments[author] for author in anchored if departments[author]}),
    )


class IndependentConvergence:
    """Assesses each converged reading of a group chat fan-out and stores a fan-out's readings (module docstring)."""

    def __init__(
        self,
        *,
        mode: str,
        store: DeliberationShadowStore,
        episodic_memory: Any,
        department_of: Callable[[str], str],
        owner_ids: Callable[[str], frozenset[str]],
        model_state: str,
        model_families: int,
        timeout_seconds: float = ASSESS_TIMEOUT_SECONDS,
    ) -> None:
        if mode not in ASSESSING_MODES:
            raise ValueError(f"mode must be one of {', '.join(ASSESSING_MODES)}")
        self._mode = mode
        self._store = store
        self._memory = episodic_memory
        self._department_of = department_of
        self._owner_ids = owner_ids
        self._model_state = model_state
        self._model_families = model_families
        self._timeout = timeout_seconds

    @property
    def mode(self) -> str:
        return self._mode

    async def assess(self, window: Sequence[Any], *, round0: bool) -> IndependenceReading:
        """The reading of one converged gate over ``window`` (stored messages). Raises no ``Exception``; a
        cancellation propagates."""
        voices: list[tuple[str, tuple[str, ...]]] = []
        try:
            voices = [
                (str(getattr(message, "author_id", "")), manifest_episode_ids(getattr(message, "metadata", None)))
                for message in window
            ]
            ids = list(dict.fromkeys(episode_id for _, evidence in voices for episode_id in evidence))
            asked = ids[:MAX_EPISODES_READ]
            found, state = await self._lookup(asked)
            counts = score_window(voices, found, department_of=self._department_of, owner_ids=self._owner_ids)
            return self._reading(state, round0, len(voices), len(asked), len(ids) > MAX_EPISODES_READ, counts)
        except Exception:
            logger.warning(
                "AD-1428: a converged group chat reading could not be assessed; it reads unread and not independent",
                exc_info=True,
            )
            authors = len({author for author, _ in voices})
            return self._reading("unread", round0, len(voices), 0, False, WindowCounts(authors, 0, 0, 0, 0))

    async def _lookup(self, ids: list[str]) -> tuple[Mapping[str, Any] | None, str]:
        """The episodes by id and the state (module docstring, "States"). A cancellation propagates."""
        if not ids:
            return {}, "measured"
        if self._memory is None:
            logger.warning("AD-1428: no episodic memory is wired; a converged group chat reading is unread")
            return None, "unread"
        try:
            episodes = await asyncio.wait_for(self._memory.get_by_ids(ids, for_evidence=True), self._timeout)
        except Exception:
            logger.warning("AD-1428: the episode lookup for a converged group chat failed; it reads unread", exc_info=True)
            return None, "unread"
        return {getattr(episode, "id", None): episode for episode in episodes}, "measured"

    def _reading(
        self, state: str, round0: bool, replies: int, asked: int, capped: bool, counts: WindowCounts,
    ) -> IndependenceReading:
        return IndependenceReading(
            mode=self._mode, state=state, round0=round0, window_replies=replies, voices=counts.voices,
            departments=counts.departments, episodes_asked=asked, episodes_capped=capped,
            episodes_counted=counts.episodes_counted, anchored_voices=counts.anchored_voices,
            anchored_departments=counts.anchored_departments, model_state=self._model_state,
            model_families=self._model_families,
        )

    async def record(self, *, thread_id: str, readings: Sequence[IndependenceReading]) -> bool:
        """Store a fan-out's readings through the deliberation shadow store; raises no ``Exception``."""
        return await self._store.record_independence(thread_id=thread_id, readings=readings)


def build_independent_convergence(
    config: Any,
    *,
    store: DeliberationShadowStore | None,
    episodic_memory: Any,
    registry: Any,
    ontology: Any,
    identity_registry: Any,
) -> IndependentConvergence | None:
    """The runtime's assessor, or None: None while ``config.group_chat.independent_convergence`` is ``off``, and None
    with a WARNING while the deliberation shadow store is not running (module docstring, "Modes")."""
    mode = config.group_chat.independent_convergence
    if mode not in ASSESSING_MODES:
        return None
    if store is None:
        logger.warning(
            "AD-1428: group_chat.independent_convergence is %s but the deliberation shadow store is not running "
            "(group_chat.deliberation_metrics_enabled is off, or the store refused to start); nothing is assessed "
            "and no chat changes",
            mode,
        )
        return None

    def department_of(agent_id: str) -> str:
        try:
            agent = registry.get(agent_id) if registry is not None else None
            agent_type = getattr(agent, "agent_type", "") or ""
            department = ontology.get_agent_department(agent_type) if ontology is not None and agent_type else ""
        except Exception:
            logger.debug("AD-1428: the department of %s could not be read", agent_id, exc_info=True)
            return ""
        return department if type(department) is str else ""

    def owner_ids(agent_id: str) -> frozenset[str]:
        # BF-963's rule (social_verification._owner_keys): an episode of an agent is stored under its slot id or the
        # sovereign id the identity registry maps it to.
        if not agent_id:
            return frozenset()
        try:
            from probos.cognitive.episodic import resolve_sovereign_id_from_slot

            return frozenset({agent_id, resolve_sovereign_id_from_slot(agent_id, identity_registry)})
        except Exception:
            logger.debug("AD-1428: the sovereign id of %s could not be read", agent_id, exc_info=True)
            return frozenset({agent_id})

    model_state, families = model_diversity(VerifierJudgePolicy.from_cognitive(config.cognitive).crew_models)
    logger.info(
        "AD-1428: independent convergence runs in %s mode (model signal %s); enforce changes when a chat ends",
        mode, model_state,
    )
    return IndependentConvergence(
        mode=mode, store=store, episodic_memory=episodic_memory, department_of=department_of, owner_ids=owner_ids,
        model_state=model_state, model_families=families,
    )
```

### I-S1 to I-S8: the store, `src/probos/cognitive/deliberation_shadow_store.py` (S1 and S3b's candidate text)

**I-S1** (candidate `:1-2`).

SEARCH:
```python
"""AD-1428 S1 (#2076): the deliberation shadow store: per measured group chat fan-out, one deliberation row and (S3b)
one retraction reading.
```
REPLACE:
```python
"""AD-1428 S1 (#2076): the deliberation shadow store: per measured group chat fan-out, one deliberation row, (S3b)
one retraction reading and (S3) one independence row per converged reading of the gate.
```

**I-S2** (candidate `:20-33`).

SEARCH:
```python
while it runs, so the rows of a finished read are not kept. No column holds a claim, a source, a conflict id or an
agent id, and the event log is only read.

The store holds no connection between calls: ``start()``, ``append()``, ``record_retractions()`` and ``read()`` each
open one through the ``ConnectionFactory`` with ``PRAGMA busy_timeout`` set to ``BUSY_TIMEOUT_MS`` (``_open``) and
release it before returning, through ``_release``. ``start()`` reads ``PRAGMA user_version`` before it writes and
refuses (False, logged) a file of another version, a version-0 file that already holds a schema object, or a
version-1 file it cannot write or whose deliberation table lacks a column the store's statements name
(``_WRITE_PROBE``, which also adds the retraction table to a version-1 file written before S3b). ``append()`` and ``record_retractions()`` hold the store's writer lock from their connection to its
release, so the writes of one store run one after another; each inserts its row and deletes its table's rows older
than the retention in one transaction; nothing updates a row. ``record()`` measures on a worker thread and appends,
the wait for the lock included, inside one ``RECORD_TIMEOUT_SECONDS`` deadline; ``record_retractions()`` reads and
writes inside its own such deadline. Neither raises an ``Exception``, so the fan-out that awaits them behaves as
before whatever the store does.
```
REPLACE:
```python
while it runs, so the rows of a finished read are not kept. No column holds a claim, a source, a conflict id or an
agent id, and the event log is only read.

AD-1428 S3: at the end of a fan-out, ``record_independence()`` writes its ``independence_shadow_event`` rows, one per
converged reading of the AD-915 gate that ``independent_convergence`` assessed (its module docstring is the one home
of what the columns mean and what they do not), in one transaction. It writes none when its write fails, and none
when its deadline passes first unless its commit was already running. No column holds reply text, an episode id, a
callsign or an agent id.

The store holds no connection between calls: ``start()``, ``append()``, ``record_retractions()``,
``record_independence()`` and ``read()`` each open one through the ``ConnectionFactory`` with ``PRAGMA busy_timeout``
set to ``BUSY_TIMEOUT_MS`` (``_open``) and release it before returning, through ``_release``. ``start()`` reads
``PRAGMA user_version`` before it writes and refuses (False, logged) a file of another version, a version-0 file that
already holds a schema object, or a version-1 file it cannot write or whose deliberation table lacks a column the
store's statements name (``_WRITE_PROBE``, which also adds the retraction and independence tables to a version-1 file
written before S3b or S3). ``append()``, ``record_retractions()`` and ``record_independence()`` hold the store's writer
lock from their connection to its release, so the writes of one store run one after another; each inserts its rows
and deletes its table's rows older than the retention in one transaction; nothing updates a row. ``record()``
measures on a worker thread and appends, the wait for the lock included, inside one ``RECORD_TIMEOUT_SECONDS``
deadline; ``record_retractions()`` reads and writes, and ``record_independence()`` writes, inside its own such
deadline. None raises an ``Exception``, so the fan-out that awaits them behaves as before whatever the store does.
```

**I-S3** (candidate `:70-72`).

SEARCH:
```python
RECORD_TIMEOUT_SECONDS = 2.0
"""The deadline of ``record()``'s measure and write and of ``record_retractions()``'s read and write; past it, each
logs and returns False (limits: module docstring)."""
```
REPLACE:
```python
RECORD_TIMEOUT_SECONDS = 2.0
"""The deadline of ``record()``'s measure and write, of ``record_retractions()``'s read and write and of
``record_independence()``'s write; past it, each logs and returns False (limits: module docstring)."""
```

**I-S4** (candidate `:58-60`).

SEARCH:
```python
if TYPE_CHECKING:
    from probos.config_models.experience import GroupChatConfig
    from probos.protocols import ConnectionFactory, DatabaseConnection
```
REPLACE:
```python
if TYPE_CHECKING:
    from probos.cognitive.independent_convergence import IndependenceReading
    from probos.config_models.experience import GroupChatConfig
    from probos.protocols import ConnectionFactory, DatabaseConnection
```

**I-S5** (candidate `:119-123`).

SEARCH:
```python
CREATE INDEX IF NOT EXISTS retraction_shadow_event_wall ON retraction_shadow_event (recorded_wall);
"""
_SCHEMA += _RETRACTION_SCHEMA

_INSERT = (
```
REPLACE:
```python
CREATE INDEX IF NOT EXISTS retraction_shadow_event_wall ON retraction_shadow_event (recorded_wall);
"""
_SCHEMA += _RETRACTION_SCHEMA
# AD-1428 S3 (#2076): the independence table (independent_convergence's module docstring). A new file gets it with the
# rest of the schema; a version-1 file written before it existed gets it from _WRITE_PROBE.
_INDEPENDENCE_SCHEMA = """
CREATE TABLE IF NOT EXISTS independence_shadow_event (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_wall REAL NOT NULL,
    thread_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    state TEXT NOT NULL,
    round0 INTEGER NOT NULL,
    window_replies INTEGER NOT NULL,
    voices INTEGER NOT NULL,
    departments INTEGER NOT NULL,
    episodes_asked INTEGER NOT NULL,
    episodes_capped INTEGER NOT NULL,
    episodes_counted INTEGER NOT NULL,
    anchored_voices INTEGER NOT NULL,
    anchored_departments INTEGER NOT NULL,
    model_state TEXT NOT NULL,
    model_families INTEGER NOT NULL,
    independent INTEGER NOT NULL,
    continued INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS independence_shadow_event_wall ON independence_shadow_event (recorded_wall);
"""
_SCHEMA += _INDEPENDENCE_SCHEMA

_INSERT = (
```

**I-S6** (candidate `:134-135`).

SEARCH:
```python
_RETRACTION_PRUNE = "DELETE FROM retraction_shadow_event WHERE recorded_wall < ?"
_SELECT = (
```
REPLACE:
```python
_RETRACTION_PRUNE = "DELETE FROM retraction_shadow_event WHERE recorded_wall < ?"
_INDEPENDENCE_INSERT = (
    "INSERT INTO independence_shadow_event (recorded_wall, thread_id, mode, state, round0, window_replies, voices, "
    "departments, episodes_asked, episodes_capped, episodes_counted, anchored_voices, anchored_departments, "
    "model_state, model_families, independent, continued) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_INDEPENDENCE_PRUNE = "DELETE FROM independence_shadow_event WHERE recorded_wall < ?"
_SELECT = (
```

**I-S7** (candidate `:140-148`).

SEARCH:
```python
_WRITE_PROBE = (
    f"BEGIN IMMEDIATE;\nDELETE FROM deliberation_shadow_event WHERE 0;\n{_SELECT} LIMIT 0;\n"
    f"{_RETRACTION_SCHEMA}COMMIT;\n"
)
"""Proves a version-1 file can be written and that its deliberation table has every column ``_SELECT`` names (the
columns ``_INSERT`` names, and ``seq``): a write transaction that deletes no row, then a read of no row, which raises
on a missing column before anything is created; the release after a raise discards the open transaction. Then, in a
file that holds the retraction table it changes nothing, and in one written before that table existed it creates it
(AD-1428 S3b)."""
```
REPLACE:
```python
_WRITE_PROBE = (
    f"BEGIN IMMEDIATE;\nDELETE FROM deliberation_shadow_event WHERE 0;\n{_SELECT} LIMIT 0;\n"
    f"{_RETRACTION_SCHEMA}{_INDEPENDENCE_SCHEMA}COMMIT;\n"
)
"""Proves a version-1 file can be written and that its deliberation table has every column ``_SELECT`` names (the
columns ``_INSERT`` names, and ``seq``): a write transaction that deletes no row, then a read of no row, which raises
on a missing column before anything is created; the release after a raise discards the open transaction. Then, in a
file that holds the retraction and independence tables it changes nothing, and in one written before either existed
it creates what is missing (AD-1428 S3b, S3)."""
```

**I-S8** (candidate `:425-432`).

SEARCH:
```python
            logger.warning(
                "AD-1428: the retraction reading at thread %s was not recorded; the chat is unaffected", thread_id,
                exc_info=True,
            )
            return False

    async def read(self) -> list[DeliberationShadowRow]:
```
REPLACE:
```python
            logger.warning(
                "AD-1428: the retraction reading at thread %s was not recorded; the chat is unaffected", thread_id,
                exc_info=True,
            )
            return False

    async def record_independence(self, *, thread_id: str, readings: Sequence[IndependenceReading]) -> bool:
        """AD-1428 S3 (#2076): append one ``independence_shadow_event`` row per reading and delete that table's rows
        older than the retention, in one transaction under the writer lock, inside one ``RECORD_TIMEOUT_SECONDS``
        deadline (its limits: module docstring). True when written. False with no reading or before a ``start()``
        that returned True; False, logged as a warning, when the write raises or the deadline passes. Raises no
        ``Exception``; a cancellation propagates."""
        if not self._ready or not readings:
            return False

        async def _append() -> bool:
            async with self._write_lock:
                db = await _open(self._factory, self._db_path)
                try:
                    now = self._wall_fn()
                    await db.executemany(
                        _INDEPENDENCE_INSERT, [(now, thread_id, *reading.params()) for reading in readings],
                    )
                    await db.execute(_INDEPENDENCE_PRUNE, (now - self._retention_seconds,))
                    await db.commit()
                finally:
                    await _release(db)
            return True

        try:
            return await asyncio.wait_for(_append(), RECORD_TIMEOUT_SECONDS)
        except Exception:
            logger.warning(
                "AD-1428: the independence readings of thread %s were not recorded; the fan-out is unaffected",
                thread_id, exc_info=True,
            )
            return False

    async def read(self) -> list[DeliberationShadowRow]:
```

### I-F1 to I-F6: the hook, `src/probos/routers/thread_fanout.py` (candidate text; the batch changes none of these lines)

**I-F1** (candidate `:563-567`).

SEARCH:
```python
    _semantic_replies: list[dict[str, str]] | None = None,
    current_input_hashes: list[str] | None = None,
    captain_turn: bool = False,
) -> list[dict[str, Any]]:
    """One reactivity round (AD-935): facilitate over ``candidate_ids`` (minus
```
REPLACE:
```python
    _semantic_replies: list[dict[str, str]] | None = None,
    current_input_hashes: list[str] | None = None,
    captain_turn: bool = False,
    independent_convergence: Any = None,
    _independence_readings: list[Any] | None = None,
) -> list[dict[str, Any]]:
    """One reactivity round (AD-935): facilitate over ``candidate_ids`` (minus
```

**I-F2** (candidate `:582-585`).

SEARCH:
```python
    ``captain_turn`` (AD-1378 S0) marks each send as the Captain's own words to the addressed agent; only round 0
    of a Captain-opened fan-out passes it.
    """
    candidate_pool = [a for a in candidate_ids if a not in exclude_ids]
```
REPLACE:
```python
    ``captain_turn`` (AD-1378 S0) marks each send as the Captain's own words to the addressed agent; only round 0
    of a Captain-opened fan-out passes it.

    ``independent_convergence`` (AD-1428 S3) is the runtime's assessor, or None; when the gate reads converged it
    assesses the window, appends the reading to ``_independence_readings``, and in enforce may replace the order
    (cognitive/independent_convergence.py states the rule).
    """
    candidate_pool = [a for a in candidate_ids if a not in exclude_ids]
```

**I-F3** (candidate `:598-621`).

SEARCH:
```python
    signals: list[SpeakerSignals] = []
    _room_scores: list[Any] = []
    try:
        facilitator = ChatFacilitator.from_config(
            getattr(runtime, "config", None),
            broadcast=broadcast,
            max_speakers_override=max_speakers_override,
        )
        signals = _assemble_speaker_signals(
            runtime, trigger_body, candidate_pool, prior, addressed_callsigns
        )
        recent_agent_msgs = [
            (m.author_id, project_persisted_convergence_body(m.body, m.metadata))
            for m in prior[-_CONVERGENCE_WINDOW:] if m.role == "agent"
        ]
        result = facilitator.facilitate(signals, recent_agent_msgs)
        speaking_order = result.speaking_order
        _room_scores = list(result.scores)
    except Exception:
        logger.warning(
            "AD-915: facilitation failed for thread=%s; falling back to AD-914 order",
            thread_id, exc_info=True,
        )
        speaking_order = list(candidate_pool)
```
REPLACE:
```python
    signals: list[SpeakerSignals] = []
    _room_scores: list[Any] = []
    # AD-1428 S3 (#2076): set only when the gate read converged and the assessor runs: the messages it compared. Just
    # before it, _open_order takes the order the same facilitator gives a room that has not converged (no recent
    # message, so is_converged is False); it is read only once this window is set.
    _converged_window: list[Any] | None = None
    try:
        facilitator = ChatFacilitator.from_config(
            getattr(runtime, "config", None),
            broadcast=broadcast,
            max_speakers_override=max_speakers_override,
        )
        signals = _assemble_speaker_signals(
            runtime, trigger_body, candidate_pool, prior, addressed_callsigns
        )
        recent_agent_msgs = [
            (m.author_id, project_persisted_convergence_body(m.body, m.metadata))
            for m in prior[-_CONVERGENCE_WINDOW:] if m.role == "agent"
        ]
        result = facilitator.facilitate(signals, recent_agent_msgs)
        speaking_order = result.speaking_order
        _room_scores = list(result.scores)
        if result.converged and independent_convergence is not None:
            _open_order: list[str] = facilitator.facilitate(signals, []).speaking_order
            _converged_window = [m for m in prior[-_CONVERGENCE_WINDOW:] if m.role == "agent"]
    except Exception:
        logger.warning(
            "AD-915: facilitation failed for thread=%s; falling back to AD-914 order",
            thread_id, exc_info=True,
        )
        speaking_order = list(candidate_pool)
    # AD-1428 S3 (#2076): independent convergence (cognitive/independent_convergence.py states the rule). The reading
    # is kept for the fan-out's record; in enforce, one that is not independent dispatches the order for a room that
    # has not converged, so the chat ends by its other stops. assess() raises no Exception.
    if _converged_window is not None:
        _reading = await independent_convergence.assess(_converged_window, round0=before is not None)
        if _independence_readings is not None:
            _independence_readings.append(_reading)
        if _reading.continues_chat:
            speaking_order = _open_order
```

**I-F4** (candidate `:1692-1710`).

SEARCH:
```python
    round0_trigger_speaker = "Captain"
    if opener_id:
        round0_trigger_speaker = _roster_callsigns.get(opener_id) or opener_id
    round0 = await _fan_one_round(
        runtime, store, thread_id,
        trigger_body=captain_body,
        trigger_speaker=round0_trigger_speaker,
        candidate_ids=agent_ids,
        exclude_ids=({opener_id} if opener_id else set()),
        vision_messages=vision_messages, sanity_gate=sanity_gate, t_start=t_start,
        before=captain_msg.created_at,
        room_roster=room_roster,
        grounding_cue=grounding_cue,
        broadcast=broadcast_weights,
        max_speakers_override=_speakers_override,
        _semantic_replies=semantic_replies,
        current_input_hashes=current_input_hashes,
        captain_turn=opener_id is None,
    )
```
REPLACE:
```python
    round0_trigger_speaker = "Captain"
    if opener_id:
        round0_trigger_speaker = _roster_callsigns.get(opener_id) or opener_id
    # AD-1428 S3 (#2076): the assessor; None while group_chat.independent_convergence is off (the default) and in a
    # task room, so off adds no await. Each round's converged reading is kept here and stored once after the rounds.
    _independence = (
        getattr(runtime, "independent_convergence", None) if getattr(thread, "task_id", None) is None else None
    )
    _independence_readings: list[Any] | None = [] if _independence is not None else None
    round0 = await _fan_one_round(
        runtime, store, thread_id,
        trigger_body=captain_body,
        trigger_speaker=round0_trigger_speaker,
        candidate_ids=agent_ids,
        exclude_ids=({opener_id} if opener_id else set()),
        vision_messages=vision_messages, sanity_gate=sanity_gate, t_start=t_start,
        before=captain_msg.created_at,
        room_roster=room_roster,
        grounding_cue=grounding_cue,
        broadcast=broadcast_weights,
        max_speakers_override=_speakers_override,
        _semantic_replies=semantic_replies,
        current_input_hashes=current_input_hashes,
        captain_turn=opener_id is None,
        independent_convergence=_independence,
        _independence_readings=_independence_readings,
    )
```

**I-F5** (candidate `:1836-1843`).

SEARCH:
```python
                    max_speakers_override=_speakers_override,
                    _semantic_replies=semantic_replies,
                    current_input_hashes=current_input_hashes,
                )
            except Exception:
                logger.warning(
                    "AD-935: reactivity round failed for thread=%s; returning "
```
REPLACE:
```python
                    max_speakers_override=_speakers_override,
                    _semantic_replies=semantic_replies,
                    current_input_hashes=current_input_hashes,
                    independent_convergence=_independence,
                    _independence_readings=_independence_readings,
                )
            except Exception:
                logger.warning(
                    "AD-935: reactivity round failed for thread=%s; returning "
```

**I-F6** (candidate `:1866-1869`).

SEARCH:
```python
        # AD-1428 S3b (#2076): the reading of AD-1427's settlement log, at the same fan-out. It only reads that log,
        # writes only to the shadow store, raises no Exception and has its own deadline.
        await _shadow.record_retractions(thread_id=thread_id)
    return all_replies
```
REPLACE:
```python
        # AD-1428 S3b (#2076): the reading of AD-1427's settlement log, at the same fan-out. It only reads that log,
        # writes only to the shadow store, raises no Exception and has its own deadline.
        await _shadow.record_retractions(thread_id=thread_id)
    # AD-1428 S3 (#2076): this fan-out's converged readings, in one write to the deliberation shadow store (none in a
    # task room or while off). record() raises no Exception and has the store's deadline.
    if _independence is not None and _independence_readings:
        await _independence.record(thread_id=thread_id, readings=_independence_readings)
    return all_replies
```

### I-R1: wiring, `src/probos/runtime.py` (candidate `:3592-3596`; S4's Q-R1 edits `:3277-3284`, a separate hunk)

SEARCH:
```python
        self.hook_bus = comm.hook_bus  # AD-1004 substrate / AD-1012 wiring
        self.acm = comm.acm
        self.ontology = comm.ontology

        # BF-679: Stitch the Tier 2 reader-identity resolver onto Oracle now
```
REPLACE:
```python
        self.hook_bus = comm.hook_bus  # AD-1004 substrate / AD-1012 wiring
        self.acm = comm.acm
        self.ontology = comm.ontology
        # AD-1428 S3 (#2076): independent convergence, built here because it reads the ontology. Off (the default)
        # builds nothing; shadow and enforce also need the deliberation shadow store built above (None otherwise, with
        # a WARNING). group_chat_fanout reads this value at each fan-out.
        from probos.cognitive.independent_convergence import build_independent_convergence
        self.independent_convergence = (
            build_independent_convergence(
                self.config, store=self.deliberation_shadow, episodic_memory=self.episodic_memory,
                registry=self.registry, ontology=self.ontology, identity_registry=self.identity_registry,
            )
            if self.config.group_chat.independent_convergence != "off"
            else None
        )

        # BF-679: Stitch the Tier 2 reader-identity resolver onto Oracle now
```

### I-C1: the setting, `src/probos/config_models/experience.py` (candidate `:595-603`)

SEARCH:
```python
    # off; the Captain arms it to start the baseline. Rows older than the retention are deleted at each write.
    deliberation_metrics_enabled: bool = False
    deliberation_metrics_retention_days: int = Field(default=90, ge=1)

    @model_validator(mode="after")
```
REPLACE:
```python
    # off; the Captain arms it to start the baseline. Rows older than the retention are deleted at each write.
    deliberation_metrics_enabled: bool = False
    deliberation_metrics_retention_days: int = Field(default=90, ge=1)
    # AD-1428 S3 (#2076): independent convergence. shadow assesses each converged reading of the AD-915 gate by rule
    # and stores it in deliberation_shadow.db (it needs deliberation_metrics_enabled); enforce also keeps a chat whose
    # convergence is not independent going, up to the existing round caps. cognitive/independent_convergence.py
    # states the rule. Default off; enforce changes when a chat ends, which the crew sees, and the Captain arms it.
    independent_convergence: Literal["off", "shadow", "enforce"] = "off"

    @model_validator(mode="after")
```

### I-D1: the declaration, `src/probos/cognitive/storage_declarations.py` (candidate `:378-392`)

SEARCH:
```python
        retention_note=(
            "Append-only: per measured group chat fan-out, one deliberation_shadow_event row and (AD-1428 S3b) one "
            "retraction_shadow_event row, and no UPDATE. Each write deletes its table's rows older than "
            "group_chat.deliberation_metrics_retention_days (default 90) in the same transaction. No reply text, "
            "callsign, agent id, claim, source or conflict id is stored."
        ),
```
REPLACE:
```python
        retention_note=(
            "Append-only: per measured group chat fan-out, one deliberation_shadow_event row, (AD-1428 S3b) one "
            "retraction_shadow_event row and (AD-1428 S3) one independence_shadow_event row per converged reading of "
            "the gate, and no UPDATE. Each write deletes its table's rows older than "
            "group_chat.deliberation_metrics_retention_days (default 90) in the same transaction. No reply text, "
            "callsign, agent id, episode id, claim, source or conflict id is stored."
        ),
```

### I-X1 to I-X3: tests that pin the configuration

**I-X1** `tests/test_ad1152_agentic_correlation.py` (candidate `:405-409`; #1929's and S4's pops sit at the qualification lines above: separate hunks).

SEARCH:
```python
    assert config["group_chat"].pop("deliberation_metrics_enabled") is False
    assert config["group_chat"].pop("deliberation_metrics_retention_days") == 90
    # Deleted fields and changed defaults (BF-983, #1676). Each one moved the digest, which was refreshed by measurement
```
REPLACE:
```python
    assert config["group_chat"].pop("deliberation_metrics_enabled") is False
    assert config["group_chat"].pop("deliberation_metrics_retention_days") == 90
    # AD-1428 S3 (#2076) adds the independent convergence mode to the group chat section after this capture. It is off
    # by default, and this observation runs no group chat fan-out.
    assert config["group_chat"].pop("independent_convergence") == "off"
    # Deleted fields and changed defaults (BF-983, #1676). Each one moved the digest, which was refreshed by measurement
```

**I-X2** `tests/test_ad1270e2c_experience_models.py` (candidate `:167-170`).

SEARCH:
```python
                           # AD-1428 S1 (#2076) appended the deliberation shadow's two fields after the move.
                           'deliberation_metrics_enabled': False,
                           'deliberation_metrics_retention_days': 90},
```
REPLACE:
```python
                           # AD-1428 S1 (#2076) appended the deliberation shadow's two fields after the move.
                           'deliberation_metrics_enabled': False,
                           'deliberation_metrics_retention_days': 90,
                           # AD-1428 S3 (#2076) appended the independent convergence mode.
                           'independent_convergence': 'off'},
```

**I-X3** `tests/test_ad1270e1_config_facade.py` (written against S4's expected text after S4's re-anchor, S4 section 13: N = 1923 there; section 13 below gives the rule if the merged value differs).

SEARCH:
```python
    # AD-1428 S1 (#2076) adds GroupChatConfig's deliberation_metrics_enabled and deliberation_metrics_retention_days (1921 -> 1923).
    # AD-1428 S4 (#2076) adds QualificationConfig.hidden_profile_probe_enabled (1923 -> 1924).
    assert counts["field_definitions"] == 1924  # AD-1428 S4 (#2076): 1923 -> 1924; AD-1206 intentionally adds github_repository.
```
REPLACE:
```python
    # AD-1428 S1 (#2076) adds GroupChatConfig's deliberation_metrics_enabled and deliberation_metrics_retention_days (1921 -> 1923).
    # AD-1428 S4 (#2076) adds QualificationConfig.hidden_profile_probe_enabled (1923 -> 1924).
    # AD-1428 S3 (#2076) adds GroupChatConfig.independent_convergence (1924 -> 1925).
    assert counts["field_definitions"] == 1925  # AD-1428 S3 (#2076): 1924 -> 1925; AD-1206 intentionally adds github_repository.
```

## 7. Tests

### The new file (full text), `tests/test_ad1428_s3_independent_convergence.py`

```python
"""AD-1428 S3 (#2076): independent convergence. Each converged reading of the AD-915 gate is assessed by rule over
the evidence of the messages it compared; shadow stores it, enforce keeps a dependent convergence going up to the
existing round caps.

The real fan-out runs with S1's helpers (four crew agents, two speakers per round, up to two cascade rounds); each
reply's result carries a context manifest naming one episode of its author. The #2072 cases and the memory security
case run on a real EpisodicMemory on a temporary path. No LLM is called, and no verdict is a duration.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

import probos.cognitive.deliberation_shadow_store as shadow_module
import probos.routers.thread_fanout as thread_fanout
from probos.cognitive.deliberation_shadow_store import (
    DELIBERATION_SHADOW_DB,
    DeliberationShadowStore,
    build_deliberation_shadow,
)
from probos.cognitive.episodic import EpisodicMemory
from probos.cognitive.independent_convergence import (
    MAX_EPISODES_READ,
    IndependenceReading,
    IndependentConvergence,
    build_independent_convergence,
    manifest_episode_ids,
    model_diversity,
    score_window,
)
from probos.cognitive.llm_client import MockLLMClient
from probos.cognitive.retraction_rule import episode_citation
from probos.config import CommunicationsConfig, GroupChatConfig, SystemConfig
from probos.config_models.crew import MemorySecurityConfig
from probos.config_models.knowledge import BeliefRevisionConfig
from probos.consensus.trust import TrustNetwork
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.runtime import ProbOSRuntime
from probos.storage.sqlite_factory import default_factory
from probos.threads import ChatThreadStore
from probos.types import Episode, IntentMessage, IntentResult
from tests.test_ad1428_s1_deliberation_shadow import (
    _CASCADE,
    _CONV,
    _CREW_TYPES,
    _FakeAgent,
    _FakeCallsigns,
    _FakeRegistry,
    _cascade_gc,
    _run,
    _seq_clock,
)

_NOW = 1_000_000.0
_T0 = 1_700_000_000.0  # long ago, as tests/test_bf1043_s2_episode_source_default.py stores its episodes
_DEPARTMENTS = {"scout": "science", "diagnostician": "medical", "architect": "science", "operations_officer": "operations"}
_LOG = "probos.cognitive.independent_convergence"


def _manifest(*ids: str) -> dict[str, Any]:
    episodes = [{"id": episode_id, "source": "direct"} for episode_id in ids]
    return {"context_manifest": {"v": 1, "path": "single_pass", "recall": {"ran": True, "episodes": episodes}}}


def _message(author: str, *ids: str) -> SimpleNamespace:
    return SimpleNamespace(author_id=author, role="agent", body=_CONV, metadata=_manifest(*ids) if ids else {})


def _ep(
    episode_id: str, owner: str, *, source: Any = "direct", origin: str = "", channel: str = "", trigger_agent: str = "",
) -> SimpleNamespace:
    anchors = SimpleNamespace(channel=channel, trigger_type="", trigger_agent=trigger_agent, source_origin_id=origin)
    return SimpleNamespace(id=episode_id, agent_ids=[owner], source=source, anchors=anchors)


def _dept(agent_id: str) -> str:
    return {"a": "science", "b": "medical", "c": "science"}.get(agent_id, "")


def _own(agent_id: str) -> frozenset[str]:
    return frozenset({agent_id})


def _score(window: list[tuple[str, tuple[str, ...]]], found: dict[str, Any] | None) -> Any:
    return score_window(window, found, department_of=_dept, owner_ids=_own)


def _reading(mode: str, state: str, anchored_departments: int) -> IndependenceReading:
    return IndependenceReading(
        mode=mode, state=state, round0=False, window_replies=4, voices=4, departments=3, episodes_asked=4,
        episodes_capped=False, episodes_counted=4, anchored_voices=3, anchored_departments=anchored_departments,
        model_state="unknown", model_families=0,
    )


def _assessor(memory: Any, *, timeout_seconds: float = 2.0, department_of: Callable[[str], str] = _dept) -> IndependentConvergence:
    return IndependentConvergence(
        mode="shadow", store=MagicMock(spec=DeliberationShadowStore), episodic_memory=memory,
        department_of=department_of, owner_ids=_own, model_state="unknown", model_families=0,
        timeout_seconds=timeout_seconds,
    )


def _empty_memory() -> MagicMock:
    memory = MagicMock()
    memory.get_by_ids = AsyncMock(return_value=[])
    return memory


@contextlib.asynccontextmanager
async def _memory(root: Path) -> AsyncIterator[EpisodicMemory]:
    store = EpisodicMemory(db_path=str(root / "chroma" / "episodes.db"), max_episodes=100, relevance_threshold=0.0)
    await store.start()
    try:
        yield store
    finally:
        await store.stop()


def _stored(episode_id: str, owner: str, source: Any) -> Episode:
    return Episode(
        id=episode_id, timestamp=_T0, user_input=f"{owner} read the coolant loop at 12 degrees ({episode_id})",
        agent_ids=[owner], outcomes=[{"intent": "ad1428_s3_report", "success": True}],
        correlation_id=f"corr-{episode_id}", source=source,
    )


_ROW_COLUMNS = (
    "thread_id, mode, state, round0, window_replies, voices, departments, episodes_asked, episodes_capped, "
    "episodes_counted, anchored_voices, anchored_departments, model_state, model_families, independent, continued"
)


async def _independence_rows(root: Path) -> list[tuple[Any, ...]]:
    db = await shadow_module._open(default_factory, str(root / DELIBERATION_SHADOW_DB))
    try:
        cursor = await db.execute(f"SELECT {_ROW_COLUMNS} FROM independence_shadow_event ORDER BY seq")
        return [tuple(row) for row in await cursor.fetchall()]
    finally:
        await shadow_module._release(db)


# --- the rule --------------------------------------------------------------------------------------------------------


def test_manifest_ids_come_from_the_recall_section_and_any_other_shape_gives_none() -> None:  # T1
    metadata = _manifest("e1", "e2", "e1")
    metadata["context_manifest"]["recall"]["episodes"] += [{"id": 7}, {"id": ""}, "e3", {"source": "direct"}]
    assert manifest_episode_ids(metadata) == ("e1", "e2")
    # The stub and not-run markers beside valid entries: the normal builder never writes these, so each case holds an
    # entry that would otherwise be read.
    stub, not_run, ran_unset = _manifest("e1"), _manifest("e1"), _manifest("e1")
    stub["context_manifest"]["unrecorded"] = "oversize"
    not_run["context_manifest"]["recall"]["ran"] = False
    del ran_unset["context_manifest"]["recall"]["ran"]
    others: list[Any] = [
        {}, None, "text", {"context_manifest": {"v": 1, "path": "agentic", "unrecorded": "oversize"}},
        {"context_manifest": {"recall": {"ran": False}}}, {"context_manifest": {"recall": {"ran": True, "episodes": "e1"}}},
        stub, not_run, ran_unset,
    ]
    for other in others:
        assert manifest_episode_ids(other) == ()


@pytest.mark.parametrize(
    ("models", "expected"),
    [
        (("claude-sonnet-4-6", "anthropic/claude-opus-4-1", "claude-haiku-4-5"), ("single_family", 1)),
        (("claude-sonnet-4-6", "gpt-5", "claude-haiku-4-5"), ("several_families", 2)),
        (("claude-sonnet-4-6", "", "claude-haiku-4-5"), ("unknown", 1)),
        (("claude-sonnet-4-6", "house-model-7", "gpt-5"), ("unknown", 2)),
        ((), ("unknown", 0)),
    ],
    ids=["one-family", "two-families", "a-tier-without-a-model", "a-family-not-known", "no-tier"],
)
def test_the_model_signal_is_one_family_several_or_unknown(models: tuple[str, ...], expected: tuple[str, int]) -> None:  # T2
    assert model_diversity(models) == expected


def test_two_departments_each_with_its_own_counted_episode_are_independent() -> None:  # T3
    counts = _score([("a", ("ea",)), ("b", ("eb",)), ("c", ())], {"ea": _ep("ea", "a"), "eb": _ep("eb", "b")})
    assert (counts.voices, counts.departments, counts.episodes_counted) == (3, 2, 2)
    assert (counts.anchored_voices, counts.anchored_departments) == (2, 2)


@pytest.mark.parametrize(
    "episode",
    [
        _ep("eb", "b", source="unknown"),
        _ep("eb", "b", source=""),
        _ep("eb", "b", source="secondhand"),
        _ep("eb", "b", source="group_chat_fanout"),
        _ep("eb", "b", channel="ward_room"),
        _ep("eb", "c"),
        None,
    ],
    ids=["unknown", "no-source", "secondhand", "unrecognised-label", "message", "another-agents", "not-found"],
)
def test_an_episode_without_a_counted_source_never_anchors_a_voice(episode: Any) -> None:  # T4
    found = {"ea": _ep("ea", "a")} | ({"eb": episode} if episode is not None else {})
    counts = _score([("a", ("ea",)), ("b", ("eb",))], found)
    assert (counts.episodes_counted, counts.anchored_voices, counts.anchored_departments) == (1, 1, 1)


@pytest.mark.parametrize("department_b", ["science", ""], ids=["same-department", "department-not-read"])
def test_anchored_voices_in_one_department_or_without_one_are_not_independent(department_b: str) -> None:  # T5
    departments = {"a": "science", "b": department_b, "m": "medical"}
    counts = score_window(
        [("a", ("ea",)), ("b", ("eb",)), ("m", ())], {"ea": _ep("ea", "a"), "eb": _ep("eb", "b")},
        department_of=departments.__getitem__, owner_ids=_own,
    )
    assert (counts.departments, counts.anchored_voices, counts.anchored_departments) == (2, 2, 1)


def test_a_shared_origin_or_a_shared_episode_anchors_one_voice_only() -> None:  # T6
    shared_origin = {"ea": _ep("ea", "a", origin="report-7"), "eb": _ep("eb", "b", origin="report-7")}
    assert _score([("a", ("ea",)), ("b", ("eb",))], shared_origin).anchored_voices == 1
    group = SimpleNamespace(id="eg", agent_ids=["a", "b"], source="direct", anchors=None)
    counts = _score([("a", ("eg",)), ("b", ("eg",))], {"eg": group})
    assert (counts.episodes_counted, counts.anchored_voices) == (1, 1)
    apart = {"ea": _ep("ea", "a", origin="report-7"), "eb": _ep("eb", "b", origin="report-8")}
    assert _score([("a", ("ea",)), ("b", ("eb",))], apart).anchored_departments == 2


@pytest.mark.parametrize(
    ("mode", "state", "anchored", "independent", "continues"),
    [
        ("shadow", "measured", 2, True, False),
        ("shadow", "measured", 1, False, False),
        ("enforce", "measured", 2, True, False),
        ("enforce", "measured", 1, False, True),
        ("enforce", "unread", 3, False, True),
    ],
)
def test_independent_needs_a_measured_reading_and_two_anchored_departments_and_only_enforce_continues(
    mode: str, state: str, anchored: int, independent: bool, continues: bool,
) -> None:  # T7
    reading = _reading(mode, state, anchored)
    assert (reading.independent, reading.continues_chat) == (independent, continues)
    assert reading.params()[-2:] == (int(independent), int(continues))


# --- the assessor ----------------------------------------------------------------------------------------------------


async def test_each_id_is_looked_up_once_up_to_the_cap_with_the_evidence_filter() -> None:  # T8
    memory = _empty_memory()
    ids = [f"e{i}" for i in range(MAX_EPISODES_READ + 2)]
    reading = await _assessor(memory).assess([_message("a", *ids[:70]), _message("b", *ids[60:])], round0=False)
    memory.get_by_ids.assert_awaited_once_with(ids[:MAX_EPISODES_READ], for_evidence=True)
    assert (reading.state, reading.episodes_asked, reading.episodes_capped) == ("measured", MAX_EPISODES_READ, True)
    assert (reading.window_replies, reading.voices, reading.episodes_counted) == (2, 2, 0)


class _Stalled:
    async def get_by_ids(self, ids: list[str], *, for_evidence: bool = False) -> list[Any]:
        await asyncio.Event().wait()
        return []


class _Raising:
    async def get_by_ids(self, ids: list[str], *, for_evidence: bool = False) -> list[Any]:
        raise RuntimeError("the collection is not readable")


@pytest.mark.parametrize("memory", [None, _Raising(), _Stalled()], ids=["not-wired", "raises", "stalls"])
async def test_a_lookup_not_wired_raising_or_stalled_is_unread_and_not_independent(memory: Any) -> None:  # T9
    reading = await _assessor(memory, timeout_seconds=0.05).assess([_message("a", "ea"), _message("b", "eb")], round0=False)
    assert (reading.state, reading.independent, reading.departments) == ("unread", False, 2)
    assert (reading.episodes_asked, reading.episodes_counted) == (2, 0)


async def test_an_assessment_that_raises_gives_an_unread_reading_and_a_warning(caplog: Any) -> None:  # T10
    def _broken(agent_id: str) -> str:
        raise RuntimeError("the ontology is not readable")

    with caplog.at_level(logging.WARNING, logger=_LOG):
        reading = await _assessor(_empty_memory(), department_of=_broken).assess(
            [_message("a", "ea"), _message("b", "eb")], round0=True,
        )
    assert (reading.state, reading.round0, reading.voices, reading.independent) == ("unread", True, 2, False)
    assert "AD-1428" in caplog.text


async def test_a_cancelled_lookup_propagates() -> None:  # T11
    task = asyncio.create_task(_assessor(_Stalled(), timeout_seconds=60.0).assess([_message("a", "ea")], round0=False))
    for _ in range(5):
        await asyncio.sleep(0)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_a_real_memory_reads_an_episode_stored_without_a_source_as_unknown_and_it_never_counts(
    tmp_path: Path,
) -> None:  # T12
    async with _memory(tmp_path) as memory:
        for episode in (_stored("ep-a", "a", "direct"), _stored("ep-b", "b", ""), _stored("ep-b2", "b", "direct")):
            await memory.store(episode)
        assessor = _assessor(memory)
        without = await assessor.assess([_message("a", "ep-a"), _message("b", "ep-b")], round0=False)
        with_source = await assessor.assess([_message("a", "ep-a"), _message("b", "ep-b2")], round0=False)
        [unknown] = await memory.get_by_ids(["ep-b"], for_evidence=True)
    assert unknown.source == "unknown"  # premise: BF-1043 (#2072) stores and reads it so
    assert (without.state, without.episodes_counted, without.anchored_voices, without.independent) == (
        "measured", 1, 1, False,
    )
    assert (with_source.episodes_counted, with_source.anchored_departments, with_source.independent) == (2, 2, True)


# --- the builder and the boot ------------------------------------------------------------------------------------------


async def test_off_builds_nothing_and_a_mode_without_the_store_builds_nothing_with_a_warning(
    tmp_path: Path, caplog: Any,
) -> None:  # T13
    store = await build_deliberation_shadow(GroupChatConfig(deliberation_metrics_enabled=True), data_dir=tmp_path)
    wiring: dict[str, Any] = {"episodic_memory": None, "registry": None, "ontology": None, "identity_registry": None}
    assert build_independent_convergence(SystemConfig(), store=store, **wiring) is None
    with caplog.at_level(logging.WARNING, logger=_LOG):
        for mode in ("shadow", "enforce"):
            config = SystemConfig(group_chat=GroupChatConfig(independent_convergence=mode))
            assert build_independent_convergence(config, store=None, **wiring) is None
            built = build_independent_convergence(config, store=store, **wiring)
            assert isinstance(built, IndependentConvergence) and built.mode == mode
    assert caplog.text.count("deliberation shadow store is not running") == 2


@pytest.mark.parametrize(
    ("metrics", "mode", "built"),
    [(True, None, False), (True, "shadow", True), (False, "enforce", False)],
    ids=["default-off", "shadow-with-the-store", "enforce-without-the-store"],
)
async def test_a_boot_builds_the_assessor_only_for_a_mode_with_the_store(
    tmp_path: Path, metrics: bool, mode: str | None, built: bool,
) -> None:  # T14
    memory = MagicMock(spec=EpisodicMemory)
    memory.start = AsyncMock()
    memory.stop = AsyncMock()
    memory.recall = AsyncMock(return_value=[])
    memory.store = AsyncMock()
    memory.get_stats = AsyncMock(return_value={})
    chosen = {} if mode is None else {"independent_convergence": mode}
    config = SystemConfig(group_chat=GroupChatConfig(deliberation_metrics_enabled=metrics, **chosen))
    rt = ProbOSRuntime(config=config, data_dir=tmp_path / "data", llm_client=MockLLMClient(), episodic_memory=memory)
    await rt.start()
    try:
        assert isinstance(rt.independent_convergence, IndependentConvergence) is built
    finally:
        await rt.stop()


async def test_the_builder_reads_departments_through_the_ontology_and_owners_through_the_identity_registry(
    tmp_path: Path,
) -> None:  # T15
    store = await build_deliberation_shadow(GroupChatConfig(deliberation_metrics_enabled=True), data_dir=tmp_path)
    memory = MagicMock()
    memory.get_by_ids = AsyncMock(return_value=[_ep("ea", "uuid-a"), _ep("eb", "uuid-b")])  # under sovereign ids
    assessor = build_independent_convergence(
        SystemConfig(group_chat=GroupChatConfig(independent_convergence="shadow")), store=store,
        episodic_memory=memory, registry=_FakeRegistry({"a": _FakeAgent("scout"), "b": _FakeAgent("diagnostician")}),
        ontology=SimpleNamespace(get_agent_department=_DEPARTMENTS.get),
        identity_registry=SimpleNamespace(get_by_slot=lambda slot: SimpleNamespace(agent_uuid=f"uuid-{slot}")),
    )
    assert assessor is not None
    reading = await assessor.assess([_message("a", "ea"), _message("b", "eb"), _message("x")], round0=False)
    assert (reading.voices, reading.departments, reading.anchored_departments, reading.independent) == (3, 2, 2, True)


@pytest.mark.parametrize(
    "episode",
    [
        _ep("eb", "b", source="unknown", channel="dm", trigger_agent="captain"),
        _ep("eb", "b", channel="dm", trigger_agent="captain"),
        _ep("eb", "b", channel="feedback", trigger_agent="captain"),
        _ep("eb", "b", channel="dm"),
    ],
    ids=["captain-unknown-source", "captain-counted-label", "captain-correction", "message"],
)
async def test_with_the_captain_counted_as_a_source_a_captain_labelled_or_message_episode_still_never_counts(
    tmp_path: Path, episode: Any,
) -> None:  # T26
    captain = episode.anchors.trigger_agent == "captain"
    # premise: AD-1427 counts the Captain's words under the setting (and never a plain message)
    assert episode_citation(episode, {"b"}, captain_counts=True) == ("episode:eb" if captain else "")
    store = await build_deliberation_shadow(GroupChatConfig(deliberation_metrics_enabled=True), data_dir=tmp_path)
    memory = MagicMock()
    memory.get_by_ids = AsyncMock(return_value=[_ep("ea", "a"), episode])
    config = SystemConfig(
        group_chat=GroupChatConfig(independent_convergence="shadow"),
        belief_revision=BeliefRevisionConfig(captain_counts_as_source=True),
    )
    assessor = build_independent_convergence(
        config, store=store, episodic_memory=memory,
        registry=_FakeRegistry({"a": _FakeAgent("scout"), "b": _FakeAgent("diagnostician")}),
        ontology=SimpleNamespace(get_agent_department=_DEPARTMENTS.get), identity_registry=None,
    )
    assert assessor is not None
    reading = await assessor.assess([_message("a", "ea"), _message("b", "eb")], round0=False)
    assert (reading.departments, reading.episodes_counted, reading.anchored_voices) == (2, 1, 1)
    assert (reading.anchored_departments, reading.independent) == (1, False)


async def test_the_evidence_read_reports_what_one_evidence_read_reports_and_honours_an_enforced_drop(
    tmp_path: Path,
) -> None:  # T27
    """Documents the unchanged telemetry of the evidence read, not a repair: it passes before and after round 1's
    repairs."""
    events: list[tuple[Any, Any]] = []
    window = [_message("a", "ep-a"), _message("b", "ep-b")]
    async with _memory(tmp_path) as memory:
        for episode in (_stored("ep-a", "a", "direct"), _stored("ep-b", "b", "direct")):
            await memory.store(episode)
        # AD-1360's rule judges a direct episode stored after the cutoff; with no cycle registry bound it records
        # "unchecked", which AD-607b reads as a provenance gap (observational while every enforce_* flag is false).
        memory.set_security_event_emitter(lambda event_type, payload: events.append((event_type, payload.get("episode_id"))))
        memory.set_security_config(MemorySecurityConfig(correlation_cutoff=1.0))
        before = asyncio.all_tasks()
        observed = await _assessor(memory).assess(window, round0=False)
        started = asyncio.all_tasks() - before
        assessed = list(events)
        events.clear()
        await memory.get_by_ids(["ep-a", "ep-b"], for_evidence=True)
        direct = list(events)
        memory.set_security_config(MemorySecurityConfig(correlation_cutoff=1.0, enforce_provenance=True))
        enforced = await _assessor(memory).assess(window, round0=False)
    assert direct, "premise: the two episodes read as provenance gaps"
    assert assessed == direct  # the reports of one evidence read, no more
    assert started == set()  # S3 starts no task; the runtime publishes the memory layer's events in its own
    assert (observed.episodes_counted, observed.independent) == (2, True)  # observational: reported and still counted
    assert (enforced.state, enforced.episodes_counted, enforced.independent) == ("measured", 0, False)


# --- the store -------------------------------------------------------------------------------------------------------


class _BlockedWrite:
    """A connection with the write surface ``record_independence`` uses (execute, executemany, commit and the release
    method) whose executemany never returns, as a SQLite call that waits. It records each call it entered and whether
    it was released."""

    def __init__(self) -> None:
        self.released = False
        self.calls: list[str] = []

    async def execute(self, sql: str, params: Any = ()) -> None:
        self.calls.append("execute")

    async def executemany(self, sql: str, params: Any) -> None:
        self.calls.append("executemany")
        await asyncio.Event().wait()

    async def commit(self) -> None:
        self.calls.append("commit")

    async def close(self) -> None:
        self.released = True


class _Switch:
    """A ConnectionFactory over the default one: ``mode`` "refuse" raises at connect, "block" hands out ``blocked``."""

    def __init__(self) -> None:
        self.mode = "ok"
        self.blocked = _BlockedWrite()

    async def connect(self, db_path: str) -> Any:
        if self.mode == "refuse":
            raise OSError("the data directory is not writable")
        if self.mode == "block":
            return self.blocked
        return await default_factory.connect(db_path)


async def test_the_readings_of_a_fanout_are_written_in_one_call_and_old_rows_pruned(tmp_path: Path) -> None:  # T16
    clock = {"now": _NOW}
    store = DeliberationShadowStore(
        db_path=str(tmp_path / DELIBERATION_SHADOW_DB), retention_days=1, wall_fn=lambda: clock["now"],
    )
    assert await store.start()
    first, second = _reading("enforce", "measured", 1), _reading("shadow", "unread", 0)
    assert await store.record_independence(thread_id="t-1", readings=[first, second])
    assert await _independence_rows(tmp_path) == [("t-1", *first.params()), ("t-1", *second.params())]
    clock["now"] = _NOW + 2 * 86400.0
    assert await store.record_independence(thread_id="t-2", readings=[first])
    assert [row[0] for row in await _independence_rows(tmp_path)] == ["t-2"]  # t-1 is older than one day by then


async def test_a_file_written_before_s3_gains_the_table_and_keeps_its_rows(tmp_path: Path) -> None:  # T17
    path = tmp_path / DELIBERATION_SHADOW_DB
    assert await DeliberationShadowStore(db_path=str(path), retention_days=90).start()
    db = await shadow_module._open(default_factory, str(path))
    try:  # the file as S1 and S3b write it: one deliberation row, the retraction table, no independence table
        await db.execute(shadow_module._INSERT, (_NOW, "s1", 1, 1, 1, None, None, None, 0, None, 0, 0.6, 12))
        await db.commit()
        await db.executescript("DROP TABLE independence_shadow_event;")
    finally:
        await shadow_module._release(db)
    store = DeliberationShadowStore(db_path=str(path), retention_days=90)
    assert await store.start()
    assert await store.record_independence(thread_id="t", readings=[_reading("shadow", "measured", 2)])
    assert [row[:3] for row in await _independence_rows(tmp_path)] == [("t", "shadow", "measured")]
    assert [row.thread_id for row in await store.read()] == ["s1"]  # S1's reader still reads S1's row


async def test_no_reading_an_unstarted_store_or_a_refused_connection_writes_nothing_and_raises_nothing(
    tmp_path: Path, caplog: Any,
) -> None:  # T18
    reading = _reading("shadow", "measured", 2)
    unstarted = DeliberationShadowStore(db_path=str(tmp_path / "unstarted.db"), retention_days=90)
    assert await unstarted.record_independence(thread_id="t", readings=[reading]) is False
    factory = _Switch()
    store = DeliberationShadowStore(
        db_path=str(tmp_path / DELIBERATION_SHADOW_DB), retention_days=90, connection_factory=factory,
    )
    assert await store.start()
    assert await store.record_independence(thread_id="t", readings=[]) is False
    factory.mode = "refuse"
    with caplog.at_level(logging.WARNING, logger="probos.cognitive.deliberation_shadow_store"):
        assert await store.record_independence(thread_id="t", readings=[reading]) is False
    assert "AD-1428" in caplog.text
    factory.mode = "ok"
    assert await _independence_rows(tmp_path) == []


async def test_a_write_that_outlasts_the_deadline_returns_false_and_is_released(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T19
    factory = _Switch()
    store = DeliberationShadowStore(
        db_path=str(tmp_path / DELIBERATION_SHADOW_DB), retention_days=90, connection_factory=factory,
    )
    assert await store.start()
    factory.mode = "block"
    monkeypatch.setattr(shadow_module, "RECORD_TIMEOUT_SECONDS", 0.05)
    assert await store.record_independence(thread_id="t", readings=[_reading("shadow", "measured", 2)]) is False
    assert factory.blocked.calls == ["execute", "executemany"]  # the busy-timeout pragma, then the blocked insert
    assert factory.blocked.released


# --- the real fan-out (the seam) -------------------------------------------------------------------------------------


class _Ontology:
    def get_agent_department(self, agent_type: str) -> str | None:
        return _DEPARTMENTS.get(agent_type)


def _fanout_env(
    root: Path, *, gc: GroupChatConfig,
) -> tuple[ChatThreadStore, SimpleNamespace, TrustNetwork, list[str], dict[str, int]]:
    """S1's four crew agents; the n-th direct_message is answered with _CASCADE[n] (the last repeats), and each
    result carries a context manifest naming one episode of its author, ep-<agent id>."""
    store = ChatThreadStore(root / "threads.db", clock=_seq_clock())
    bus = IntentBus(SignalManager(reap_interval=1.0))
    agents = {f"{t}_{i}": _FakeAgent(t) for i, t in enumerate(_CREW_TYPES)}
    tn = TrustNetwork()
    runtime = SimpleNamespace(
        chat_thread_store=store, intent_bus=bus, registry=_FakeRegistry(agents), ontology=None,
        callsign_registry=_FakeCallsigns({t: t.title() for t in _CREW_TYPES}), project_store=None, trust_network=tn,
        config=SimpleNamespace(group_chat=gc, communications=CommunicationsConfig(), attachments=None),
        deliberation_shadow=None, independent_convergence=None,
    )
    calls = {"n": 0}

    def _handler(agent_id: str) -> Callable[[IntentMessage], Awaitable[IntentResult]]:
        async def _h(intent: IntentMessage) -> IntentResult:
            n = calls["n"]
            calls["n"] += 1
            return IntentResult(
                intent_id=intent.id, agent_id=agent_id, success=True, result=_CASCADE[min(n, len(_CASCADE) - 1)],
                metadata=_manifest(f"ep-{agent_id}"),
            )

        return _h

    for aid in agents:
        bus.subscribe(aid, _handler(aid), intent_names=["direct_message"])
    return store, runtime, tn, list(agents), calls


async def _armed(root: Path, runtime: SimpleNamespace, memory: Any) -> DeliberationShadowStore:
    """S1's store and the assessor the group chat config asks for, built as the runtime builds them."""
    gc = runtime.config.group_chat
    shadow = await build_deliberation_shadow(gc, data_dir=root)
    assert shadow is not None  # premise: every case here arms S1's store
    runtime.deliberation_shadow = shadow
    runtime.independent_convergence = build_independent_convergence(
        SystemConfig(group_chat=gc), store=shadow, episodic_memory=memory, registry=runtime.registry,
        ontology=_Ontology(), identity_registry=None,
    )
    return shadow


async def test_shadow_stores_a_dependent_convergence_and_the_chat_ends_as_it_does_off(tmp_path: Path) -> None:  # T20
    seen: dict[str, Any] = {}
    for mode in ("off", "shadow"):
        root = tmp_path / mode
        root.mkdir()
        gc = _cascade_gc(deliberation_metrics_enabled=True, independent_convergence=mode)
        store, runtime, tn, ids, calls = _fanout_env(root, gc=gc)
        await _armed(root, runtime, _empty_memory())
        thread, replies = await _run(store, runtime, ids)
        seen[mode] = ([(r["agent_id"], r["text"]) for r in replies], calls["n"], tn.get_recent_events())
        rows = await _independence_rows(root)
        if mode == "off":
            assert rows == []
        else:
            (row,) = rows
            assert row[:12] == (thread.id, "shadow", "measured", 0, 4, 4, 3, 4, 0, 0, 0, 0)
            assert row[-2:] == (0, 0)
    assert seen["off"] == seen["shadow"]
    assert seen["off"][1] == 4  # premise: the gate ends the S1 cascade after four replies


async def test_enforce_keeps_a_dependent_convergence_going_to_the_round_cap_and_no_further(tmp_path: Path) -> None:  # T21
    gc = _cascade_gc(deliberation_metrics_enabled=True, independent_convergence="enforce")
    store, runtime, tn, ids, calls = _fanout_env(tmp_path, gc=gc)
    await _armed(tmp_path, runtime, _empty_memory())
    thread, replies = await _run(store, runtime, ids)
    assert (len(replies), calls["n"]) == (6, 6)  # the round the gate ended now runs; max_agent_rounds stops the next
    (row,) = await _independence_rows(tmp_path)
    assert (row[0], row[1], row[3]) == (thread.id, "enforce", 0)
    assert row[-2:] == (0, 1)
    assert tn.get_recent_events() == []  # AD-958 is off here, and S3 credits no one


async def test_enforce_an_independent_convergence_ends_the_chat_as_today(tmp_path: Path) -> None:  # T22
    gc = _cascade_gc(deliberation_metrics_enabled=True, independent_convergence="enforce")
    store, runtime, _tn, ids, calls = _fanout_env(tmp_path, gc=gc)
    async with _memory(tmp_path / "memory") as memory:
        for aid in ids:
            await memory.store(_stored(f"ep-{aid}", aid, "direct"))
        await _armed(tmp_path, runtime, memory)
        _thread, replies = await _run(store, runtime, ids)
    assert (len(replies), calls["n"]) == (4, 4)
    (row,) = await _independence_rows(tmp_path)
    assert (row[9], row[10], row[11]) == (4, 4, 3)  # counted episodes, anchored voices, anchored departments
    assert row[-2:] == (1, 0)


async def test_off_passes_no_assessor_to_any_round_and_writes_no_reading(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:  # T23
    real = thread_fanout._fan_one_round
    passed: list[tuple[Any, Any]] = []

    async def _spy(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        passed.append((kwargs["independent_convergence"], kwargs["_independence_readings"]))
        return await real(*args, **kwargs)

    monkeypatch.setattr(thread_fanout, "_fan_one_round", _spy)
    store, runtime, _tn, ids, _calls = _fanout_env(tmp_path, gc=_cascade_gc(deliberation_metrics_enabled=True))
    await _armed(tmp_path, runtime, _empty_memory())
    assert runtime.independent_convergence is None  # premise: off builds nothing
    await _run(store, runtime, ids)
    assert passed == [(None, None)] * 3
    assert await _independence_rows(tmp_path) == []


async def test_a_task_room_is_never_assessed(tmp_path: Path) -> None:  # T24
    gc = _cascade_gc(deliberation_metrics_enabled=True, independent_convergence="enforce")
    store, runtime, _tn, ids, calls = _fanout_env(tmp_path, gc=gc)
    memory = _empty_memory()
    await _armed(tmp_path, runtime, memory)
    _thread, replies = await _run(store, runtime, ids, task_id="task-1")
    assert (len(replies), calls["n"]) == (4, 4)
    memory.get_by_ids.assert_not_awaited()
    assert await _independence_rows(tmp_path) == []


async def test_round_zero_on_a_converged_thread_is_assessed_and_enforce_lets_the_crew_answer(tmp_path: Path) -> None:  # T25
    seen: dict[str, Any] = {}
    for mode in ("shadow", "enforce"):
        root = tmp_path / mode
        root.mkdir()
        gc = GroupChatConfig(max_speakers_per_turn=2, deliberation_metrics_enabled=True, independent_convergence=mode)
        store, runtime, _tn, ids, calls = _fanout_env(root, gc=gc)
        await _armed(root, runtime, _empty_memory())
        thread = store.create_thread(title="release planning", participants=ids)
        for aid in ids:
            store.append_message(thread.id, author_id=aid, role="agent", body=_CONV)
        cap = store.append_message(thread.id, author_id="captain", role="captain", body="status team?")
        replies = await thread_fanout.group_chat_fanout(runtime, thread.id, captain_body="status team?", captain_msg=cap)
        (row,) = await _independence_rows(root)
        seen[mode] = (len(replies), calls["n"], row[3], row[4], row[-2:])
    # Existing behaviour, not S3's contract: round 0's window ends before the Captain's message, so a converged history
    # silences a fresh Captain question that addresses no one (#2209, BF-1093). Repairing that defect fails the next
    # line on purpose: rewrite T25 in the same change.
    assert seen["shadow"][:2] == (0, 0), (
        "a fresh Captain question on a converged thread now gets replies: #2209 (BF-1093) is merged, so rewrite T25 "
        "with it"
    )
    assert seen["shadow"][2:] == (1, 4, (0, 0))
    assert seen["enforce"] == (2, 2, 1, 4, (0, 1))  # a dependent convergence: enforce lets the crew answer
```

### Trackers

**I-K1** `PROGRESS.md` (the title and the blank line under it; S4's entry, whose date the builder writes, is the first entry then, so it is not part of the anchor).

SEARCH:
```markdown
# ProbOS Progress

```
REPLACE:
```markdown
# ProbOS Progress

**AD-1428 S3 (YYYY-MM-DD), #2076 -- independent convergence: each converged reading of the group chat gate is assessed by rule over the evidence behind the messages it compared; shadow stores it, enforce keeps a dependent convergence going up to the existing round caps.**
- **Cause.** The AD-915 gate ends a group chat when recent replies overlap in words, whatever they rest on; #2076's plan makes S3 the independence check (candidates 2 and 4 combined).
- **Change.** New `cognitive/independent_convergence.py`: a reply's evidence is its context manifest's recalled episodes; an episode counts by AD-1427's rule with its Captain allowance off, so an episode with no source (#2072) or labelled as the Captain's words never counts; a convergence is independent when voices with their own counted evidence come from two departments; the model family is recorded and never counted. A third table in `deliberation_shadow.db`; `group_chat.independent_convergence` (`off` by default, `shadow`, `enforce`), which needs S1's store. Contract `prompts/ad-1428-s3-independent-convergence.md`.
- **The Captain sees.** Nothing while off. In shadow, one row per converged reading beside S1's rows, and the live event stream carries the AD-607 reports of each evidence read as frames, as every evidence read's reports are carried. In enforce, a chat whose convergence is not independent runs on to `max_agent_rounds` (or its other stops), and a new question on a thread whose last replies converged dependently is answered by members not addressed; after an independent convergence such a question still gets no reply unless it addresses someone, as today.
- **Not here.** Arming enforce (the Captain's decision 3, after the baseline and the shadow data), a per-reply model id, reading `episode:` citations in replies, telling the crew why a chat ran on.

```

**I-K2** `DECISIONS.md` (candidate `:11-12`; the header is the anchor for the same reason).

SEARCH:
```markdown
## Era V — Civilization (Phases 31-36)

```
REPLACE:
```markdown
## Era V — Civilization (Phases 31-36)

### AD-1428 S3 -- a group chat's convergence counts as independent only on counted evidence from two departments; enforce runs on to the existing caps (YYYY-MM-DD, #2076)
- **The rule.** At each converged reading of the AD-915 gate, a reply's evidence is the recalled episodes of its context manifest; an episode counts by AD-1427's rule with its Captain allowance off (the author's own, no message anchor, a counted source label), so an episode with no source never counts, and the Captain's words heard by several agents are no agent's own evidence. Independent: anchored voices from at least two departments. The model family is recorded and never counted, because no reply names its model. No model reads a reply.
- **Why.** Agreement among voices that share a thread is not corroboration; the plan rejected prompt text as the control. `compute_anchor_independence` is not used: its result for fewer than two episodes is #2207's subject, it counts unanchored episodes 60 s apart as independent, and it reads no source label.
- **Bounds.** Enforce changes only which members a round dispatches when the gate read converged; every cap of the fan-out stands. It runs only with a started S1 store; a fan-out with at least one converged reading attempts one recording batch after its rounds; a write the store does not complete loses that batch, not the chat.

```

The builder writes the merge date for `YYYY-MM-DD` in both.

## 8. Checks and mutation table

Checks (after sections 6 and 7 and the two regenerations):
- `d:/ProbOS/.venv/Scripts/python.exe scripts/check_config_profiles.py --check` (no census change: the setting is not a boolean);
- `d:/ProbOS/.venv/Scripts/python.exe -P scripts/check_config_facade.py` (green on the regenerated baseline);
- `d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check` (no new `srp-size`, `layer-import`, `db-connect` or `unowned-task` row);
- `git diff --check`.

Mutants (all **not executed**; the executed-oracle call runs them). 30 rows. A run the campaign stops at its own timeout is not a kill. Round 1 corrected two killer lists the reviewer disproved by execution or reading: M3-1 (both T5 cases survive it: T5 asserts counts, not independence) and M3-17 (T14 is shielded by I-R1's own off guard). Round 2 changes no killer: T27 documents the unchanged telemetry (it passes before and after round 1's repairs), and its one row, M3-11, mutates S3's own read, not a repair.

| Label | Block | Mutation | Killed by |
|---|---|---|---|
| M3-1 | I-M1 | `MIN_ANCHORED_DEPARTMENTS = 1` | T7 |
| M3-2 | I-M1 `independent` | `self.state == "measured" and` dropped | T7 (unread case) |
| M3-3 | I-M1 `continues_chat` | `self.mode == "enforce"` becomes `self.mode != "off"` | T7, T20 |
| M3-4 | I-M1 `manifest_episode_ids` | `type(episode_id) is str and` dropped | T1 (7 is returned) |
| M3-5 | I-M1 `model_diversity` | `or None in families` dropped | T2 |
| M3-6 | I-M1 `score_window` | the `episode_citation(...)` condition replaced by `True` | T4, T12 |
| M3-7 | I-M1 `score_window` | `or origin not in seen_origins` becomes `or True` | T6 |
| M3-8 | I-M1 `score_window` | `or episode_id in seen_episodes` dropped | T6 |
| M3-9 | I-M1 `score_window` | `anchored_departments` counts every author's department | T5 |
| M3-10 | I-M1 `assess` | `asked = ids` (no cap) | T8 |
| M3-11 | I-M1 `_lookup` | `for_evidence=True` dropped | T8, T27 (the enforced drop counts) |
| M3-12 | I-M1 `_lookup` | the `except` returns `{}, "measured"` | T9 |
| M3-13 | I-M1 `_lookup` | memory None returns `{}, "measured"` | T9 |
| M3-14 | I-M1 `assess` | the `except` re-raises | T10 |
| M3-15 | I-M1 builder | the `store is None` check removed | T13 |
| M3-16 | I-M1 builder `owner_ids` | returns `frozenset({agent_id})` only | T15 |
| M3-17 | I-M1 builder | `mode not in ASSESSING_MODES` check removed (the constructor raises for off) | T13 |
| M3-18 | I-F3 | `round0=before is not None` becomes `round0=False` | T25 |
| M3-19 | I-F3 | `speaking_order = _open_order` removed | T21, T25 |
| M3-20 | I-F4 | the task-room condition removed | T24 |
| M3-21 | I-F6 | the record call removed | T20, T21 |
| M3-22 | I-S7 | `{_INDEPENDENCE_SCHEMA}` dropped from `_WRITE_PROBE` | T17 |
| M3-23 | I-S8 | the prune statement removed | T16 |
| M3-24 | I-S8 | `or not readings` dropped | T18 |
| M3-25 | I-C1 | the default becomes `"shadow"` | T14 default case; I-X1's pop |
| M3-26 | I-X1 | the pop line removed | `tests/test_ad1152_agentic_correlation.py` (its digest observation) |
| M3-27 | I-M1 `score_window` | `captain_counts=False` becomes `captain_counts=True` | T26 (the three Captain cases) |
| M3-28 | I-M1 `manifest_episode_ids` | `or "unrecorded" in manifest` dropped | T1 (the stub with an entry) |
| M3-29 | I-M1 `manifest_episode_ids` | `or recall.get("ran") is not True` dropped | T1 (not run, and `ran` unset, with an entry) |
| M3-30 | I-S8 | the `executemany` becomes one `execute` per reading | T19 (the blocked call is never entered and the write returns True) |

Not mutated: I-R1's `!= "off"` condition (the builder returns None for off, so removing it is an equivalent mutant), the docstrings, I-D1, I-X2 and I-X3 (their own tests and the facade check are the arbiter), and I-F3's annotated `_open_order` assignment (round 1 deleted its dead initial value; restoring it is an equivalent mutant).

## 9. Phases (the orchestrator; checkpoint after each)

- **M1, the reading and its store** (I-M1, I-S1 to I-S8, I-R1, I-C1, I-D1, I-X1 to I-X3, the new test file, the two regenerations). Focused, at `-n 0`: the new file's T1 to T19, T26 and T27; `tests/test_ad607_memory_security.py`, `tests/test_bf984_recall_gate_coverage.py`, `tests/test_ad1427_s2b3_episode_citations.py` (the memory filter and the citation rule S3 reads, unchanged); `tests/test_ad1428_s1_deliberation_shadow.py`, `tests/test_ad1428_s3b_retraction_measure.py`, `tests/test_ad1428_s2_credit_census.py`, `tests/test_ad1270e1_config_facade.py`, `tests/test_ad1270e2c_experience_models.py`, `tests/test_ad1152_agentic_correlation.py`, `tests/test_ad1185_config_profiles.py`, `tests/test_bf1043_s2_episode_source_default.py`.
- **M2, the hook** (I-F1 to I-F6). Focused, at `-n 0`: the whole new file; `tests/test_ad1428_s1_deliberation_shadow.py`, `tests/test_ad915_turn_taking_facilitator.py`, `tests/test_ad935_group_reactivity.py`, `tests/test_ad961_cascade_extend.py`, `tests/test_ad963a_broadcast_terminator.py`, `tests/test_ad963b_broadcast_weight_tilt.py`, `tests/test_ad958_conversation_trust.py`, `tests/test_ad933_group_chat_escalation.py`, `tests/test_ad1378_s0_turn_provenance.py`, `tests/test_ad1343_stop_seam_inventory.py`, `tests/test_ad1346_admission_shadow_routing.py`, `tests/test_ad1428_s2_credit_census.py`.
- **Trackers** (I-K1, I-K2), then `gen_ad_ledger.py`.

Block count: 20 SEARCH and REPLACE blocks in source, documents and tests (8 store, 6 fan-out, 1 runtime, 1 config, 1 declaration, 3 tests), 2 tracker blocks, 2 new files (24 blocks).

## 10. Gate (main session only)

Its own gate after the #2076 batch and S4 have merged: `d:/ProbOS/.venv/Scripts/python.exe scripts/run_test_gate.py --label ad-1428-s3 --receipt logs/gates/ad-1428-s3.receipt.json`. It may ride one gate with S4 (label `ad-1428-s3-s4`, the cap is three coupled items) if both are READY before that gate starts; S4's blocks are applied first.

## 11. Review (one round, `git diff --cached`)

Brief: "Adds `group_chat.independent_convergence` (off by default; shadow; enforce). Verify: off, the runtime builds nothing, the fan-out passes None to every round and awaits nothing new; shadow and enforce build nothing without S1's store; at each converged reading of the gate in a fan-out that is not a task room, the assessor reads only the stored messages' context manifests and one `get_by_ids(..., for_evidence=True)` call, and counts an episode only through `episode_citation` with `captain_counts=False`, so a Captain-labelled episode never counts whatever `belief_revision.captain_counts_as_source` says; an episode with no source, and any entry of a stub or not-run manifest, never counts; the evidence read reports exactly what one evidence read reports (AD-607's events, published by the runtime's own tasks) and S3 starts no task; shadow changes no reply, speaker, turn, ending, trust value or credit; enforce changes only the speaking order of a round whose converged reading is not independent, to `facilitator.facilitate(signals, [])`, and every cap of the cascade loop still stops the chat; a fan-out with at least one converged reading writes its readings in one batch after the rounds (an unconverged fan-out writes nothing), under S1's writer lock and deadline, and a write the store does not complete loses those readings and nothing else; no credit method is called or named; the module docstring states every condition once and what the figures do not claim." Consumers: `group_chat_fanout`'s cascade loop (it must still stop at every cap), AD-955's room signals (they read the final order), S1's store readers (a file written before S3 must still open and read), the Captain reading `independence_shadow_event`, and the receivers of the evidence read's AD-607 events (section 3, "Tasks"; A8): the HXI live stream (`api.py:182`, `ws_event_stream.py`, `crew_session_live.py:347`) and the HXI store (`ui/src/hooks/useWebSocket.ts`, `ui/src/store/useStore.ts`), which must receive more frames of existing types and stay consistent, a burst taking the hub's resync; the grandfathered list and the unwired `/security memory` table are not readers of event data. Every census or absence claim cites the search that produced it (section 17)."

## 12. PR body paragraph

> **AD-1428 S3 (#2076): independent convergence.** A group chat ends when its recent replies overlap in words; this slice asks, at each converged reading of that gate, whether the agreement rests on independent evidence. A reply's evidence is the recalled episodes its context manifest records; an episode counts by AD-1427's rule with its Captain allowance off (the author's own, no message anchor, a counted source label), so an episode stored without a source (#2072) never counts, and neither does the Captain's word that several agents heard. A convergence is independent when voices with their own counted evidence come from at least two departments; the crew tiers' model family is recorded and never counted, because no reply names its model. No model reads a reply. `group_chat.independent_convergence` is `off` by default; `shadow` stores one row per converged reading in `deliberation_shadow.db`; `enforce`, which needs S1's store and which the Captain arms after the baseline, keeps a dependent convergence going up to the existing round caps. A fan-out with at least one converged reading attempts one recording batch after its rounds; a write the store does not complete loses that batch, not the chat. The lookup is an evidence read, so AD-607's anomaly reports come with it, as for every evidence read, and reach the HXI live stream as frames of existing types; no reply, ending, trust value or credit reads them. No credit call, no new store, and S3 starts no task. Refs #2076.

## 13. What this does not change

- `config/system.yaml`; `cognitive/chat_facilitator.py`, `retraction_rule.py`, `social_verification.py` (#2207 stays its own BF), `episodic.py`, `context_manifest.py`, `conversation_trust.py`; S1's measure, `append`, `record`, `start` and `read`; S3b's reading; S2's census table; S4's probe. No event type, API route, websocket shape, crew tool, prompt text, room signal, store file, profile row or `ui/` file. The live event stream carries more frames of existing types in shadow and enforce (section 3, "Tasks"); its frame shape and bounds are unchanged. The four other evidence readers (A9) are unchanged.
- **Files shared with the #2076 batch:** `cognitive/deliberation_shadow_store.py` (I-S1 to I-S8 are written against its candidate text, S1 and S3b both); `routers/thread_fanout.py` (I-F6 sits on S1's and S3b's hook lines; I-F1 to I-F5 on base lines the batch does not touch); `runtime.py` (S1's and S3b's edit of the store build, candidate `:3153-3165`, is not touched: I-R1 is a separate hunk at `:3592-3596`); `config_models/experience.py` (I-C1 anchors on S1's two fields); `storage_declarations.py` (I-D1 anchors on S3b's text); `test_ad1152_agentic_correlation.py`, `test_ad1270e2c_experience_models.py` and `test_ad1270e1_config_facade.py` (S1's lines); the two regenerated documents; `PROGRESS.md`, `DECISIONS.md`.
- **Files shared with S4:** `runtime.py` (S4's Q-R1 at candidate `:3277-3284`, I-R1 at `:3592-3596`: separate hunks); `test_ad1152_agentic_correlation.py` (S4's Q-X2 at #1929's qualification pops, I-X1 after S1's group chat pops: separate hunks); `test_ad1270e1_config_facade.py` (the same count line: I-X3 below); the two regenerated documents (regenerated on the stacked tree, never hand-merged); `PROGRESS.md` and `DECISIONS.md` (top insertions above S4's). S4 edits `config.py` and `config-profiles.yaml`, which S3 does not touch.
- **Files shared with #1929 (PR #2206):** `test_ad1152_agentic_correlation.py` (qualification pops: a separate hunk), `test_ad1270e1_config_facade.py` (the count line), the two regenerated documents, `PROGRESS.md`, `DECISIONS.md`.
- **I-X3: the re-anchor rule.** #1929, S1 and S4 all change the count line before S3, so its SEARCH is S4's expected text (1923 -> 1924, S4 section 13). If the stacked main holds another value M, hard stop, and the Architect re-anchors: keep the lines above, add `# AD-1428 S3 (#2076) adds GroupChatConfig.independent_convergence (M -> M+1).` above the assert, and set the assert to M+1 with the comment `# AD-1428 S3 (#2076): M -> M+1; AD-1206 intentionally adds github_repository.`. The facade test and `check_config_facade.py` are the arbiter.
- **I-K1, I-K2.** Their anchors are the file title and the era header, so they apply whatever the first entry is.
- **Stacking.** Apply after the batch and S4 merge, S4's blocks first if they ride one gate. Every SEARCH except I-X3 sits on text S4 does not change; a SEARCH that fails is a hard stop and the Architect re-anchors that block.

## 14. Tracking

PROGRESS.md and DECISIONS.md (I-K1, I-K2); `ad-ledger-snapshot.json` and `open-ads-report.md` regenerated. No roadmap row (no BF).

## 15. Acceptance criteria

- [ ] S3-T1 to T27 pass at `-n 0` (49 collected); the section 9 neighbours pass, S2's census cases among them; M3-1 to M3-30 are killed.
- [ ] Off: nothing built (T13, T14), no assessor passed to any round and no row (T23); the default is `off` (T14, I-X1); no `config/system.yaml` change.
- [ ] Shadow: the replies, the dispatch count and the trust events (AD-958 off) are those of off, and one row per converged reading is stored (T20); credit is shown unchanged by the census (no credit method), not by T20.
- [ ] Enforce: a dependent convergence runs one more round in the S1 cascade and the round cap stops it (T21); an independent one ends as today (T22); round 0 on a dependently converged thread is answered (T25); a task room is never assessed (T24).
- [ ] An episode with no source never counts, through the real memory (T12) and by rule (T4); a Captain-labelled one never counts with the allowance on (T26); a stub or not-run manifest names no evidence (T1).
- [ ] The evidence read reports what one evidence read reports and honours an enforced drop (T27, which documents the unchanged telemetry, not a repair); no credit method called or named; S3 creates no task (T27); no model call in the reading.
- [ ] Every census and absence claim (section 3 "Tasks", A8, A9) matches the search section 17 shows.
- [ ] Section 8 checks green.
- [ ] No added prose line holds the three banned stems; tracker and commit text hold none of `gen_ad_ledger.py`'s status words.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 16. Verified Against Codebase (2026-12-20)

Read in `G:\tmp\arch-oracle-2076b` (the batch candidate):

```
src/probos/routers/thread_fanout.py:44              from probos.cognitive.context_manifest import context_manifest_metadata
src/probos/routers/thread_fanout.py:75-76           _CONVERGENCE_WINDOW = 12
src/probos/routers/thread_fanout.py:227-309         _assemble_speaker_signals; department via ontology.get_agent_department(agent_type) :291-296
src/probos/routers/thread_fanout.py:545-584         _fan_one_round signature (captain_turn last, :565) and docstring (I-F1, I-F2 SEARCH)
src/probos/routers/thread_fanout.py:585-587         candidate_pool; empty pool returns []
src/probos/routers/thread_fanout.py:591             prior = store.list_messages(thread_id, limit=1000, before=before)
src/probos/routers/thread_fanout.py:598-621         facilitation try/except (I-F3 SEARCH)
src/probos/routers/thread_fanout.py:623-650         AD-955 room signals read speaking_order
src/probos/routers/thread_fanout.py:819-820         IntentMessage(intent="direct_message", ...)
src/probos/routers/thread_fanout.py:1036-1043       metadata.update(context_manifest_metadata(result)); store.append_message(..., metadata=metadata)
src/probos/routers/thread_fanout.py:1109, :1195-1199  AD-933a: one episode per reply, source "group_chat_fanout", channel "chat"
src/probos/routers/thread_fanout.py:1588            thread = store.get_thread(thread_id)
src/probos/routers/thread_fanout.py:1692-1710       round 0 call, before=captain_msg.created_at (I-F4 SEARCH)
src/probos/routers/thread_fanout.py:1728-1735       agent_reactivity_enabled; max_agent_rounds; max_address_extensions
src/probos/routers/thread_fanout.py:1771-1853       cascade loop: :1773-1774, :1801-1804, :1815-1822, :1840-1847
src/probos/routers/thread_fanout.py:1836-1843       cascade call and its except (I-F5 SEARCH)
src/probos/routers/thread_fanout.py:1854-1869       AD-958 call; S1 and S3b hook (I-F6 SEARCH)
src/probos/cognitive/chat_facilitator.py:112-115    FacilitationResult(speaking_order, converged, scores)
src/probos/cognitive/chat_facilitator.py:196-224    ChatFacilitator.__init__; _conv_min_messages = max(1, ...) :216
src/probos/cognitive/chat_facilitator.py:338-357    is_converged; :345-347 fewer than min_messages -> False
src/probos/cognitive/chat_facilitator.py:359-376    facilitate: converged -> mentioned only (:370-372); else mentioned + capped others (:373-376)
src/probos/cognitive/context_manifest.py:1-24, :41  module docstring; CONTEXT_MANIFEST_METADATA_KEY = "context_manifest"
src/probos/cognitive/context_manifest.py:52         MAX_EPISODES = 32
src/probos/cognitive/context_manifest.py:165-180    RecallRecord.to_wire: recall {"ran", ..., "episodes", ...}
src/probos/cognitive/context_manifest.py:211-224    note_episodes: {"id", "source"} per episode
src/probos/cognitive/context_manifest.py:322-359    storable (stub {"v", "path", "unrecorded"})
src/probos/cognitive/context_manifest.py:378-395    build_manifest: recall {"ran": False} when recall did not run
src/probos/cognitive/context_manifest.py:434-454    context_manifest_metadata
src/probos/cognitive/cognitive_agent.py:4727-4734, :4742-4744   record_manifest; direct_message with is_group_chat
src/probos/cognitive/cognitive_agent.py:12572       context_manifest.note_episodes(observation, episodes)
src/probos/cognitive/retraction_rule.py:18-25       "An episode" rule; :75-85 citable episodes and citations_shown
src/probos/cognitive/retraction_rule.py:307-323     _episode_reason (unknown -> NO_SOURCE_RECORDED)
src/probos/cognitive/retraction_rule.py:337-351     episode_citation(episode, own_ids, *, captain_counts) -> "" or "episode:<id>"
src/probos/cognitive/retraction_rule.py:397-406     RetractionRule._fetch_episodes: get_by_ids(..., for_evidence=True)
src/probos/cognitive/social_verification.py:76-93   _owner_keys (BF-963): the author id and the sovereign id its slot maps to
src/probos/cognitive/social_verification.py:107-167 _same_thread; _are_independently_anchored; _time_separated (:149-151); _pair_independent (:154-167)
src/probos/cognitive/social_verification.py:206-251 compute_anchor_independence; :224-225 the fewer-than-two case (#2207's subject)
src/probos/cognitive/episodic.py:482-493           the slot id to sovereign id lookup (slot_id, identity_registry); the slot id when no registry or no mapping
src/probos/cognitive/episodic.py:2443-2472         get_by_ids(episode_ids, *, for_evidence=False); synchronous collection.get; failure -> []
src/probos/cognitive/verifier_independence.py:91-113  VerifierJudgePolicy; from_cognitive -> crew_models over TEXT_TIERS
src/probos/cognitive/model_registry.py:107-118, :129-143  _FAMILY_MARKERS; model_family
src/probos/cognitive/deliberation_shadow_store.py:1-41, :58-60, :67-72, :81-148, :237-263, :383-443, :446-469   the store (I-S1 to I-S8 SEARCH)
src/probos/cognitive/storage_declarations.py:367-393   the declaration (I-D1 SEARCH)
src/probos/config_models/experience.py:13, :595-603   Literal import; S1's fields (I-C1 SEARCH)
src/probos/config_models/knowledge.py:459-468       retraction_rule: Literal["off", "shadow", "enforce"]
src/probos/config.py:628, :3935, :3962, :3985       tier_config; SystemConfig.cognitive, belief_revision, group_chat
src/probos/runtime.py:2660-2669                     registry.get; _get_agent_department (pool group, not the ontology)
src/probos/runtime.py:3153-3165                     S1's store build
src/probos/runtime.py:3592-3596                     self.ontology = comm.ontology (I-R1 SEARCH)
src/probos/types.py:78-104                          IntentResult; metadata :104
src/probos/types.py:528-584                         AnchorFrame; source_origin_id :582
src/probos/threads/__init__.py:200-207              ChatThreadMessage(author_id, role, ..., metadata)
src/probos/protocols.py:325-356                     DatabaseConnection: execute, executemany, executescript, commit, and the release method
scripts/check_config_profiles.py:148-166            default_false_flags walks bool annotations
docs/development/config-profiles.yaml:769, :778-790 retraction_rule only in evidence text; S1's flag row
tests/test_ad1428_s1_deliberation_shadow.py:440-454, :459-542   boot test pattern; _FakeAgent, _FakeRegistry, _FakeCallsigns, _seq_clock, _cascade_gc, _env, _run
tests/test_ad1428_s3b_retraction_measure.py:264-298   S3b-T10 and T14 (the migration pattern)
tests/test_ad1152_agentic_correlation.py:405-409    S1's pops (I-X1 SEARCH)
tests/test_ad1270e2c_experience_models.py:167-169   S1's fields (I-X2 SEARCH)
tests/test_ad1270e1_config_facade.py:1603-1604      S1's count line (S4's Q-X1 changes it; I-X3)
tests/test_ad1378_s0_turn_provenance.py:339-354     two _fan_one_round callers; captain_turn default
tests/test_bf1043_s2_episode_source_default.py:59-79  real EpisodicMemory helpers (pattern for T12, T22)
PROGRESS.md:1; DECISIONS.md:11                      the title; the era header
```

Read in git: `git show --stat 88e0deaa` and `git diff 88e0deaa^1 88e0deaa -- src/probos/types.py src/probos/cognitive/episodic.py` (#2072 slice 2: `normalize_episode_source`, `MemorySource.UNKNOWN`, store and readback). Read in this worktree: `scripts/gen_ad_ledger.py:126-132`; `prompts/ad-1428-s4-hidden-profile-probe.md` sections 1, 4, 7 (Q-K1, Q-K2), 13 and 16.

Round 1 repairs, read in `G:\tmp\bld-2076s3b` (the S3 candidate over S4's repaired tree; not executed: no python ran in this call), plus the review report and `prompts/bf-1092-no-evidence-is-not-independence.md` (its summary line and decision 2 heading):

```
src/probos/cognitive/retraction_rule.py:18-25      "An episode": Captain-labelled counts while captain_counts is true
src/probos/cognitive/retraction_rule.py:127-132    _COUNTED_LABELS; _CAPTAIN_CHANNELS {"dm","feedback"}; _MESSAGE_CHANNELS {"dm","ward_room","chat"}
src/probos/cognitive/retraction_rule.py:307-323    _episode_reason: Captain check :314-315 before the message check :316-317 and the label :318-323
src/probos/cognitive/retraction_rule.py:337-351    episode_citation; :402 RetractionRule reads get_by_ids(..., for_evidence=True)
src/probos/config_models/knowledge.py:426, :469-477  BeliefRevisionConfig; captain_counts_as_source default False
src/probos/config.py:110, :3971                     BeliefRevisionConfig imported; SystemConfig.belief_revision
src/probos/cognitive/episodic.py:1530-1544          set_security_config; set_security_event_emitter
src/probos/cognitive/episodic.py:1550-1566          _emit_security_event (swallows an emitter failure)
src/probos/cognitive/episodic.py:1568-1624          _security_anomaly_drop: events :1595, :1606, :1614; enforce_provenance :1610-1611; enforce_recall :1619-1620
src/probos/cognitive/episodic.py:1626-1649          _drop_security_anomalies (no config: unchanged; no dedup)
src/probos/cognitive/episodic.py:2443-2495          get_by_ids; for_evidence applies AD-1293's and AD-607's filters :2491-2495
src/probos/cognitive/episodic.py:2254-2263          store() writes stored_at and correlation_verdict
src/probos/cycle_trace.py:225-239                   judge_correlation_id: no registry -> "unchecked"
src/probos/cognitive/memory_security.py:106-144     configured_correlation_cutoff; validate_provenance (a direct episode after the cutoff whose verdict is not the matched one -> gap)
src/probos/cognitive/memory_security.py:220-258     validate_recall_result
src/probos/config_models/crew.py:150-172           MemorySecurityConfig: enforce_recall, enforce_provenance, correlation_cutoff
src/probos/startup/cognitive_services.py:93         episodic_memory.set_security_event_emitter(emit_event_fn)
src/probos/runtime.py:1997-2017                     emit: durable router offer; NATS publish task kept in _nats_publish_tasks :2012-2014
src/probos/event_persistence.py:299-303             the three memory events in GRANDFATHERED (round 2: no declared class, no events.db row; A8)
src/probos/experience/commands/commands_status.py:240-263  /security memory table reads runtime.memory_security_registry
src/probos/cognitive/context_manifest.py:155-180, :211-224, :352-358  to_wire recall "ran": True; note_episodes {"id","source"}; stub "unrecorded"
src/probos/cognitive/deliberation_shadow_store.py:227-246  _release (the release method); _open (connect, then PRAGMA busy_timeout through execute)
src/probos/cognitive/chat_facilitator.py:359-376    facilitate: converged -> mentioned only :371-372
src/probos/routers/thread_fanout.py:597, :608-643  prior before=before; S3's hook (_open_order :609, :627, :643 before this repair)
src/probos/routers/thread_fanout.py:1730, :1798-1804  round 0 before=captain_msg.created_at; an empty round 0 breaks the cascade
src/probos/routers/thread_fanout.py:1878-1879, :1886, :1894-1904  empty round stops; AD-958 credit; S1, S3b and S3 writes
src/probos/routers/threads.py:457-458, :573, :594   POST /{thread_id}/messages append_message -> group_chat_fanout
scripts/gen_ad_ledger.py:126-132                    status words (retired, superseded, deferred, shipped, open)
```

Round 2 repairs, read in `G:\tmp\bld-2076s3c` (the S3 round 2 candidate, staged tree `9eb5ebb4`; not executed: the bridge denies python and this call ran no pytest), plus the round 2 review report and `gh issue view 2209`:

```
src/probos/api.py:173-185                           WSEventStreamHub; register_live_event_listener(event_listener) with no event_types
src/probos/runtime.py:1780-1787                     register_live_event_listener(fn, event_types=None): no filter when None
src/probos/runtime.py:1972-2017                     _emit_event: durable router offer :1997-1999; NATS publish task :2012-2014; local :2017
src/probos/runtime.py:2019-2058                     _emit_event_local: _event_listeners (filtered) then every open live token :2041-2052
src/probos/startup/nats.py:58-63                    SYSTEM_EVENTS stream on system.events.>, max_msgs 50000, max_age 3600
src/probos/ws_event_stream.py:26-30                 MAX_CLIENTS 16, MAX_CLIENT_FRAMES 32, MAX_CLIENT_BYTES 2 MiB, MAX_INGRESS_ITEMS 256, 8 MiB
src/probos/ws_event_stream.py:321-325, :444-461     _frame_fits; ingress overflow -> one global resync
src/probos/ws_event_stream.py:464-542               _prepare_ingress: any bounded type accepted
src/probos/ws_event_stream.py:568-591, :605-638     projector route; publish -> _publish_delta finalizes one frame for every client
src/probos/ws_event_stream.py:671-690               _enqueue_delta: overflow discards pending deltas and queues a resync; disconnect 1013 if one is pending
src/probos/crew_session_live.py:278-292, :347       route_event: work-item types handled; any other type -> "publish"
ui/src/hooks/useWebSocket.ts:38-43                  onmessage -> handleEvent
ui/src/store/useStore.ts:3317-3379                  handleEvent: sequence checks and liveSequence advance for any delta type
src/probos/event_persistence.py:1-13, :119, :299-303, :469-479  GRANDFATHERED (no declared class); persistence_of None; is_routed False
src/probos/experience/commands/commands_status.py:240-263  /security memory: registry None -> "not available"
src/probos/cognitive/episodic.py:1568-1624          _security_anomaly_drop: up to three events per episode :1595, :1606, :1614
src/probos/cognitive/episodic.py:1626-1649          _drop_security_anomalies: the shared filter of the recall reads and get_by_ids(for_evidence=True) :1633-1642
src/probos/routers/thread_fanout.py:1901-1904       S3's end hook: records only when _independence_readings is non-empty
src/probos/cognitive/retraction_rule.py:397-402     _fetch_episodes: get_by_ids(list(dict.fromkeys(ids)), for_evidence=True)
src/probos/cognitive/procedure_challenger.py:609-624, :626-628  _contexts for_evidence=True; _source_episodes unfiltered
src/probos/cognitive/diagnostic_context.py:306-316  AD-1293: trace exemplars get_by_ids(..., for_evidence=True), multi-line
src/probos/proactive.py:2270-2288                   AD-1293: procedure exemplars get_by_ids(trace_exemplars[:3], for_evidence=True), multi-line
src/probos/knowledge/continuous_promotion.py:49-53  cited_live: get_by_ids(list(ids)) unfiltered
src/probos/knowledge/erasure.py:593-594             get_by_ids([episode_id]) unfiltered
src/probos/cognitive/episodic.py:2540, :3732, :4218  get_by_ids unfiltered (contradiction link; sparse-id hydration)
```

## 17. Absence Verified (2026-12-20)

```
A1 CLAIM: no symbol of S3 exists yet
   RUN:   Grep "independent_convergence|IndependentConvergence|independence_shadow_event|IndependenceReading" in the candidate (prompts excluded)
   FOUND: tests/test_ad583_wrong_convergence.py:112, :299, :364 (test function names only)
   HOLDS: yes. A first name, "convergence_independence", was dropped: it collides by grep with AD-583's
          records.convergence_independence_threshold (config_models/knowledge.py:349) and convergence_independence_score.
A2 CLAIM: no chat reply records a cited episode or the model that wrote it
   RUN:   Grep "episode_citation|EPISODE_CITATION_KEY|answered_model|answered_tier" in routers/thread_fanout.py,
          cognitive/context_manifest.py, threads/*.py
   FOUND: 0
   HOLDS: yes; the manifest's recalled episodes are the evidence a stored reply carries
A3 CLAIM: S3 does not call compute_anchor_independence
   RUN:   Grep "compute_anchor_independence\(" in src
   FOUND: behavioral_metrics.py:642, ward_room/thread_echo.py:151, records_store.py:1496, dreaming.py:1298,
          social_verification.py:421, :673 (and the definition :206)
   HOLDS: yes; I-M1 imports episode_citation, not it
A4 CLAIM: a Literal mode field is outside the AD-1185 census and has no profile row
   RUN:   Read scripts/check_config_profiles.py:148-166; Grep "retraction_rule" docs/development/config-profiles.yaml
   FOUND: the census walks bool annotations; retraction_rule appears once, at :769, in another row's evidence text
   HOLDS: yes
A5 CLAIM: no test pins the facilitation lines I-F3 changes by their source text
   RUN:   Grep "recent_agent_msgs|_CONVERGENCE_WINDOW:\]|speaking_order = result|def _fan_one_round" in tests
   FOUND: 0
   HOLDS: yes; tests that wrap _fan_one_round pass **kwargs through (test_ad1428_s1_deliberation_shadow.py:606-612,
          test_ad933_group_chat_escalation.py:688-694)
A6 CLAIM: group_chat_fanout has no path for a round 0 that returns no reply
   RUN:   Grep "not round0|len\(round0\)|round0 ==|if round0" in routers/thread_fanout.py
   FOUND: 0
   HOLDS: yes; T25's premise line executes it (section 20, item 1)
A7 CLAIM: EpisodicMemory has no evidence read that applies AD-607's verdict without reporting
   RUN:   Grep "emit: bool|emit_events|report_anomalies|silent" in cognitive/episodic.py (G:\tmp\bld-2076s3b)
   FOUND: 11 lines (:99, :2223, :2376, :2417, :2451, :2700, :3019, :3128, :4044, :4223, :4766), every one prose
   HOLDS: yes; no such parameter or method exists (round 1 decisions, option B)
A8 CLAIM (round 2, corrected): the three AD-607 memory events reach one live consumer (the HXI stream), one
          grandfathered list entry and one unwired status table; no reply, speaker, turn, ending, trust value or credit
          reads them
   RUN:   (a) Grep "memory_recall_anomaly|memory_provenance_gap|memory_anchor_mismatch|MEMORY_RECALL_ANOMALY|
          MEMORY_PROVENANCE_GAP|MEMORY_ANCHOR_MISMATCH" over src/** and ui/src/** (G:\tmp\bld-2076s3c);
          (b) Grep "add_event_listener\(" with 3 lines after, src/probos (the filtered listener list);
          (c) Grep "register_live_event_listener\(" with 3 lines after, src/probos (the unfiltered kind);
          (d) Grep "system\.events\.(>|\*)" in src/probos (NATS subscribers of every event)
   FOUND: (a) event_registry/channels_memory.py:36-38 (declared), event_persistence.py:299, :302, :303 (GRANDFATHERED),
          commands_status.py:250-252 (the table's labels), episodic.py:1595, :1606, :1614 (emitters); no ui/src line.
          (b) dreaming.py:303, :315; finalize.py:1419, :4324, :4326, :4500, :5267, :5916, :6585: every one passes
          event_types, none of them these three. (c) api.py:182, with no event_types: the HXI hub. (d) runtime.py:1821,
          :1934, :1947 (the live and the listener subscriptions, filtered per token), startup/nats.py:60 (the stream).
   HOLDS: yes, as corrected. Limits: a reader by a computed type string, or one outside src/ and ui/src/, is not
          found; the round 1 claim (no live consumer) was wrong because it searched names, and the HXI hub reads every
          event without naming any. The round 2 reviewer executed the stream: one assessment 2 + 2 events, three
          evidence reads 12 finalized deltas.
A9 CLAIM (round 2, corrected): five call sites read episodes by id for evidence; S3 adds one of them and no new kind
   RUN:   Grep "get_by_ids" (a substring, so the attribute name matches on whatever line a multi-line call puts it)
          over src/probos; then Grep "get_by_[\"'(\s]|_by_ids\b" for a name passed as a string or another *_by_ids
          method; then Read each call's arguments
   FOUND: 11 call sites. for_evidence=True (5): independent_convergence.py:280 (S3), retraction_rule.py:402
          (AD-1427), procedure_challenger.py:614 (AD-1326, dream cycle), diagnostic_context.py:311-313 (AD-661 and
          AD-1293, multi-line), proactive.py:2284-2287 (AD-1293 exemplars of the proactive cycle, multi-line).
          Unfiltered, so no AD-607 report (6): episodic.py:2540, :3732, :4218, procedure_challenger.py:628,
          continuous_promotion.py:52, erasure.py:594 (behind hasattr :593). Aliases: none (the second search finds
          only evict_by_ids and evolution_store's _read_rows_by_ids). The protocol stub procedure_challenger.py:92
          and docstrings are not calls.
   HOLDS: yes, as corrected. Limits: a name composed at run time, or a call through a wrapper's own name, is found
          only at the wrapper's get_by_ids line (each wrapper above was read). The round 1 regex
          get_by_ids\([^)]*for_evidence=True stopped at the first ")" or line end, so it missed every multi-line call
          and retraction_rule.py:402 (whose dict.fromkeys(ids) ends a parenthesis first). The ordinary recall reads
          apply the same filter and report the same events (episodic.py:1633-1642), so S3 adds reads, not a new kind.
A10 CLAIM: _open_order is read only after the window is set
   RUN:   Grep "_open_order|_converged_window" in routers/thread_fanout.py (G:\tmp\bld-2076s3b)
   FOUND: :608 window None; :609 dead initial value; :627 assignment, :628 window set; :638 window check; :643 read
   HOLDS: yes; round 1 deletes :609 and annotates :627
```

## 18. Prior Art and Blind Spots (date used: 2026-12-20)

- **Internal.** `docs/research/crew-belief-consistency.md:200` ("agents on the same model with the same context are not independent witnesses"), `:344` (a different model family once crew run mixed models), `:357` ("The goal is *independent evidence*, not disagreement for its own sake"): **absorbed** as the rule's unit (evidence, not dissent) and as the reason enforce adds no prompt asking for disagreement. `docs/research/diversity-scaling-absorption.md:27` (two families can share blind spots): **absorbed** as the reason model family never counts alone. `docs/research/communication-discipline-skill-research.md:243` (Delphi): considered; round 0 is already blind (#2076 design comment, candidate 1).
- **External** (two searches, no fetch; summaries only). Kim, Garg, Peng and Garg, "Correlated Errors in Large Language Models" ([ICML 2025, PMLR v267](https://proceedings.mlr.press/v267/kim25e.html); [arXiv 2506.07962](https://arxiv.org/html/2506.07962v1)): models of one provider or architecture agree on wrong answers far more than chance, and accurate models correlate even across providers. **Absorbed:** the model signal is recorded and never counts toward independence. Work on consensus stopping in multi-agent debate (e.g. [arXiv 2604.07667](https://arxiv.org/pdf/2604.07667), [arXiv 2510.12697](https://arxiv.org/html/2510.12697v1), from the search summary only): unanimous agreement alone is a weak stop signal, and stronger designs pair it with a check of support plus a hard round cap. **Absorbed:** S3 is that check, by rule, and keeps the existing caps. **Considered, not in S3:** sequential statistical stopping rules (an SPRT over rounds), which need a per-round score this slice does not have.
- **Reference projects.** The overdue-row review was recorded today by S1 section 18, so none is repeated. **For the register (the orchestrator adds it; this call writes only the contract):** a row "Correlated Errors in LLMs (arXiv 2506.07962) | 2026-12-20 | absorption | AD-1428 S3 contract section 18".
- **Blind spots named.** Round 0 on a converged thread (#2209, section 20, item 1); the evidence read's reports reach every connected HXI client as frames, and a burst past the hub's bounds takes its resync (section 3, "Tasks"; round 2); enforce with AD-958 armed credits a longer chat (section 3); the manifest is what a reply was given, not what it used; a ChromaDB failure reads as not found; a crew whose recall rarely surfaces direct episodes will read nearly every convergence as dependent, so enforce would run most chats to the cap (the shadow data measures exactly that before arming); departments come from the ontology, so a room of one department can never be independent, by design.

## 19. Executed-oracle plan (the later call)

On the stacked main (after the batch and S4): re-anchor I-X3 by section 13's rule if needed; apply sections 6 and 7 and the regenerations; run the section 9 focused sets at `-n 0`, recording each file's result, the premise lines of T20, T25, T26 and T27 first; run the section 8 checks; run M3-1 to M3-30 one at a time against the overlay (each restored before the next), recording killed or survived (a run the campaign stops at its own timeout is not completed); record the base tree and the sha256 of each changed file as the campaign of record, and which mutants to rerun if a file differs.

## 20. Inconsistencies found (not edited here)

1. **A fresh Captain question on a converged thread (review finding 6; #2209, BF-1093, not repaired in S3).** P2, ordinary reach, existing (not S3's). Production caller: `routers/threads.py` `append_message` (`POST /api/threads/{thread_id}/messages`, `:457-458`), which runs `group_chat_fanout` (`:573`, `:594`). Round 0 reads the messages before the Captain's (`thread_fanout.py:1730`, `:597`), so the Captain's new message is not in the gate's window; a converged window dispatches only addressed members (`chat_facilitator.py:371-372`); an empty round 0 breaks the cascade (`thread_fanout.py:1802-1804`). So the question gets no reply unless it addresses someone. Evidence: T25's first assertion executes it in shadow (no reply, no dispatch); the reviewer reproduced it on the extracted production gate and cascade. S3 enforce changes it only for a dependent convergence. Smallest repair: a fresh Captain turn (round 0 with `captain_turn` true) is facilitated as a room that has not converged, keeping the per-turn cap and every round cap; agent-opened fan-outs keep the gate. That repair must rewrite T25: its first assertion fails by design (its message names #2209), and round 0 then reads not converged, so T25's rows and its enforce line change with it. Filed as #2209 (BF-1093, 2026-12-20 22:07Z consult); its body states the same mechanism and repair.
2. **#2207's second path.** Beside the fewer-than-two case, `_pair_independent` counts two episodes without anchors more than 60 s apart as independent (`social_verification.py:149-151`, `:154-167`): "no evidence" reads independent there too. Recorded on #2207 (comment `7891369860`). The round 1 reviewer confirmed it by reading (its citations: `social_verification.py:149-167`, `:224-251`; production callers `behavioral_metrics.py:642`, `ward_room/thread_echo.py:151`) as P2, ordinary, existing behaviour; the orchestrator adds that confirmation there. No S3 edit.
3. **The plan's word "cite".** The slice line says "the evidence the converging replies cite"; a chat reply cites nothing by rule (S3b section 20; A2). S3 reads the manifest's recalled episodes and states the difference once, in the module docstring.
4. **S3b's hard stop of 7 direct methods** on `DeliberationShadowStore` was S3b's build bound; S3 sets 8 (still below the repository's trigger of 15).
5. **S4 and #1929.** S4 changes files S3 also touches (section 13: `runtime.py`, `test_ad1152_agentic_correlation.py`, `test_ad1270e1_config_facade.py`, the regenerated documents, the trackers). What holds is hunk preservation, not file absence: every S3 hunk sits on text S4 leaves as it was, except I-X3, which is written on S4's count line (1924 -> 1925 on S4's repaired tree). The round 1 review verified that preservation on S4's round 1 tree; the orchestrator re-checks every S3 block on S4's repaired tree.
6. **Round 1 test notes kept for the record (not findings).** T20 compares trust events with AD-958 off, so it does not show credit unchanged; the census does (section 15). T16 does not by itself assert one transaction or the writer lock's serialisation; the reviewer's probes covered both. Findings 7, 8 and 9 (stub and not-run manifests with entries; T19's double; T11's task API) were taken into round 1: each is text in a block the round rewrites and adds no edge.
7. **Round 2 notes (not edited).** (a) The round 2 reviewer's five `get_by_ids` callers are the evidence reads; six unfiltered call sites also exist (A9) and report nothing. (b) #2209's body cites main's lines (`thread_fanout.py:1702`, `:1772-1774`); this contract cites the candidate's (`:1730`, `:1802-1804`): two trees, one mechanism. (c) I-F's comment "stored once after the rounds" is read with its block's "none in a task room or while off" and the hook's non-empty test; no code text changes in round 2. (d) The class of S3's round 1 and 2 claim findings (three census or absence claims stronger than their search): A8 and A9 now state each search, its kind (name, substring, call shape) and its limits.

## Sweep: every sentence that describes behaviour

| Where | Sentence class | Checked against |
|---|---|---|
| module docstring | modes (the attempted record and its limit), window, evidence (stub and not-run markers), counting (the Captain allowance off), the evidence read, signals, states, row, limits (their one home) | I-M1 code; T1 to T15, T20 to T27; round 1 re-read every sentence of it |
| round 2 restatements | a fan-out with at least one converged reading attempts one recording batch (section 1, section 3, module docstring, I-K2, sections 11, 12); the three kinds of event receiver and the re-derived allowance (section 3, round 1 option A, round 2 decisions, sections 11 to 13, 18, I-K1, PR); the evidence-read census (A9, section 13); #2209 (section 3, T25, sections 18, 20); T27 is not a repair test (T27, sections 8, 15) | section 16 (round 2 list); section 17, A8, A9; `gh issue view 2209` |
| round 1 restatements | the record is attempted, not guaranteed (header, section 3, I-K2, sections 11, 12); the Captain allowance off (sections 3, 11, 12, I-K1, I-K2); the fresh-question qualification (section 3, I-K1, section 15); the evidence read's events and tasks (header, section 3, sections 11, 12, 15, checklist); #2207 without a quoted return value (sections 2, 3, I-K2, 20) | the module docstring; T19, T25 to T27; section 17, A7 to A10 |
| store docstrings (I-S1 to I-S3, I-S7, I-S8) | the table, the lock, the transaction, the deadline, the migration | I-S5 to I-S8 code; T16 to T19 |
| fan-out comments and docstring (I-F2 to I-F6) | off adds no await; task room; enforce replaces the order; one write | I-F3 to I-F6 code; T20 to T25 |
| runtime and config comments, declaration | off builds nothing; needs S1's store; the Captain arms enforce | I-R1, I-M1 builder; T13, T14 |
| header, sections 1, 3, 11 to 13, 15 | modes, bounds, shared files, acceptance | the blocks above; section 16 |
| trackers | what changed, what the Captain sees, what is not here | sections 3 and 6 |

## Engineering principles checklist

| Principle | How S3 meets it |
|---|---|
| Single responsibility | the module reads and scores; the store writes; the fan-out decides the order; the facilitator is unchanged |
| Extend through public APIs | `episode_citation`, `get_by_ids`, `model_family`, `VerifierJudgePolicy.crew_models`, episodic's slot-to-sovereign lookup, the store's new method; no private attribute of another object |
| Constructor injection | `IndependentConvergence(store=..., episodic_memory=..., department_of=..., owner_ids=...)`; tests inject fakes instead of patching |
| Law of Demeter | the fan-out calls `assess` and `record` on the assessor; the assessor calls its store |
| DRY | AD-1427's episode rule, AD-1357's manifest, AD-1327's family rule, S1's store and lock; the order for a room not converged is the facilitator's own |
| Exceptions | log-and-degrade: an assessment or write failure reads unread or returns False, logged; a cancellation propagates |
| Config | one Pydantic Literal with a default; ProbOS boots with zero config; off is the base |
| Async | awaited in the fan-out; S3 creates no task (T27); the memory layer's AD-607 events are published by the runtime's kept tasks, as every event is |
| Cloud-ready storage | the store's `ConnectionFactory`; no direct connect |
| Tests | happy path, error and empty cases; tests that cross the seam from the reply's result through the stored message to the reading and the row (T20 to T22), and from a stored episode with no source to the count (T12), and through the real memory security filter (T27) |
