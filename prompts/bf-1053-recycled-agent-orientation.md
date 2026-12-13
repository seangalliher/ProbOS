# BF-1053: a recycled crew agent reads a recycle record, not a stasis record -- its instance was replaced, nothing went offline, its working memory starts empty -- and a returning crew member is not announced as joining (#2116 N2)

**Drafted by:** `Architect` (GitHub Copilot; the Claude Code Architect bridge's login is still expired, so this is the fallback pass), 2026-12-12 -- read-only consult, to be saved by the orchestrator as `prompts/bf-1053-recycled-agent-orientation.md`
**Revised by:** `claude-architect` (Claude Code, Opus 5.5, bridge), 2026-12-12 -- the replacement mark made one-shot (the Captain's direction 1), the "Welcome Aboard" gate absorbed (direction 2), the Q0 answer removed (direction 3: the `agency_level` finding is BF-1052), the number filled in; what changed is listed in section 15.
**Amended:** the orchestrator, 2026-12-12, on the decision of `claude-architect` through the bridge (read-only consult, session `e3330db8-09fd-4a9c-b6fc-4c954d1cf7c9`, `Design: holds`), after review round 1 of the candidate (finding F1, P2: a replacement the pool keeps after its first wire raised, and re-wires later, was still marked, so its record said its working memory starts empty over a full one). The mark is now read and cleared as the first statement of `wire_agent` (P-OB-1 moved; D1, T11, M27, sections 4, 5, 7, 9, 12 to 14 and the tracker texts follow); what changed is listed in section 16. The replacement texts of D1, P-OB-1's comment, the tracker paragraphs and the blind-spot records are the Architect's.
**Design verdict (the consult's first line):** `Design: holds`. N2 is one slice, one PR and one canonical gate, with no Captain decision in it. Three corrections to the item, none of which breaks that: (1) "a recycle-specific branch in `wire_agent`" needs a signal `wire_agent` does not have: at the base a recycle and a restart are the same thing to it (the slot's birth certificate is found), so `AgentSpawner.recycle` marks the instance it builds and the change reaches four production files, not two; (2) the AD-567g block of `wire_agent` runs only for an agent wired after boot (the orientation service is set at finalize, in Phase 8, after the pools of Phases 2 to 7 are wired), so the reach is a recycle and the pool's other post-boot wires, and no test asserts a text that `wire_agent` produced; (3) the item's secondary (the cold-start manifest line) is not done here, with the reason in D6, so N2 is ticked for its primary change and the secondary is split off as N2b (section 14). Revision: (4) the mark is consumed by the first wire that reads it, at its first statement (D1; moved there after review round 1, section 16), and (5) the same root cause also posts a crew-wide "Welcome Aboard ... joins the crew" thread for a returning member, which this change stops (D11).
**Status:** Ready to build from main `2f95c8abf51233cf12d9f6b9346bcc71cb027063` (#2133, BF-1050, and the HXI lane's #2132 are in it). The change in review (#2127, BF-1049, PR #2134) shares only the four tracker files with this one (section 12).
**Number:** BF-1053, allocated by the orchestrator (the BF ceiling at 20:02Z was BF-1051 over git subjects, all-state issue titles and prompt names; BF-1052 is the `agency_level` finding filed alongside). Code comments cite `BF-1053 (#2116 N2)`.
**Dependencies:** none for the code and tests; the tracker commit is built after #2127 (PR #2134) merges.
**Estimated tests:** 11 new test functions (12 cases) in one new file; no existing test changes.
**Scope:** one PR, three commits: this prompt (the orchestrator saves it); the code and tests (one commit: section 6); the trackers (section 14). One review, one canonical full gate. Four production files change (`src/probos/substrate/agent.py`, `src/probos/substrate/spawner.py`, `src/probos/agent_onboarding.py`, `src/probos/cognitive/orientation.py`): nine blocks, one new public method on `OrientationService` (10 to 11 methods), one new class attribute on `BaseAgent`, no new method on `AgentOnboardingService` (14), no config field, route, event, UI file or dependency.
**Line endings:** `git ls-files --eol` shows `i/lf w/crlf` for each of `src/probos/agent_onboarding.py`, `src/probos/substrate/agent.py`, `src/probos/substrate/spawner.py`, `src/probos/cognitive/orientation.py` and the four tracker files (`PROGRESS.md`, `DECISIONS.md`, `docs/development/ad-ledger-snapshot.json`, `docs/development/open-ads-report.md`). Blocks are LF; match after normalising. The new test file is LF. All new text is ASCII, and an existing line that holds a non-ASCII character (the em dash on `agent_onboarding.py:348` and `:510`, `orientation.py:1, 538`) is never part of a SEARCH text. Em dashes of the base are written `--` when this contract quotes them. This contract file is LF.

## 1. Problem

**What a recycled crew agent reads at the base** (every line read first-hand at `2f95c8ab`):

- The pool's health pass recycles a degraded member: `pool.py:497` (`_check_health_inner`, `:454`) calls `_recycle_registered_agent_inner` (`:201`), which calls `spawner.recycle` (`:209`; the replacement gets the predecessor's id, `spawner.py:125-127`) and then `_notify_agent_spawned(new_agent)` (`:233`; the method is the pool's, `:85`, not the spawner's). That calls `on_agent_spawned`, which `runtime.create_pool` sets to `onboarding.wire_agent` (`runtime.py:2721-2725`; `born_at_prior` wraps it for a pool with a trust prior, `:2727-2739`).
- `wire_agent` chooses the orientation by one test: whether the slot has a birth certificate (`agent_onboarding.py:284-288`). The replacement's slot id is its predecessor's, so the certificate is found, `_lifecycle` is `"restart"` (`:351`) and `render_warm_boot_orientation` runs (`:380`) with no stasis fields and `episodic_memory_count=-1` (`:360`).
- What the replacement then reads, in every prompt (written with `--` for the em dash):
  - `STASIS RECORD (AUTHORITATIVE -- cite this, do not estimate):` and `Duration: not measured (this boot recorded no stasis interval)` (`orientation.py:490-498`);
  - `Your identity and memories are intact -- you are still <callsign>, <post> in <department>.` (`:514`);
  - `Your recent memories reflect pre-stasis context. Check temporal anchors for currency.` and `System events may have occurred during your stasis.` (`:527-528`);
  - `Nothing processed during your stasis -- memories are exactly as they were.` and `Dream consolidation runs now (at startup), not during offline time.` (`:538-539`, when the context has a manifest, which `build_orientation` builds unless `build_manifest` raises, `orientation.py:287-292`).
- None of it is true of a recycle. No stasis happened; the vessel kept running. The replacement's working memory is a new `AgentWorkingMemory()` (`cognitive_agent.py:1501`) and nothing restores the predecessor's: the only code in `src` that assigns a working memory is that line and the AD-573 restore (`finalize.py:6783-6797`), which is gated on `_lifecycle_state == "stasis_recovery"` (`:6764-6765`) and runs once, in `finalize_startup`; the AD-1273 rehydration hook runs at the end of `wire_agent` (`agent_onboarding.py:573`; the hook is `:99-148`) and the one rehydrator `src` registers is the cognitive queue (`finalize.py:5980-5982`) (A5). Whenever the predecessor's working memory held anything, the replacement's does not; a predecessor whose working memory was empty loses nothing (the item's R5-1 of BF-1041's review).
- The agent reads the text on every call: `set_orientation` stores it (`cognitive_agent.py:1789-1792`), `_build_temporal_context` appends it (`:9326`), and `_build_user_message` (`:10902`) puts the temporal context into the user message at three sites (`:10970`, `:11298`, `:11540`). Nothing else reads it but a presence test (`proactive.py:1944`) (A6).
- **The same wire tells the whole crew the replacement is new.** `wire_agent` posts a thread to All Hands, title `Welcome Aboard -- <callsign>`, body `<callsign> has completed onboarding and joins the crew<dept_info>.` (`agent_onboarding.py:496-517`), for every crew wire with `self._ward_room` set (gate `if is_crew and self._ward_room:`, `:497`). `_ward_room` is set at finalize (`finalize.py:6147`, no setter), so boot wires post nothing (the reason `prompts/archive/bf-101-102-103-crew-identity-awareness.md:139` gives) and every crew wire after finalize posts it, certificate or not: a recycle announces a returning member as a joiner, and so does the pool's re-wire of a live member (path 4). The certificate lookup that decides it is a returning member (`_existing_identity_callsign`, `:284-288`) has already run when the post is made (A15, A16).

**Reach.** The block runs only for a crew agent wired after finalize sets the service: `AgentOnboardingService.__init__` has no orientation argument and starts `None` (`agent_onboarding.py:78`), `runtime.start` builds it in Phase 2 without one (`runtime.py:2946-2961`), and the one call that sets it is `finalize.py:6153`, in Phase 8 (`runtime.py:3774`) (A17). The phases run in order (`runtime.py:2941-3774`), so a pool created in Phases 2 to 7 (every pool comes from `runtime.create_pool`, `runtime.py:2668`, the one `ResourcePool(` in `src`, `:2741`; its callers are in A2) is wired before the service exists: a boot gives its crew no orientation from `wire_agent` (a stasis recovery gives them the real record from `_orient_crew_after_stasis`, `finalize.py:4404`, called at `:6840`). The block is reached by a recycle and by the pool's other wires after that point (table below). A pool recycle runs when a degraded member is found by the health loop (`pool.py:598`) or by the Surgeon's `recycle_agent` action (`agents/medical/surgeon.py:103`); a member degrades when its confidence falls under `TRUST_DEGRADED` (`substrate/agent.py:131-134`). The item counted no recycle in the six retained logs on 2026-12-08; this consult read no live data. **The mark is one-shot** (D1): the first wire of a replacement consumes it at its first statement, whether that wire renders an orientation, renders nothing or raises, so a later wire of the same object (path 4) is not a recycle.

**Every path that wires an agent after boot** (A1, A2, A3; the Phase 2 to 7 pool wiring is path 1 and is not reached by the block):

| # | Path | Where | Slot id and certificate | Orientation before | After |
|---|---|---|---|---|---|
| 1 | initial wire of a pool's members, for a pool created in Phases 2 to 7 | `runtime.py:2764-2765` | n/a | none (the service is not set yet, `agent_onboarding.py:349`) | unchanged |
| 2 | the stasis-recovery pass | `finalize.py:6837-6840` -> `_orient_crew_after_stasis` (`:4404`) | n/a | the warm-boot text with the real record | unchanged |
| 3 | **pool recycle: the replacement** | `pool.py:233` | the predecessor's slot id: certificate found | the warm-boot text without a record (the lines above) | **the recycle record**; this wire consumes the mark |
| 4 | the pool re-wires a live agent to restore its mesh wiring after a failed recycle or a failed stop | `pool.py:216-218`, `:169` | certificate found; the same object | the warm-boot text where the wire installs it (its `set_orientation` call returns), over whatever orientation it held; otherwise what D1 (iii) states | for an object without the mark, the base's selection (D1 (ii), D8), a replacement whose first `wire_agent` call ran included (T9, T11); what the object holds after the wire: D1 (iii) (recorded, section 13). A replacement whose `born_at_prior` callback raised before any `wire_agent` call ran still has the mark here (D1 (i), section 13) |
| 5 | a crew member added later: scale-up, surge, or the refill of the health pass | `pool.py:536`, `:624` -> `_adopt_dynamic_agent` (`:118`) -> `:121` | a new slot id (`generate_agent_id`): no certificate | the cold-start orientation | unchanged |
| 6 | a new object whose slot id already has a certificate from an earlier session | as path 5 | certificate found; no mark | the warm-boot text | unchanged (by reading `generate_agent_id` and `_next_instance_index`, `pool.py:608-625`; not run) |
| 7 | a pool created after finalize's setter | `create_pool` calls of finalize (`finalize.py:207`, `:5452`: the device and MCP consensus proposers) and the designed-agent path (`runtime.py:6843`) | not in the legacy crew set (`crew_utils.py:58-67`) for the two finalize pools; designed agents and the ontology's crew types were not enumerated | none (the block needs `is_crew`) | unchanged |

**The Welcome Aboard thread, by path (P-OB-4):** paths 3, 4 and 6 restore an identity from a certificate and no longer post it; path 5 (no certificate) posts it as before; path 1 runs before `_ward_room` is set and path 2 is not a `wire_agent` call, so neither posts, before or after; path 7 is not crew.

**How a recycle is told apart from a crew member added later, at the point where the orientation is chosen:** only by the certificate lookup (`get_by_slot(agent.id)`, `agent_onboarding.py:286`). A new slot has none (cold start); the replacement has its predecessor's (restart). Nothing tells a recycle from paths 4 and 6. That is why the item's "recycle-specific branch" needs a mark (D1). The announcement needs no mark: a returning member is told apart from a joiner by the certificate alone (D11).

**Premise check of N2** (each statement re-read at the base; line numbers of the item are older readings):

| Statement | Verdict |
|---|---|
| `wire_agent` (the AD-567g block) sets the orientation of a crew agent wired after boot | confirmed: `agent_onboarding.py:348-383`; refined by the Reach paragraph: only after finalize's setter |
| a pool recycle (`pool.py` `_recycle_registered_agent_inner`, which calls `spawner.recycle` and then `_notify_agent_spawned`) | confirmed: `pool.py:201-233`; `_notify_agent_spawned` is `pool.py:85` |
| or a crew member added later | confirmed: paths 5 and 6; it reads the cold-start text, which is right for it |
| the warm-boot text has "Duration: not measured ...", "Your identity and memories are intact", "Nothing processed during your stasis: memories are exactly as they were" | confirmed (`orientation.py:495, 514, 538`), and incomplete: it also says "pre-stasis" (`:527`), "during your stasis" (`:528`) and "Dream consolidation runs now (at startup)" (`:539`) |
| the replacement's working memory is empty (`cognitive_agent.py:1470`) | confirmed at `:1501` |
| no restore runs after boot (the AD-573 block is gated on `stasis_recovery` and runs once) | confirmed: `finalize.py:6764-6802` |
| `spawner.py:102-103`: "Making recycle whole needs a runtime-owned rehydration hook, tracked separately" | confirmed at `:102-103`, and stale: AD-1273 slice A built the hook (`9c7874eb8`; `agent_onboarding.py:99-148`); it restores one thing, the cognitive queue |
| AD-1281 "deliberately leaves the AD-573 restore out of a recycle" | confirmed in its prompt (`prompts/ad-1281-bf-823-slice-b-the-rest-of-the-post-wired-agents.md:198, 216, 307`), and AD-1281 was never built: its only commit is the prompt (`7cafd9cb9`), PROGRESS.md and DECISIONS.md do not name it. It is a decision of record, not shipped code |
| a recycle-specific branch in `wire_agent` | needs a signal that does not exist at the base (above) |
| live reach: no recycle in the six retained logs | not re-counted (the live data directory is not read) |

## 2. Solution

Four parts, each in the file that owns it. Every name below that is new is new at the base (A8) and is added by the block named:

1. **Mark.** `BaseAgent.is_replacement` (P-AG-1), default `False`, set to `True` by `AgentSpawner.recycle` on the instance it builds (P-SP-1). The spawner is the one place that builds a replacement. `wire_agent` reads it once and clears it, at its first statement, whatever the rest of the call then does (P-OB-1).
2. **Select.** In `wire_agent`'s AD-567g block the lifecycle is `cold_start` with no certificate (as before), `recycle` with a certificate and the mark, and `restart` otherwise (as before); a `recycle` renders the new record, sets the context's `lifecycle_state` to `"recycle"`, and writes one INFO line (P-OB-2, P-OB-3).
3. **Render.** `OrientationService.render_recycle_orientation` (P-OR-3; P-OR-1 and P-OR-2 are its docstring and comment): what happened; no stasis; identity intact; episodic memories intact and stored outside the instance; working memory empty and not carried over; the re-orientation reminder; the architecture reminder without its two stasis lines. Every line is a fact the code makes true (D4).
4. **Announce.** The AD-442 "Welcome Aboard" post runs only for a crew agent with no identity restored from a birth certificate (P-OB-4, D11).

**What each reader reads, before and after:**

| Reader | Before | After |
|---|---|---|
| a recycled crew agent | the warm-boot text of section 1: a stasis record, "Your identity and memories are intact", "pre-stasis", "Nothing processed during your stasis -- memories are exactly as they were", "Dream consolidation runs now" | `RECYCLE RECORD (AUTHORITATIVE - cite this, do not estimate):` the pool's health pass replaced the instance while the vessel kept running; not a stasis, no stasis interval, no downtime measured; identity intact; episodic memories intact, stored outside the instance; working memory starts empty and was not carried over; `RE-ORIENTATION:` three lines; the architecture reminder without the stasis lines |
| a crew member added later | the cold-start orientation (`COGNITIVE ORIENTATION:`, the manifest, `FIRST DUTY GUIDANCE:`) | byte-identical |
| a boot, a stasis recovery, a non-crew agent | none from `wire_agent`; the real record from the stasis pass; none | byte-identical |
| a live agent without the mark re-wired by the pool (path 4, a replacement whose first `wire_agent` call ran included), a new object with an old certificate (path 6); a replacement whose `born_at_prior` callback raised before any `wire_agent` call ran is not one (D1 (i), section 13) | the warm-boot text where the wire installs it (D1 (iii)) | the base's selection (D1 (ii), D8); what the object holds afterwards follows D1 (iii) (recorded, not repaired; section 13) |
| the crew, in All Hands | a "Welcome Aboard -- X ... joins the crew" thread for every crew wire after finalize: a recycle's replacement, a re-wired live member and a returning slot included | the thread only for a crew member with no certificate (a member added later), as before for it |

**Options, ranked:**

| Rank | Option | A recycled agent reads | A crew member added later reads | Verdict |
|---|---|---|---|---|
| 1 | **(a) a recycle-specific branch in `wire_agent`, keyed on a mark the spawner sets, rendering a record of its own** | the recycle record | unchanged | **Chosen** |
| 2 | (b) make the warm-boot text itself state only what is true when no stasis interval was recorded | a text without the promises | unchanged | Loses. The no-interval text is also what a real stasis boot with an unmeasured interval needs: `_orient_crew_after_stasis` renders it from `runtime._stasis_interval` (`finalize.py:4425`), and `stasis_record_fields(None)` gives no stamps (`orientation.py:155-166`); there the stasis happened and the promises hold. Without a new input the renderer cannot tell the two; with one it is (a) with the branch inside a renderer that 18 call sites in 4 test files pin (A9) and that BF-1041 holds byte-identical for a clean stop (`tests/test_bf1041_unclean_stop.py:392-407`). The whole stasis frame is also wrong for a recycle, not two sentences of it |
| 3 | (c) skip the orientation for a recycle | nothing: the replacement has no `_orientation_rendered`, so `proactive.py:1944` reads "no orientation" | unchanged | Loses. The replacement would carry on as if nothing had happened, with an empty working memory and no hint of it: the confabulation BF-144's header exists against, and it loses the identity line |
| 4 | (d) restore the predecessor's working memory on a recycle | what it read before (a handoff) | unchanged | Loses for this slice (D5). The decision of AD-1281 stands: a recycle is not a stasis resume. A handoff needs a capture seam before the predecessor stops, somewhere to carry the state across the swap (the substrate layer knows nothing of working memory), and a decision whether a degraded predecessor's context is worth carrying. It is its own AD |

**Inside the delegation envelope, and what is not.** No config field, flag, schema, route, UI file, event or dependency; `OrientationService` gains a public method and `BaseAgent` a class attribute; every existing signature and caller is unchanged; the cold-start and warm-boot renderers are byte-identical, so a boot, a stasis recovery and a crew member added later read what they read before (T5, T6 and the existing pins of section 4). What is not defaults-preserving, and is the issue's point: **what a recycled crew agent reads changes.** The agent reads the text in every prompt (section 1) and may quote it ("cite this"); no code branches on it (A6). After the change it is told that its instance was replaced, that nothing went offline, that its working memory is new and empty, and to check the Ward Room and bridge alerts for currency; before, it was told it had come back from a stasis with its memories exactly as they were. **And what the crew reads in All Hands changes:** no Welcome Aboard thread for a member whose identity was restored from a certificate; a new member's thread is unchanged. Both are behaviour changes in the models' input for a recycle and a pool re-wire, nothing else: inside the issue (N2's own change, decided by the Architect on 2026-12-08; the announcement is the same defect in the same function, absorbed on the Captain's direction of 2026-12-12) and need no Captain decision.

## 3. Decisions

- **D1. The signal is a one-shot mark the spawner sets on the instance it builds.** `AgentSpawner.recycle` is the one place that builds a same-id replacement: `.recycle(` has one caller in `src`, `pool.py:209`, and `replace_template` and `_replace_id` (the hot-swap seams) have none (A3, A4). **`wire_agent` reads the mark once and clears it** (P-OB-1). A mark that stayed on the object would make the record false on path 4: a replacement that runs for days and is then re-wired after its own recycle fails before `stop` (`pool.py:212-218`: `existing is old_agent`, the same live object) would read "Your working memory starts empty" over a full working memory. It is consumed **at the first statement of `wire_agent`**, before anything in it can raise (the callsign lookup, capability registration, the gossip update, the skill-catalog and ontology lookups, the bus subscription, trust initialisation, the event emissions, the certificate lookups: `agent_onboarding.py:186-288`) and before the AD-567g block, which may render nothing (not crew, the service unset, orientation off) or raise (the renderer, `set_orientation`, inside its `try`). Every wire therefore consumes it, whatever the rest of the call does. A wire that raises leaves an object the pool's rollback stops and discards (`pool.py:234-264`), but the rollback keeps it when the unwind, the `stop` or the unregister raises (`:235-261`). The replacement is then a live agent whose working memory fills, and a later health pass whose own recycle fails before `stop` re-wires that same object (`:212-218`). A mark left set by the failed wire would tell it "Your working memory starts empty" over a full one (T11). `wire_agent` has no `await` before that statement, so nothing interleaves between the pool's call and the clear. The cost, recorded as three invariants of the code rather than as a list of cases: (i) only `AgentSpawner.recycle` sets the mark, on the new object it builds, and every `wire_agent` call clears it at its first statement, so after one `wire_agent` call on an object no later call on it selects the recycle renderer; (ii) a later call is the wire of an agent without the mark, oriented by the AD-567g gate and renderer selection this change does not alter (path 4); (iii) `wire_agent` writes an agent's orientation in one place, its `set_orientation` call, reached only when the gate passes and the orientation is built and rendered without raising, so a call that does not reach it leaves the orientation the object already holds. `CognitiveAgent.set_orientation` writes the text and then the context (`cognitive_agent.py:1791-1792`): when it returns, the wire has *installed* the new text and its context; a setter that raises at its first write leaves both as they were, and one that raises at its second leaves the new text with the old context (a half write; only an injected fault reaches either, the real setter being two plain assignments). Hence a replacement whose first call raised before `set_orientation` (base `:381`) holds no recycle record, one whose first call raised after it (the `agent_wired` log, base `:474`, is unguarded) holds the record, and in either case, as after a first call that completed, a later call replaces what the object holds only if it reaches `set_orientation` (section 13). (i) does not cover a replacement whose `born_at_prior` callback raised before any `wire_agent` call ran: its first `wire_agent` call, however late, still reads the mark (section 13). It is cleared only when set, so a duck-typed agent or a double gains no attribute. Rejected: a table in the onboarding service of the instances it has wired per id (state that outlives the agent, and a second owner of a fact the object carries); a second argument to the pool's `on_agent_spawned` callback (a protocol change for every callback: `runtime.py:2727-2739` and the tests' spies take one); the pool setting the mark (the pool does not build the object); clearing after the render only (a wire that renders nothing keeps the mark); clearing just before the AD-567g gate (v1: a wire that raises above it keeps the mark on a replacement the rollback retains, T11); the pool clearing it after its first `_notify_agent_spawned` attempt (a second owner of the mark and a `pool.py` change, for the one seam outside `wire_agent`, `born_at_prior`, which renders nothing unless a designed agent's type is a crew assignment: section 13); a `try`/`finally` around the body of `wire_agent` (the same effect as the first statement, with the function re-indented). `BaseAgent` is in `config/sealed_modules.yaml` (`src/probos/substrate/**`): that list is read-only to the in-product Builder agent (AD-481f, observation-only, `enforce_sealed_core: false`, `config/system.yaml:1748`), not to this change; BF-808 and BF-668 edited the same files (`7149e241e`, `2417bfb97`).
- **D2. The order of the checks is: no certificate (cold start, as before), then the mark (recycle), then restart.** A recycled agent with no certificate is a new individual to every other branch of `wire_agent` (the naming ceremony, `_newly_commissioned`), so it keeps the cold-start orientation with them. In production the crew agents are given a certificate before finalize: the deferred ones are issued in the communication phase (`startup/communication.py:945-975`, `resolve_or_issue` at `:968`), where a failure for one agent is logged at debug and leaves it without one (not traced further). Unpinned by design (M20).
- **D3. A third renderer, not a branch inside the warm-boot renderer.** The stasis frame is wrong for a recycle from its header to its reminder; the warm-boot renderer is pinned by 18 call sites in tests (A9) and is what a real stasis boot needs; the new method is one more public method on `OrientationService` (10 to 11, under the limit of 15). The identity clause (`you are still <callsign>, <post> in <department>`) is repeated from `orientation.py:513-516` on purpose: extracting a helper would edit the pinned renderer. A shared helper is a follow-up.
- **D4. Every line of the record is a fact the code makes true.** "The vessel's pool health pass replaced your agent instance": `pool.py:209` and the health pass (`:497`, `:598`, `surgeon.py:103`); "while the vessel kept running": the block runs only post-boot (Reach). "No stasis interval, shutdown time or resume time": none is built for a post-boot wire (`agent_onboarding.py:355-369` passes none). "No downtime was measured; do not estimate one": nothing measures it (BF-144's lesson: agents fabricate durations). "Your identity is intact": the callsign is restored from the certificate (`:289-298`). "Your episodic memories are intact: they are stored outside your agent instance, and the restart did not change them": `CognitiveAgent` reads and writes episodic memory through the runtime's store (`self._runtime.episodic_memory`, `cognitive_agent.py:8983, 11943, 13078`; no per-instance store there), and `spawner.py`, `pool.py` and `agent.py` mention no episodic memory (`git grep -n -i episodic`: no match), so a recycle does not touch it. Some crew classes also hold a reference to the shared store that a post-construction call gives them (`CounselorAgent.initialize`, `counselor.py:667-699`, called once at boot, `finalize.py:6604`), which a recycle does not restore (AD-1281's scope, never built); so the sentence is about the store and says nothing about whether the replacement can read it (BF-808's lost-dependency case). "Your working memory starts empty ... was not carried over": `cognitive_agent.py:1501` and the A5 enumeration; true only on the replacement's first wire, which is why the mark is one-shot (D1). The record never prints the rank (`agent.rank` is never set, BF-263; `build_orientation` would print "Ensign") and no count of memories (`wire_agent` has no episodic store).
- **D5. Working memory is not handed over; the decision of AD-1281 stands for this slice.** AD-1281 is a prompt only, so what exists is the absence of any restore, plus AD-1273's hook restoring only the queue. T4 pairs the record's claim with the fact (a predecessor that held an entry, a replacement whose working memory renders empty): a later change that hands the working memory over fails that test and must change the text in the same change. T9 and T11 pair the inverse (a replacement whose working memory holds an entry is not told it is empty by the later wire, after its own recycle failed or after its first wire raised).
- **D6. The secondary (the cold-start manifest line) is a follow-up, N2b.** The line is "When you wake from stasis, your memories are exactly as they were when you went offline" (`orientation.py:370`, inside `render_manifest_section`, which only `render_cold_start_orientation` calls, `:465`). It changes what every new crew member reads, a population this slice leaves byte-identical (that invariant is what lets the PR prove "nothing else changed"); it sits in the "Memory:" paragraph about the vector store, and the agent's orientation is replaced by the warm-boot or recycle text at its next stasis or recycle; and scoping it to "episodic" memory is not obviously true either: the same manifest says "Dream consolidation runs at startup AFTER stasis" (`:379`), and whether that changes what "exactly as they were" promises about episodic memory was not traced here. It needs a decision on what to promise, with its own pins (`tests/test_orientation.py:589-650` read the manifest section).
- **D7. One INFO line per recycled agent oriented as a recycle** (`BF-1053: <callsign> (<type>, id <slot>) replaced its predecessor mid-run and was oriented as a recycle, not as a stasis recovery`). It is the only observable of the branch on a live vessel (section 14): the rendered text is exposed by no route (A6), and the spawner's `Recycled agent: type=... id=...` line (`spawner.py:122`) says a recycle happened, not what the agent was told. INFO because the spawner's line is INFO.
- **D8. An existing identity wired without the mark has its orientation selected as at the base, and that includes a replacement on its second wire** (the first wire consumed the mark, D1 (i)): the base's selection applies, and a wire that does not reach `set_orientation` leaves what the object holds (D1 (ii), (iii)).
- **D9. No config flag.** The change repairs a false text; a switch would keep the false text selectable.
- **D10. Trackers** in a separate commit: PROGRESS.md and DECISIONS.md entries and the generated ledger pair (the BF-1048 precedent, `87b6e05c6`: those four files); no roadmap row for a repaired bug (A12).
- **D11. The Welcome Aboard post is gated on no identity restored from a certificate** (`and not _existing_identity_callsign`, P-OB-4). Same root cause as the orientation: `wire_agent` cannot tell a returning crew member from a joiner except by the certificate, and here the certificate is enough, with no mark: a crew agent whose slot holds a certificate is ship's company already, so paths 3, 4 and 6 are all returning members. The post is crew-wide and `announce`-mode, so a false one is shared confabulation fuel (the 2026-04-08 echo-chamber case). Unaffected: boot wires (no `_ward_room` until `finalize.py:6147`); a crew member added later (no certificate: posts as before, `tests/test_onboarding.py:433-451` and T10); finalize's separate BF-101/102 "Welcome aboard." roll-up (`finalize.py:6863`, untouched). Rejected: keying it on the mark (paths 4 and 6 are returning members too, and the mark is consumed earlier in the same call); leaving it out and filing it as BF-1054 (same function, same test ship, one line; the audit's correction 2).

## 4. Consumers

- **The mark.** At the base `is_replacement` is named nowhere (A8). After the change it is declared in `agent.py` (P-AG-1), set in one place (`spawner.py`, P-SP-1) and read and cleared in one place (`agent_onboarding.py`, P-OB-1; the local `_is_replacement` is read by P-OB-2). No test or script enumerates the attributes of an agent or of a recycle's replacement (`__dict__`, `vars(`, `dir(` over the recycle tests: A10); `tests/test_public_apis.py` tests single public methods of `AgentSpawner` and `BaseAgent` (`:23`, `:464`), not their member sets.
- **The renderers' callers** (A9): `render_cold_start_orientation` is called only at `agent_onboarding.py:378`; `render_warm_boot_orientation` at `agent_onboarding.py:380` and `finalize.py:4452`; `set_orientation` at `agent_onboarding.py:381` and `finalize.py:4453`. The new renderer is called at one place. `lifecycle_state` of a stored context is read by nothing in `src` (A6).
- **The Welcome Aboard thread.** Nothing in `src` reads it (A16); its one test pin is `tests/test_onboarding.py:433-451`, which wires with `identity_registry=None` (`:75`), so no certificate is found and it still posts.
- **Tests that cover `wire_agent`, the two renderers, the announcement and the pool recycle** (A1, A7, A9, A15; assertions summarised from the matched lines and each file's header, and from the test bodies read for the first three rows; not every body was read):

| File | Covers | Asserts | Pins the text that changes | Can fail on the change |
|---|---|---|---|---|
| `tests/test_orientation.py` | both renderers, `build_orientation`, the manifest | cold start (`:137-175`): identity, cognitive and first-duty sections, zero memories, social verification; warm boot (`:181-217`) and BF-144 (`:398-480`): AUTHORITATIVE header, the Duration format, the Shutdown and Resume stamps, identity preserved; manifest (`:589-650`): five domains, the stasis facts, the warm-boot reminder. `TestIntegration` (`:317-395`) re-enacts the wire pattern by calling the renderers by hand: it never calls `wire_agent` | the warm-boot and cold-start text, which this change does not edit | no |
| `tests/test_bf1041_unclean_stop.py` | the warm-boot renderer, `_orient_crew_after_stasis` | `:392-407`: for a clean stop "Your identity and memories are intact -- ..." and "- Nothing processed during your stasis -- memories are exactly as they were."; the unclean stop leaves them out | yes, for a stasis recovery; not edited | no |
| `tests/test_bf1033_stasis_record_one_instant.py`, `tests/test_bf923_episodic_recall_callers.py`, `tests/test_bf235_stale_identity_cache.py` | the stasis pass and the warm-boot renderer (two direct renderer lines in `bf1033`, none in `bf923`, two in `bf235`) | Duration = Resume - Shutdown; the per-agent episode count; cache eviction around a mock orientation service | the warm-boot text of a stasis recovery | no |
| `tests/test_bf941_fresh_start_window.py` (`:171`) | the cold-start renderer | the First Duty line names no trust number | cold start; not edited | no |
| `tests/test_ad595b_naming_billet.py`, `tests/test_ad589_introspective_faithfulness.py` | the billet enrichment of a context; the manifest | by hand, without `wire_agent`; manifest contradiction rules | no | no |
| `tests/test_ad1273_agent_rehydration.py` | `wire_agent` through a real pool, spawner and onboarding service; the recycle | the queue survives a recycle; startup, recycle and scale-up produce the same rehydrated set; teardown. The harness sets `config.orientation.enabled = False` (`:103-109`), so the AD-567g block never runs; `ward_room=None` (`:137`) | no | no (the clear runs, and nothing there reads the mark) |
| `tests/test_ad1019c_consensus.py`, `tests/test_pool.py`, `tests/test_bf846_pool_health_containment.py`, `tests/test_bf824_pool_health_loop_survives.py`, `tests/test_spawner.py`, `tests/test_identity.py` (`:281`) | the pool recycle and the spawner | `wire_agent` runs once for the initial and the recycled member; failed wires and unwires roll back or retain the member; the health loop survives; the replacement has the id, pool and state; the id is preserved | no | no (the spawner tests build real agents: an added attribute is not seen) |
| `tests/test_bf808_recycle_keeps_dependencies.py`, `tests/test_bf890_shell_agent_env.py`, `tests/test_bf944_pool_agents_read_policy.py`, `tests/test_ad1328_s2a_startup_and_doctor.py` | what a recycled member keeps | `_runtime` and `llm_client` survive, the lost-dependency report, env and policy handed to a replacement | no | no |
| `tests/test_onboarding.py` (`:433-451`) | `test_wire_agent_posts_welcome_announcement` | a crew agent wired with no identity registry (`:75`) and `_ward_room` set (`:444`) posts one Welcome Aboard thread | the announcement gate; no certificate there, so it still posts | no (M26 would fail it) |
| `tests/test_ad423c_onboarding.py`, `tests/test_ad490_agent_wiring_security_logs.py`, `tests/test_ad640_tiered_trust.py`, `tests/test_cognitive_skill_596b.py`, `tests/test_consensus_integration.py`, `tests/test_new_crew_auto_welcome.py`, `tests/test_onboarding.py` (the rest), `tests/test_identity_persistence.py` | `wire_agent`'s other effects | the ToolContext, security logs, tiered trust, the skill catalog, a corrupted agent, `_newly_commissioned`, the naming ceremony. All set the orientation off or leave the service unset (`config.orientation.enabled = False`; `svc._orientation_service = None` at `test_cognitive_skill_596b.py:476, 534, 600`), and every `AgentOnboardingService(` in them passes `ward_room=None` (A15); `test_new_crew_auto_welcome.py` posts through `runtime.ward_room` (`:187`), another path; `test_identity_persistence.py:85` builds the service and never calls `wire_agent` | no | no |
| `tests/test_bf102_new_crew_awareness.py` (`:112, :131, :147`) | the cold-start note of a Ward Room notification | `"Welcome Aboard"` is a notification title passed by hand, not the post | no | no |
| `tests/test_medical_team.py`, `tests/test_initiative.py` | the Surgeon's `recycle_agent` action; the RECYCLE action type | the action's result and gate | no | no |
| `tests/test_ad654d_internal_emitters.py` (`:222`) | a "recycled" scenario of the queue rehydrator | builds a second agent with the same id by hand, not through `spawner.recycle`, so it is never marked | no | no |

  Of the 12 further files that mention "recycle" (`git grep -l -i recycle -- tests`, 26 in all, A3): the matched lines are about other recycles (the BF-612 socket recycle in `test_bf612_empty_content_retry.py` and `test_bf654_endpoint_concurrency_cap.py`, PID recycling in `test_ad1296_working_dir_ownership.py`, loop ids in `test_bf820_domain_slot_serialisation.py`), a recycled recipient simulated by hand (`test_bf925_silent_guards.py:158, 227`, `test_ad1274_report_off_loop.py:447`, `test_bf733_promoted_run_deadline.py:1170`), a diagnosis text (`test_bf714_degrade_diagnosis.py:4`), and one mention each in `tests/conftest.py`, `tests/test_conftest_attachment_store_cache_isolation.py` and `tests/fixtures/file_durations.json`; `tests/test_persistent_identity.py:370` starts a whole runtime (`rt.start()`, so finalize's setter runs), prunes a `filesystem` member and runs a pool health pass: the refilled member is a non-crew agent (path 5), which the block and the announcement skip (`is_crew`). The other 11 were not read in full.
- **Source scans and censuses that read the changed files** (A9; examples, not a complete list): `tests/test_ad1355_birth_chamber_removed.py` walks every file of `src` for four removed terms (`:41`, `:75-80`) and reads `agent_onboarding.py` among them; the blocks hold none of them. The AD-1343 and AD-1346 censuses read every module for model calls, subprocess launches, egress and SQL writes (their module docstrings), and `scripts/check_architecture_principles.py` reads each module's text; the blocks add none of those. The sealed-path tests (`tests/test_ad481_extensions.py:157`, `tests/test_bf904b_sealed_core_observation.py:48`) use `src/probos/substrate/agent.py` as a path string, not its text. **None of them can fail on this change.**
- **Architecture checks, measured by direct `ast` counts on the base blobs, with the checker's own rule (`scripts/check_architecture_principles.py:553-568`: a class over 500 lines or 15 direct methods):**

| Class | Base | Baseline row | After the blocks (section 12) |
|---|---|---|---|
| `AgentOnboardingService` | 697 lines (`:40-736`), 14 methods | `architecture-baseline.yaml:273-281`, triggers `[lines]` | span about 729 (the draft's measured 715, plus P-OB-1's 11 lines and P-OB-4's 2, plus 1 for P-OB-2's longer comment; to be re-measured by the oracle), 14 methods: the trigger set is unchanged (a frozen row grows without a finding: the checker compares the trigger set, `:937-943`); one more method would make 15, two would add a `methods` trigger |
| `OrientationService` | 369 lines (`:216-584`), 10 methods | none | span 413, 11 methods: under both limits |
| `BaseAgent` | 196 lines (`:25-220`), 16 methods | `:923-930`, triggers `[methods]` | span 201, 16 methods: unchanged triggers |
| `AgentSpawner` | 145 lines (`:18-162`), 10 methods | none | span 148, 10 methods |

- **Golden and consumer checks to run** (section 5): the focused commands, `scripts/check_architecture_principles.py --check`, `tests/test_ad1270b_architecture_fitness.py`, and after the tracker commit `scripts/gen_ad_ledger.py --check` (`tests/test_ad1184_ad_ledger.py`). No config model changes, so `check_config_profiles.py`, `check_config_facade.py` and `gen_config_reference.py` are not affected.
- **Docs.** No document states the orientation a recycled agent reads: a search of `docs`, `config`, `ui` and `scripts` for the renderer names, "STASIS RECORD" and "AD-567g" finds roadmap history lines, `docs/development/config-reference.md:2503` (the config section, unchanged), `docs/development/stasis-census.md:67` (the AD-567g window, a wall-time reader) and research notes. None changes. The archived AD-442 prompt (`prompts/archive/ad-442-onboarding-self-naming.md:325`, "posted for each crew agent") is history and is not edited.

## 5. Tests

One new file, `tests/test_bf1053_recycled_agent_orientation.py` (P-T-1). The ship it builds mirrors `tests/test_ad1273_agent_rehydration.py:75-160` (a real pool, spawner, registry, bus and onboarding service) with the parts that file turns off turned on.

| # | Name | Asserts | Real | Faked |
|---|---|---|---|---|
| T1 | `test_the_recycle_record_says_what_happened_and_promises_nothing_a_replacement_cannot_keep` | every fact of the record is in the text (the header, the pool's health pass, not a stasis, no downtime measured, the identity clause, episodic memories stored outside the instance, working memory starts empty, `RE-ORIENTATION:`); none of the ten stasis promises is (`STASIS RECORD`, `Duration:`, `Shutdown:`, `Resume:`, the unmeasured-interval line, `Your identity and memories are intact`, `memories are exactly as they were`, `Nothing processed during your stasis`, `pre-stasis`, `Dream consolidation runs now`); the text is ASCII | `OrientationService`, `OrientationContext`, `SystemConfig` | nothing |
| T2 | `test_the_recycle_record_carries_the_architecture_reminder_only_when_there_is_a_manifest` | with a manifest: the reminder has the cosine, Bayesian and inference-cycle lines and neither "stasis" nor "Dream consolidation"; without: no `ARCHITECTURE REMINDER` | the same | nothing |
| T3 | `test_only_a_recycle_marks_the_instance_it_builds` | a plain spawn builds an unmarked agent; `recycle(..., respawn=True)` builds a different object with the same id that is marked, and leaves the predecessor unmarked; a later spawn is unmarked; `respawn=False` builds nothing | `AgentSpawner`, `AgentRegistry`, a `BaseAgent` subclass | nothing |
| T4 | `test_a_pool_recycled_crew_agent_reads_a_recycle_record_and_not_a_stasis_record` | the chain: a degraded crew agent, recycled by `ResourcePool.check_health` (which runs `_recycle_registered_agent_inner`, `pool.py:497`), ends as a different object with the same id and the callsign restored; what it reads in its temporal context holds every fact of T1 and none of the ten promises; its context's `lifecycle_state` is `recycle`; its wire consumed the mark (`is_replacement` is `False` again); the predecessor's working memory held an entry and renders non-empty, the replacement's is a different object and renders empty (the fact the record states); the spawner's `Recycled agent: type=counselor` line and the one INFO line of D7 appear once each | `ResourcePool` (its health pass), `AgentSpawner`, `AgentRegistry`, `IntentBus`, `AgentOnboardingService`, `OrientationService`, a started and commissioned `AgentIdentityRegistry`, a real `CognitiveAgent` subclass (its working memory, `set_orientation`, `_build_temporal_context`) | the trust network, callsign and capability registries, gossip, event log and emitter (`MagicMock`); no ontology, Ward Room or LLM client |
| T5 | `test_a_crew_member_added_later_reads_the_cold_start_orientation_as_before` | `pool.add_agent()` gives a new slot with no certificate; its context holds `COGNITIVE ORIENTATION:` and `FIRST DUTY GUIDANCE:`, neither record, and no D7 line | the same ship | the same |
| T6 | `test_an_existing_identity_wired_without_the_replacement_mark_reads_the_warm_boot_renderer` | wiring the live, unmarked agent again leaves a context with `lifecycle_state == "restart"` whose rendered text equals `render_warm_boot_orientation` of that context, no recycle record, no D7 line (the selection is by the mark, not by the certificate) | the same | the same |
| T7 | `test_a_recycle_sets_no_orientation_when_no_service_is_wired_or_orientation_is_off` (2 cases) | with no orientation service on the onboarding service, and with the service set but `config.orientation.enabled` false: the recycle completes, the replacement has no orientation and no D7 line, and its wire still consumed the mark | the same | the same |
| T8 | `test_a_failing_recycle_renderer_leaves_the_replacement_wired_and_registered` | a recycle renderer that raises does not roll the pool back: no recycle failure is counted, the replacement is registered, has no orientation, no D7 line, its mark is consumed, and `wire_agent` ran to its end (two `agent_wired` events: the boot's and the recycle's) | the same | the renderer (one method of the real `OrientationService`, by `monkeypatch`) |
| T9 | `test_a_replacement_re_wired_after_its_own_recycle_fails_is_not_told_its_working_memory_is_empty` | the one-shot mark, through the pool: a recycled replacement (read the record, mark consumed) records a working-memory entry, degrades, and its own recycle fails before `stop` (its `stop` raises): the health pass counts one recycle failure and re-wires the same object (`pool.py:216-218`); that object's context is `restart`, its text equals the warm-boot render of that context, holds no `RECYCLE RECORD` and no "Your working memory starts empty", its working memory still renders the entry, and the D7 line appeared once in the whole test (the first wire's) | the same | the replacement's `stop` (by `monkeypatch`, undone before teardown) |
| T10 | `test_only_a_crew_member_with_no_restored_identity_is_announced_as_joining_the_crew` | with a Ward Room attached after the boot wire (as finalize attaches it): a recycle's replacement and a re-wire of that live member post no thread; a crew member added later (no certificate) posts exactly one, titled `Welcome Aboard...`, whose body says `joins the crew` | the same | the Ward Room (`list_channels`, `create_thread`) |
| T11 | `test_a_replacement_whose_first_wire_raised_is_not_oriented_as_a_recycle_when_re_wired` | the one-shot mark, through the pool, for a replacement the pool keeps after its first wire raised: the first wire raises at its gossip update (above everything of the orientation block) and the rollback's `stop` raises, so the pool keeps the live replacement (`pool.py:234-264`); premises asserted: the gossip update was called once and raised, the rollback's `stop` was attempted once, the health pass counted one recycle failure; the failed wire consumed the mark (`is_replacement` is `False`); the replacement records a working-memory entry, degrades, and its own recycle fails before `stop` (its `stop` raises again), so the pool re-wires the same object (`pool.py:216-218`) and this wire succeeds; that object's context is `restart`, its text equals the warm-boot render of that context, holds no `RECYCLE RECORD` and no "Your working memory starts empty", its working memory still renders the entry, and the D7 line appeared in neither wire | the same | the gossip update (a `MagicMock` `side_effect`, cleared before the second pass) and `_Counselor.stop` for every instance but the predecessor (by `monkeypatch`, undone before teardown) |

**What the item's test needs, and whether a real agent can be built.** The item asks for a test that drives `_recycle_registered_agent_inner` to `wire_agent` and asserts the rendered text. T4 does, through the health pass, because `_check_health_inner` is the one live caller of that method in `src` (`pool.py:497`; the outer `_recycle_registered_agent`, `:266`, wraps it under the lifecycle lock at `:269` and has no caller in `src` or `tests`), so a recycle the way production runs it needs a degraded member and `check_health()`, not a direct call to a private method. What it needs: (1) the pool built as `runtime.create_pool` builds it, with `on_agent_spawned=onboarding.wire_agent` and `on_agent_removing=onboarding.unwire_agent` (`runtime.py:2741-2753`), over a real spawner and registry; (2) a real identity registry that holds the slot's certificate, because the certificate is what puts the replacement on the warm-boot path at the base and on the recycle path after; (3) the orientation service set on the onboarding service after the boot wire, as finalize does (`finalize.py:6153`), so the test does not render an orientation at boot that a real boot never renders; (4) a crew agent class: `agent_type = "counselor"` is in the legacy crew set (`crew_utils.py:58-67`), so `is_crew_agent` holds with no ontology, and a `CognitiveAgent` subclass needs non-empty `instructions` (its constructor raises otherwise, `cognitive_agent.py:1567-1569`). A real agent through `AgentSpawner.recycle()` can be built in a test: `tests/test_ad1273_agent_rehydration.py:48-160` and `tests/test_bf808_recycle_keeps_dependencies.py` do it with `BaseAgent` subclasses, and `CognitiveAgent` subclasses are built across `tests/` (`tests/test_ad604_spreading_activation.py:17`, and the real `CounselorAgent` at `tests/test_ad654d_internal_emitters.py:180, 206, 226, 272`); T4's agent is a `CognitiveAgent` subclass so that the working memory, `set_orientation` and the temporal context are the real ones. What I could not confirm is how BF-1041's review round 5 built its agents (the review is not in this worktree).

**Core and scaffolding** (revision note; no test of this file has been executed). The contract's core assertions are: T1/T2 (the text), T3 (the spawner marks only a replacement), the text assertions and `lifecycle_state` of T4, T6, T9 and T11, the "not told its working memory is empty" assertions of T9 and T11, the mark-consumed assertions of T4, T7, T8 and T11, T11's premises (the first wire raised, the rollback's `stop` failed, the pool re-wired the same object), and T10's post counts. Scaffolding, which a Builder may adapt without a contract change as long as the core assertions keep their meaning: the identity-registry start and commission sequence, the `MagicMock` collaborators, the helper functions, the way T9 and T11 make the second recycle fail (any failure of `spawner.recycle` after the predecessor is unwired and before it is unregistered reaches `pool.py:216-218`), the Ward Room double of T10, and the log-count assertions' exact message prefixes. Signatures checked against the base: `ResourcePool.__init__` (`pool.py:31-43`), `AgentSpawner.spawn`/`recycle` (`spawner.py:38, 80`), `AgentIdentityRegistry.__init__`/`start`/`get_by_slot`/`resolve_or_issue`/`stop` (`identity.py:529, 560, 787, 1004, 678`), `CognitiveAgent.set_orientation` (`cognitive_agent.py:1789`), `working_memory` (`:1840`), `_build_temporal_context` (`:9254`, needs no runtime: `:9257-9263`, `:10502-10504`), `AgentWorkingMemory.record_action(summary, *, source)` (`agent_working_memory.py:433`), `AgentRegistry.get`/`get_by_pool`/`count` (`registry.py:58, 61, 77`), `OrientationService(*, config, ontology=None)` (`orientation.py:219`). The pool's health loop waits its interval before its first pass (`pool.py:588-598`), so with 3600 s it never runs during a test. One reading to confirm at build time: a replacement's `_birth_timestamp` comes from the certificate (`agent_onboarding.py:305`), which the test issues seconds earlier, so its temporal context also carries the BF-102 "newly arrived crew member" line (`cognitive_agent.py:9297-9304`); no assertion reads it.

**Red on the base.** The test module imports no name that is new in this change (every module-level import exists at the base; the new names `is_replacement` and `render_recycle_orientation` appear only inside test bodies), so each test fails or passes on its own at the base: with only P-T-1 applied, T1 and T2 fail on `AttributeError` (no `render_recycle_orientation`), T3 on `AttributeError` (no `is_replacement`), T4 on its first text assertion (the replacement's context holds the warm-boot text: `STASIS RECORD`, not `RECYCLE RECORD`), T8 on `monkeypatch.setattr` (the attribute does not exist), T9 on its first-recycle premise (`lifecycle_state` is `restart`), T10 on the recycle's post (the base posts Welcome Aboard for it), and T11 on `AttributeError` (no `is_replacement`; its premises, the failed first wire and the failed rollback `stop`, hold at the base). T5, T6 and T7 pass: they guard what must stay as it is (the cold-start text, the selection by the mark, the no-service boundary). T7's mark assertion reads `is_replacement` on a real agent at the base: it fails there on `AttributeError`; that is red for the right reason (the mark does not exist), so T7 is red at the base, not green.

**Why a test that stops at a boundary could not have found this.** The defect was in the seam between four things that each worked: the pool recycled, the spawner built the replacement, `wire_agent` chose an orientation, the renderer printed it. T4 crosses all four and ends on what the agent reads (`_build_temporal_context`), and it pairs the text's claim with the fact it states (the working memory the record calls empty is read off the real replacement). T9 crosses the same seam twice and pairs the inverse, and T11 does it for a replacement the pool kept after its first wire raised. The expected strings are the contract's own lines, not the renderer's output.

**Focused check** (`-n 0`, the form of `docs/development/engineering-principles.md:48`):
```
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_bf1053_recycled_agent_orientation.py tests/test_orientation.py tests/test_bf1041_unclean_stop.py tests/test_bf1033_stasis_record_one_instant.py tests/test_bf923_episodic_recall_callers.py tests/test_bf941_fresh_start_window.py tests/test_bf235_stale_identity_cache.py tests/test_ad595b_naming_billet.py tests/test_ad589_introspective_faithfulness.py -q -n 0 -p no:randomly
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_spawner.py tests/test_pool.py tests/test_bf808_recycle_keeps_dependencies.py tests/test_bf846_pool_health_containment.py tests/test_bf824_pool_health_loop_survives.py tests/test_ad1273_agent_rehydration.py tests/test_ad1019c_consensus.py tests/test_identity.py tests/test_public_apis.py tests/test_bf890_shell_agent_env.py tests/test_bf944_pool_agents_read_policy.py tests/test_ad1328_s2a_startup_and_doctor.py -q -n 0 -p no:randomly
d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad423c_onboarding.py tests/test_ad490_agent_wiring_security_logs.py tests/test_ad640_tiered_trust.py tests/test_cognitive_skill_596b.py tests/test_consensus_integration.py tests/test_new_crew_auto_welcome.py tests/test_onboarding.py tests/test_identity_persistence.py tests/test_bf102_new_crew_awareness.py tests/test_medical_team.py tests/test_ad654d_internal_emitters.py tests/test_ad1355_birth_chamber_removed.py tests/test_ad1270b_architecture_fitness.py tests/test_ad481_extensions.py tests/test_bf904b_sealed_core_observation.py -q -n 0 -p no:randomly
d:/ProbOS/.venv/Scripts/python.exe scripts/check_architecture_principles.py --check
```
After the tracker commit: `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py --check` (the form `tests/test_ad1184_ad_ledger.py` runs). **None of the commands in this section was run by the draft or by this revision**, so no output of any of them is claimed.

**Diff Reviewer properties:**
1. Only a replacement built by `AgentSpawner.recycle` is marked; the mark is set after `spawn` returns and before the pool wires the instance, and defaults to `False`. `wire_agent` reads it once, as its first executable statement (no call that can raise and no `await` before it), and clears it whenever it was set, whatever the rest of the call does (raises, renders, renders nothing, or raises in the orientation block).
2. `wire_agent` renders the recycle record only for a crew agent that has a birth certificate and the mark. With no certificate it is a cold start; with a certificate and no mark it is a restart; both render exactly as before.
3. `render_cold_start_orientation` and `render_warm_boot_orientation` are not edited.
4. The recycle record states no stasis, no duration, no shutdown or resume time, and no promise about working memory; its identity, episodic-memory and working-memory lines are each a fact the code makes true (D4).
5. The new render call is inside the AD-567g `try/except`: a renderer failure leaves the replacement wired (a raise would reach the pool's rollback, `pool.py:234-263`).
6. `AgentOnboardingService` keeps 14 methods; no config field, flag, route, event, UI file or dependency.
7. Boot crew are not oriented by `wire_agent` before or after the change (the service is set at finalize).
8. The Welcome Aboard post is skipped only when an identity was restored from a certificate (`_existing_identity_callsign`); a crew wire with no certificate posts exactly as before, and its title and body are not edited.

## 6. Implementation

Commit plan: commit 1 is this prompt (the orchestrator saves it); commit 2 is sections 1 to 5 of this part (code and tests); commit 3 is the trackers (section 14). The number is filled in (BF-1053) in every block.

### Section 1 (commit 2): `src/probos/substrate/agent.py`

**P-AG-1** (`src/probos/substrate/agent.py`)

SEARCH:
```python
    initial_confidence: float = 0.8
    callsign: str = ""

    def __init__(self, pool: str = "default", **kwargs: Any) -> None:
```
REPLACE:
```python
    initial_confidence: float = 0.8
    callsign: str = ""
    # BF-1053 (#2116 N2): True on the instance AgentSpawner.recycle builds to replace a predecessor that had its id.
    # The replacement is a new object, so per-instance state the predecessor held (a crew agent's working memory)
    # is not carried over. AgentOnboardingService.wire_agent reads it once, to orient the agent as a recycle and
    # not a stasis, and clears it: a later re-wire of the same live object is not a fresh replacement.
    is_replacement: bool = False

    def __init__(self, pool: str = "default", **kwargs: Any) -> None:
```

### Section 2 (commit 2): `src/probos/substrate/spawner.py`

**P-SP-1** (`src/probos/substrate/spawner.py`)

SEARCH:
```python
            replacement = await self.spawn(
                agent_type, pool, agent_id=agent_id, **spawn_kwargs
            )
            lost = sorted(
```
REPLACE:
```python
            replacement = await self.spawn(
                agent_type, pool, agent_id=agent_id, **spawn_kwargs
            )
            # BF-1053 (#2116 N2): the replacement has the predecessor's id and none of its per-instance state. The
            # pool wires it next, and wire_agent reads this once to orient it as a recycle, not as a stasis recovery.
            replacement.is_replacement = True
            lost = sorted(
```

### Section 3 (commit 2): `src/probos/agent_onboarding.py`

**P-OB-1** (`src/probos/agent_onboarding.py`)

SEARCH:
```python
    async def wire_agent(self, agent: Any) -> None:
        """Connect an agent to the mesh infrastructure."""
        # Set callsign from registry (AD-397)
```
REPLACE:
```python
    async def wire_agent(self, agent: Any) -> None:
        """Connect an agent to the mesh infrastructure."""
        # BF-1053 (#2116 N2): AgentSpawner.recycle marks the instance it builds (BaseAgent.is_replacement). The mark
        # is read once and cleared here, first, so every wire consumes it: one that raises further down, or whose
        # orientation block renders nothing or raises, leaves no mark. The pool re-wires the same live object
        # after a failed recycle or stop, also a replacement kept after its own wire raised; its working memory is
        # then its own, and it is no fresh replacement.
        # getattr: agent is duck-typed here, and the identity check keeps a double's auto-created attribute from
        # reading as a mark; it is cleared only when set, so no agent gains an attribute here.
        _is_replacement = getattr(agent, "is_replacement", False) is True
        if _is_replacement:
            agent.is_replacement = False

        # Set callsign from registry (AD-397)
```

**P-OB-2** (`src/probos/agent_onboarding.py`)

SEARCH:
```python
            try:
                _lifecycle = "cold_start" if not _existing_identity_callsign else "restart"
                _depts: list[str] = []
```
REPLACE:
```python
            try:
                if not _existing_identity_callsign:
                    _lifecycle = "cold_start"
                elif _is_replacement:
                    # BF-1053 (#2116 N2): AgentSpawner.recycle built this instance to replace its predecessor.
                    # The certificate lookup cannot tell it from a restart (the slot id is the predecessor's), so the
                    # mark, read and cleared above, does.
                    _lifecycle = "recycle"
                else:
                    _lifecycle = "restart"
                _depts: list[str] = []
```

**P-OB-3** (`src/probos/agent_onboarding.py`)

SEARCH:
```python
                if not _existing_identity_callsign:
                    _rendered = self._orientation_service.render_cold_start_orientation(_ctx)
                else:
                    _rendered = self._orientation_service.render_warm_boot_orientation(_ctx)
                agent.set_orientation(_rendered, _ctx)
            except Exception:
                logger.debug("AD-567g: Orientation failed for %s", agent.agent_type, exc_info=True)
```
REPLACE:
```python
                if not _existing_identity_callsign:
                    _rendered = self._orientation_service.render_cold_start_orientation(_ctx)
                elif _lifecycle == "recycle":
                    # BF-1053: a recycle is not a stasis, and the replacement's working memory is a new, empty one.
                    _rendered = self._orientation_service.render_recycle_orientation(_ctx)
                else:
                    _rendered = self._orientation_service.render_warm_boot_orientation(_ctx)
                agent.set_orientation(_rendered, _ctx)
                if _lifecycle == "recycle":
                    logger.info(
                        "BF-1053: %s (%s, id %s) replaced its predecessor mid-run and was oriented as a recycle, "
                        "not as a stasis recovery",
                        agent.callsign, agent.agent_type, agent.id,
                    )
            except Exception:
                logger.debug("AD-567g: Orientation failed for %s", agent.agent_type, exc_info=True)
```

**P-OB-4** (`src/probos/agent_onboarding.py`)

SEARCH:
```python
        # AD-442: Announce new crew member on Ward Room
        if is_crew and self._ward_room:
```
REPLACE:
```python
        # AD-442: Announce new crew member on Ward Room
        # BF-1053 (#2116 N2): only a new individual joins the crew. A crew agent whose identity was restored from a
        # birth certificate (a recycle's replacement, a live agent the pool re-wires, a returning slot) is not one.
        if is_crew and self._ward_room and not _existing_identity_callsign:
```

### Section 4 (commit 2): `src/probos/cognitive/orientation.py`

**P-OR-1** (`src/probos/cognitive/orientation.py`)

SEARCH:
```python
Three lifecycle modes:
  - Cold start: Full identity + cognitive + first-duty orientation
  - Warm boot: Stasis summary + re-orientation reminder
  - Proactive supplement: Diminishing reminder during orientation window
```
REPLACE:
```python
Four lifecycle modes:
  - Cold start: Full identity + cognitive + first-duty orientation
  - Warm boot: Stasis summary + re-orientation reminder
  - Recycle: A replacement instance's record (no stasis) + re-orientation reminder (BF-1053)
  - Proactive supplement: Diminishing reminder during orientation window
```

**P-OR-2** (`src/probos/cognitive/orientation.py`)

SEARCH:
```python
    lifecycle_state: str = ""  # "first_boot", "cold_start", "stasis_recovery", "restart"
```
REPLACE:
```python
    lifecycle_state: str = ""  # "first_boot", "cold_start", "stasis_recovery", "restart", "recycle"
```

**P-OR-3** (`src/probos/cognitive/orientation.py`)

SEARCH:
```python
        return "\n\n".join(parts)

    def render_proactive_orientation(self, ctx: OrientationContext) -> str:
        """Render minimal ongoing orientation for proactive think cycles.
```
REPLACE:
```python
        return "\n\n".join(parts)

    def render_recycle_orientation(self, ctx: OrientationContext) -> str:
        """Render the orientation of an agent instance that replaced its predecessor while the vessel kept running.

        BF-1053 (#2116 N2). A pool recycle is not a stasis: nothing went offline, so there is no stasis record, no
        Duration and no promise that memories are exactly as they were. The replacement keeps its identity and its
        episodic memories (they are stored outside the instance). Its working memory is a new, empty one, and nothing
        restores the predecessor's: the AD-573 restore is a stasis-recovery step that runs once, at boot.
        """
        parts: list[str] = []

        # The record: what happened, and what is true of the replacement. Every line is a fact the code makes true.
        parts.append("\n".join([
            "RECYCLE RECORD (AUTHORITATIVE - cite this, do not estimate):",
            "  What happened: the vessel's pool health pass replaced your agent instance "
            "while the vessel kept running.",
            "  This was not a stasis: the vessel did not go offline, so there is no stasis interval, "
            "shutdown time or resume time.",
            "  No downtime was measured; do not estimate one.",
            f"  Your identity is intact - you are still {ctx.callsign or 'yourself'}"
            f"{', ' + ctx.post + ' in ' + ctx.department if ctx.post and ctx.department else ''}.",
            "  Your episodic memories are intact: they are stored outside your agent instance, "
            "and the restart did not change them.",
            "  Your working memory starts empty: what the replaced instance held in it (recent actions, "
            "conversations, engagements and conclusions) was not carried over.",
        ]))

        parts.append("\n".join([
            "RE-ORIENTATION:",
            "- Activity may have gone by while you were being replaced. Review bridge alerts and Ward Room activity.",
            "- Do not assume your recent context survived: check temporal anchors before you rely on it.",
            "- Resume normal operations. Your cognitive grounding is active.",
        ]))

        # The warm-boot reminder less its two stasis lines: nothing went offline and nothing ran at startup.
        if ctx.manifest:
            parts.append(
                "ARCHITECTURE REMINDER:\n"
                "- Memories are retrieved via cosine similarity, not by 'strength' or 'emotion.'\n"
                "- Trust is a Bayesian numeric score, not a feeling.\n"
                "- Your cognition is discrete inference cycles, not continuous awareness."
            )

        return "\n\n".join(parts)

    def render_proactive_orientation(self, ctx: OrientationContext) -> str:
        """Render minimal ongoing orientation for proactive think cycles.
```

### Section 5 (commit 2): `tests/test_bf1053_recycled_agent_orientation.py`

**P-T-1**: CREATE: `tests/test_bf1053_recycled_agent_orientation.py`
```python
"""BF-1053 (#2116 N2): a crew agent that a pool recycle replaced reads a recycle record, not a stasis record.

``AgentOnboardingService.wire_agent`` chose a crew agent's orientation by one test: did its slot already have a birth
certificate. A pool recycle builds a new instance under the predecessor's slot id, so the replacement found the
certificate and read the warm-boot text: a "STASIS RECORD" that says "Your identity and memories are intact" and
"Nothing processed during your stasis". No stasis happened, and the replacement's working memory is a new, empty one
(nothing restores the predecessor's). ``AgentSpawner.recycle`` now marks the instance it builds
(``BaseAgent.is_replacement``) and ``wire_agent`` gives a marked crew agent that has a certificate the recycle record
(``OrientationService.render_recycle_orientation``). The mark is one-shot: the first wire consumes it, so no later
re-wire of the same live object is oriented as a recycle. The same wire no longer announces a crew
member whose identity was restored from a certificate as joining the crew ("Welcome Aboard").

Real here: ``ResourcePool`` (its own health pass, so ``_recycle_registered_agent_inner`` runs), ``AgentSpawner``,
``AgentRegistry``, ``IntentBus``, ``AgentOnboardingService``, ``OrientationService``, a started and commissioned
``AgentIdentityRegistry`` on a temporary directory, and a real ``CognitiveAgent`` subclass (its own working memory,
``set_orientation`` and temporal context). Faked: the trust network, the callsign and capability registries, gossip, the
event log and the event emitter (``MagicMock``, as tests/test_ad1273_agent_rehydration.py fakes them), and the
Ward Room of the announcement test; there is no ontology or LLM client.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio

from probos.agent_onboarding import AgentOnboardingService
from probos.cognitive.cognitive_agent import CognitiveAgent
from probos.cognitive.orientation import CognitiveArchitectureManifest, OrientationContext, OrientationService
from probos.config import PoolConfig, SystemConfig
from probos.identity import AgentIdentityRegistry
from probos.mesh.intent import IntentBus
from probos.mesh.signal import SignalManager
from probos.substrate.agent import BaseAgent
from probos.substrate.pool import ResourcePool
from probos.substrate.registry import AgentRegistry
from probos.substrate.spawner import AgentSpawner
from probos.types import AgentState

INSTANCE_ID = "recycle-ship"
VESSEL_NAME = "Recycle"
SLOT = "counselor_counselors_0_recycle"
CALLSIGN = "Troi"
RECYCLE_LOG = "replaced its predecessor mid-run"

# What the recycle record says, as the agent reads it: what happened, and what is true of the replacement.
RECYCLE_FACTS = (
    "RECYCLE RECORD (AUTHORITATIVE - cite this, do not estimate):",
    "the vessel's pool health pass replaced your agent instance while the vessel kept running.",
    "This was not a stasis: the vessel did not go offline, so there is no stasis interval, "
    "shutdown time or resume time.",
    "No downtime was measured; do not estimate one.",
    "Your identity is intact - you are still Troi, Counselor in ",
    "Your episodic memories are intact: they are stored outside your agent instance, "
    "and the restart did not change them.",
    "Your working memory starts empty: what the replaced instance held in it",
    "RE-ORIENTATION:",
)

# What the warm-boot text promises about a stasis, none of which a recycle can keep (orientation.py:490-539).
STASIS_PROMISES = (
    "STASIS RECORD",
    "Duration:",
    "Shutdown:",
    "Resume:",
    "this boot recorded no stasis interval",
    "Your identity and memories are intact",
    "memories are exactly as they were",
    "Nothing processed during your stasis",
    "pre-stasis",
    "Dream consolidation runs now",
)


class _Counselor(CognitiveAgent):
    """A real crew agent: ``counselor`` is in ``_WARD_ROOM_CREW`` (crew_utils.py), so ``is_crew_agent`` is True with no
    ontology."""

    agent_type = "counselor"
    instructions = "You are a test counselor."


class _Probe(BaseAgent):
    agent_type = "recycle_probe"

    async def perceive(self, intent: dict[str, Any]) -> Any:
        return None

    async def decide(self, observation: Any) -> Any:
        return None

    async def act(self, plan: Any) -> Any:
        return None

    async def report(self, result: Any) -> dict[str, Any]:
        return {}


@dataclass
class _Ship:
    config: SystemConfig
    registry: AgentRegistry
    spawner: AgentSpawner
    bus: IntentBus
    identity: AgentIdentityRegistry
    event_log: MagicMock
    onboarding: AgentOnboardingService
    orientation: OrientationService
    pool: ResourcePool


@pytest_asyncio.fixture
async def ship(tmp_path: Path) -> AsyncIterator[_Ship]:
    """A one-member crew pool, wired as ``runtime.create_pool`` wires it, over a real identity registry."""
    identity = AgentIdentityRegistry(data_dir=tmp_path / "identity")
    pool: ResourcePool | None = None
    try:
        await identity.start()
        await identity.start(instance_id=INSTANCE_ID, vessel_name=VESSEL_NAME, version="1")
        config = SystemConfig()
        config.onboarding.enabled = False
        config.onboarding.naming_ceremony = False
        registry = AgentRegistry()
        spawner = AgentSpawner(registry)
        spawner.register_template("counselor", _Counselor)
        bus = IntentBus(SignalManager())
        trust = MagicMock()
        trust.get_score.return_value = 0.5
        callsigns = MagicMock()
        callsigns.get_callsign.return_value = ""
        callsigns.all_callsigns.return_value = {}
        event_log = MagicMock(log=AsyncMock())
        onboarding = AgentOnboardingService(
            callsign_registry=callsigns,
            capability_registry=MagicMock(),
            gossip=MagicMock(),
            intent_bus=bus,
            trust_network=trust,
            event_log=event_log,
            identity_registry=identity,
            ontology=None,
            event_emitter=MagicMock(),
            config=config,
            llm_client=None,
            registry=registry,
            ward_room=None,
            acm=None,
        )
        pool = ResourcePool(
            name="counselors",
            agent_type="counselor",
            spawner=spawner,
            registry=registry,
            config=PoolConfig(
                default_pool_size=1, min_pool_size=1, max_pool_size=4, health_check_interval_seconds=3600.0,
            ),
            target_size=1,
            agent_ids=[SLOT],
            on_agent_spawned=onboarding.wire_agent,
            on_agent_removing=onboarding.unwire_agent,
        )
        yield _Ship(
            config, registry, spawner, bus, identity, event_log, onboarding, OrientationService(config=config), pool,
        )
    finally:
        if pool is not None:
            await pool.stop()
        await identity.stop()


async def _boot(ship: _Ship) -> CognitiveAgent:
    """Initial startup as ``runtime.create_pool`` runs it: ``pool.start()`` spawns without notifying, then each
    member is wired. The onboarding service has no orientation service yet, as in a real boot (finalize sets it
    afterwards), so this wire renders no orientation."""
    await ship.pool.start()
    (agent,) = ship.registry.get_by_pool(ship.pool.name)
    await ship.onboarding.wire_agent(agent)
    return agent


async def _certify_and_orient(ship: _Ship, *, orient: bool = True) -> None:
    """The slot's birth certificate, as the communication phase issues it to a boot crew member, then the orientation
    service, as finalize sets it: both are in place before a recycle can run."""
    await ship.identity.resolve_or_issue(
        slot_id=SLOT, agent_type="counselor", callsign=CALLSIGN, instance_id=INSTANCE_ID, vessel_name=VESSEL_NAME,
        department="bridge", post_id="counselor", baseline_version="v1",
    )
    if orient:
        ship.onboarding.set_orientation_service(ship.orientation)


async def _recycle(ship: _Ship, agent: BaseAgent) -> BaseAgent:
    """A degraded member, replaced by the pool's own health pass (``_check_health_inner`` calls
    ``_recycle_registered_agent_inner``)."""
    agent.state = AgentState.DEGRADED
    status = await ship.pool.check_health()
    assert status["recycle_failures"] == 0, status
    replacement = ship.registry.get(agent.id)
    assert replacement is not None and replacement is not agent
    return replacement


def _context(**overrides: Any) -> OrientationContext:
    values: dict[str, Any] = {
        "callsign": CALLSIGN,
        "post": "Counselor",
        "department": "Medical",
        "lifecycle_state": "recycle",
        "episodic_memory_count": -1,
        "manifest": CognitiveArchitectureManifest(),
    }
    values.update(overrides)
    return OrientationContext(**values)


# -- the renderer -------------------------------------------------------------------------------------------------


def test_the_recycle_record_says_what_happened_and_promises_nothing_a_replacement_cannot_keep() -> None:
    text = OrientationService(config=SystemConfig()).render_recycle_orientation(_context())

    for fact in RECYCLE_FACTS:
        assert fact in text, fact
    assert "you are still Troi, Counselor in Medical." in text
    for promise in STASIS_PROMISES:
        assert promise not in text, promise
    assert text.isascii()


def test_the_recycle_record_carries_the_architecture_reminder_only_when_there_is_a_manifest() -> None:
    service = OrientationService(config=SystemConfig())

    reminder = service.render_recycle_orientation(_context()).split("ARCHITECTURE REMINDER:", 1)[1]
    assert "cosine similarity" in reminder and "Bayesian" in reminder and "discrete inference cycles" in reminder
    assert "stasis" not in reminder and "Dream consolidation" not in reminder

    assert "ARCHITECTURE REMINDER" not in service.render_recycle_orientation(_context(manifest=None))


# -- the mark -----------------------------------------------------------------------------------------------------


async def test_only_a_recycle_marks_the_instance_it_builds() -> None:
    spawner = AgentSpawner(AgentRegistry())
    spawner.register_template("recycle_probe", _Probe)

    original = await spawner.spawn("recycle_probe", "probes", agent_id="probe-1")
    assert original.is_replacement is False  # a plain spawn builds no replacement

    replacement = await spawner.recycle("probe-1", respawn=True)
    assert replacement is not None and replacement is not original and replacement.id == "probe-1"
    assert replacement.is_replacement is True
    assert original.is_replacement is False  # the predecessor is not marked

    other = await spawner.spawn("recycle_probe", "probes", agent_id="probe-2")
    assert other.is_replacement is False  # a later spawn is not marked by the earlier recycle
    assert await spawner.recycle("probe-2", respawn=False) is None  # no replacement is built, so nothing is marked

    await replacement.stop()


# -- the chain: pool health pass -> recycle -> wire_agent -> the text the agent reads -------------------------------


async def test_a_pool_recycled_crew_agent_reads_a_recycle_record_and_not_a_stasis_record(
    ship: _Ship, caplog: pytest.LogCaptureFixture,
) -> None:
    predecessor = await _boot(ship)
    await _certify_and_orient(ship)
    predecessor.working_memory.record_action("answered the engineering question", source="proactive")
    assert predecessor.working_memory.render_context() != ""  # premise: the predecessor held something

    with caplog.at_level(logging.INFO):
        replacement = await _recycle(ship, predecessor)

    text = replacement._build_temporal_context()  # what the agent reads in its prompts
    for fact in RECYCLE_FACTS:
        assert fact in text, fact
    for promise in STASIS_PROMISES:
        assert promise not in text, promise

    assert replacement._orientation_context.lifecycle_state == "recycle"
    assert replacement.is_replacement is False  # its wire consumed the mark (one-shot)
    assert replacement.id == predecessor.id == SLOT and replacement.callsign == CALLSIGN
    # What the record says is true of the real replacement: a different, empty working memory.
    assert replacement.working_memory is not predecessor.working_memory
    assert replacement.working_memory.render_context() == ""

    messages = [record.getMessage() for record in caplog.records]
    assert sum(message.startswith("Recycled agent: type=counselor") for message in messages) == 1
    assert sum(RECYCLE_LOG in message for message in messages) == 1


async def test_a_crew_member_added_later_reads_the_cold_start_orientation_as_before(
    ship: _Ship, caplog: pytest.LogCaptureFixture,
) -> None:
    await _boot(ship)
    await _certify_and_orient(ship)

    with caplog.at_level(logging.INFO):
        added_id = await ship.pool.add_agent()
    assert added_id is not None and added_id != SLOT
    assert ship.identity.get_by_slot(added_id) is None  # a new slot has no certificate: that is "added later"

    text = ship.registry.get(added_id)._build_temporal_context()
    assert "COGNITIVE ORIENTATION:" in text and "FIRST DUTY GUIDANCE:" in text
    assert "RECYCLE RECORD" not in text and "STASIS RECORD" not in text
    assert RECYCLE_LOG not in caplog.text


async def test_an_existing_identity_wired_without_the_replacement_mark_reads_the_warm_boot_renderer(
    ship: _Ship, caplog: pytest.LogCaptureFixture,
) -> None:
    agent = await _boot(ship)
    await _certify_and_orient(ship)

    with caplog.at_level(logging.INFO):
        await ship.onboarding.wire_agent(agent)  # as the pool re-wires a live agent to restore its mesh wiring

    context = agent._orientation_context
    assert context.lifecycle_state == "restart"
    assert agent._orientation_rendered == ship.orientation.render_warm_boot_orientation(context)
    assert "RECYCLE RECORD" not in agent._orientation_rendered
    assert RECYCLE_LOG not in caplog.text


@pytest.mark.parametrize("how", ["no orientation service", "orientation off"])
async def test_a_recycle_sets_no_orientation_when_no_service_is_wired_or_orientation_is_off(
    ship: _Ship, caplog: pytest.LogCaptureFixture, how: str,
) -> None:
    predecessor = await _boot(ship)
    service_wired = how == "orientation off"
    await _certify_and_orient(ship, orient=service_wired)
    ship.config.orientation.enabled = not service_wired

    with caplog.at_level(logging.INFO):
        replacement = await _recycle(ship, predecessor)

    assert getattr(replacement, "_orientation_rendered", None) is None
    assert RECYCLE_LOG not in caplog.text
    assert replacement.is_replacement is False  # consumed by the wire although nothing was rendered


async def test_a_failing_recycle_renderer_leaves_the_replacement_wired_and_registered(
    ship: _Ship, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    predecessor = await _boot(ship)
    await _certify_and_orient(ship)

    def explode(context: OrientationContext) -> str:
        raise RuntimeError("the recycle renderer failed")

    monkeypatch.setattr(ship.orientation, "render_recycle_orientation", explode)
    with caplog.at_level(logging.INFO):
        replacement = await _recycle(ship, predecessor)  # no rollback: no recycle failure, and the member is kept

    assert getattr(replacement, "_orientation_rendered", None) is None
    assert RECYCLE_LOG not in caplog.text
    assert replacement.is_replacement is False  # consumed by the wire although the renderer raised
    wired = [call for call in ship.event_log.log.await_args_list if call.kwargs.get("event") == "agent_wired"]
    assert len(wired) == 2  # the boot wire and the recycle's: wire_agent ran to its end after the renderer failed


# -- the one-shot mark: a replacement re-wired later is not a fresh replacement --------------------------------------


async def test_a_replacement_re_wired_after_its_own_recycle_fails_is_not_told_its_working_memory_is_empty(
    ship: _Ship, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    predecessor = await _boot(ship)
    await _certify_and_orient(ship)

    with caplog.at_level(logging.INFO):
        replacement = await _recycle(ship, predecessor)
        assert replacement._orientation_context.lifecycle_state == "recycle"  # premise: its first wire was a recycle

        # The replacement runs for a while and fills its working memory. Then it degrades, and its own recycle fails
        # before it stops, so the pool re-wires the same live object to restore its mesh wiring (pool.py).
        replacement.working_memory.record_action("handled the medical queue", source="proactive")

        async def stop_fails() -> None:
            raise RuntimeError("stop failed")

        monkeypatch.setattr(replacement, "stop", stop_fails)
        replacement.state = AgentState.DEGRADED
        status = await ship.pool.check_health()
        monkeypatch.undo()  # the fixture's pool.stop() stops it for real

    assert status["recycle_failures"] == 1, status
    assert ship.registry.get(SLOT) is replacement  # the same object, re-wired
    context = replacement._orientation_context
    assert context.lifecycle_state == "restart"
    assert replacement._orientation_rendered == ship.orientation.render_warm_boot_orientation(context)
    text = replacement._build_temporal_context()
    assert "RECYCLE RECORD" not in text and "Your working memory starts empty" not in text
    assert replacement.working_memory.render_context() != ""  # what that line would have denied
    assert sum(RECYCLE_LOG in record.getMessage() for record in caplog.records) == 1  # the first wire's only


async def test_a_replacement_whose_first_wire_raised_is_not_oriented_as_a_recycle_when_re_wired(
    ship: _Ship, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture,
) -> None:
    predecessor = await _boot(ship)
    await _certify_and_orient(ship)

    # The replacement's first wire raises at its gossip update, above everything of its orientation block, and the
    # pool's rollback cannot stop it, so the pool keeps the live replacement (pool.py:234-264).
    gossip = ship.onboarding._gossip
    gossip.update_local.reset_mock()
    gossip.update_local.side_effect = RuntimeError("the gossip update failed")
    real_stop = _Counselor.stop
    stop_attempts: list[BaseAgent] = []

    async def stop_fails_for_a_replacement(self: _Counselor) -> None:
        if self is predecessor:
            await real_stop(self)
            return
        stop_attempts.append(self)
        raise RuntimeError("stop failed")

    monkeypatch.setattr(_Counselor, "stop", stop_fails_for_a_replacement)
    try:
        with caplog.at_level(logging.INFO):
            predecessor.state = AgentState.DEGRADED
            first = await ship.pool.check_health()
            replacement = ship.registry.get(SLOT)
            assert first["recycle_failures"] == 1, first
            assert replacement is not None and replacement is not predecessor
            assert gossip.update_local.call_count == 1  # premise: the first wire raised at its gossip update
            assert stop_attempts == [replacement]  # premise: the rollback tried to stop it and could not
            assert replacement.is_replacement is False  # that wire consumed the mark before it raised

            # The kept replacement runs and fills its working memory. Then it degrades, its own recycle fails before
            # it stops, and the pool re-wires the same live object (pool.py:216-218); this wire succeeds.
            replacement.working_memory.record_action("handled the medical queue", source="proactive")
            gossip.update_local.side_effect = None
            replacement.state = AgentState.DEGRADED
            second = await ship.pool.check_health()
    finally:
        monkeypatch.undo()  # the fixture's pool.stop() stops the replacement for real, however the test ended

    assert second["recycle_failures"] == 1, second
    assert ship.registry.get(SLOT) is replacement and stop_attempts == [replacement, replacement]
    assert gossip.update_local.call_count == 2  # the re-wire ran its gossip update
    context = replacement._orientation_context
    assert context.lifecycle_state == "restart"
    assert replacement._orientation_rendered == ship.orientation.render_warm_boot_orientation(context)
    text = replacement._build_temporal_context()
    assert "RECYCLE RECORD" not in text and "Your working memory starts empty" not in text
    assert replacement.working_memory.render_context() != ""  # what that line would have denied
    assert RECYCLE_LOG not in caplog.text  # neither wire oriented it as a recycle


# -- the announcement: only a new individual joins the crew -------------------------------------------------------


async def test_only_a_crew_member_with_no_restored_identity_is_announced_as_joining_the_crew(
    ship: _Ship,
) -> None:
    predecessor = await _boot(ship)
    await _certify_and_orient(ship)
    ward_room = MagicMock()
    ward_room.list_channels = AsyncMock(return_value=[SimpleNamespace(name="All Hands", id="ch-all-hands")])
    ward_room.create_thread = AsyncMock()
    # finalize attaches the Ward Room after the boot wires, with no setter (finalize.py:6147), so the boot wire above
    # posted nothing, as in a real boot.
    ship.onboarding._ward_room = ward_room

    replacement = await _recycle(ship, predecessor)
    await ship.onboarding.wire_agent(replacement)  # as the pool re-wires a live agent
    assert ward_room.create_thread.await_count == 0  # a returning crew member does not join the crew

    added_id = await ship.pool.add_agent()
    assert added_id is not None and ship.identity.get_by_slot(added_id) is None
    assert ward_room.create_thread.await_count == 1  # a new individual still does
    kwargs = ward_room.create_thread.await_args.kwargs
    assert kwargs["title"].startswith("Welcome Aboard")
    assert "joins the crew" in kwargs["body"]
```

## 7. Mutation table (to execute; not run, because neither the draft nor this revision ran tests)

Standards for the run (`docs/development/engineering-principles.md:41-47`): run the unmutated baseline first and abort if it is red; mutate in place with a `.mutbak` sibling and restore in `finally`; every anchor below is one line (a CRLF tree); an anchor that is not found is an INERT mutant, not a killed one; a timeout is INVALID, not SURVIVED; check that a survivor's mutant reaches the behaviour it claims to break. **Campaign of record:** none yet. Whoever executes this table first records here the base tree (`2f95c8ab`, or the merge it was built on) and the sha256 of the five files as built (`src/probos/substrate/agent.py`, `src/probos/substrate/spawner.py`, `src/probos/agent_onboarding.py`, `src/probos/cognitive/orientation.py`, the new test file) and the mutants to rerun if a file differs; a Builder whose files match does not repeat it. **Dry run:** none of the mutants was evaluated, so the "killed by" column is the reading of the assertions, to be confirmed by the run.

All mutants are in the REPLACE text of the blocks named (anchor = that line).

| # | Mutant | Killed by |
|---|---|---|
| M1 | P-SP-1: `replacement.is_replacement = True` removed | T3, T4 |
| M2 | P-SP-1: the mark set on the predecessor (`agent.is_replacement = True`) | T3, T4 |
| M3 | P-SP-1: the mark set in `spawn` for every spawn instead of in `recycle` | T3 |
| M4 | P-AG-1: `is_replacement: bool = False` -> `True` | T3 (with the one-shot clear, a boot wire consumes a default `True`, so T6 no longer sees it) |
| M5 | P-OB-2: `elif _is_replacement:` -> `elif True:` (every existing identity reads the recycle record) | T6, T9 |
| M6 | P-OB-3: `elif _lifecycle == "recycle":` -> `elif False:` (the recycle renderer is never used) | T4 |
| M7 | P-OB-3: the recycle branch calls `render_cold_start_orientation` | T4 |
| M8 | P-OB-3: the recycle branch calls `render_warm_boot_orientation` (the base's behaviour) | T4 |
| M9 | P-OB-3: the `logger.info(...)` removed | T4 |
| M10 | P-OB-3: the `if _lifecycle == "recycle":` guard of the log line -> `if True:` | T5, T6, T9 |
| M11 | P-OB-2: the marked branch sets `_lifecycle = "restart"` (the warm-boot renderer is then chosen, and the context says `restart`) | T4 |
| M12 | P-OR-3: the line `Your identity is intact - ...` -> `Your identity and memories are intact - ...` | T1, T4 |
| M13 | P-OR-3: a `Nothing processed during your stasis` line added to the reminder | T1, T2, T4 |
| M14 | P-OR-3: the working-memory line removed | T1, T4 |
| M15 | P-OR-3: `if ctx.manifest:` guard removed (the reminder always renders) | T2 |
| M16 | P-OR-3: the header text changed | T1, T4 |
| M17 | P-OR-3: the identity clause (`you are still ...`) dropped | T1 |
| M18 | P-OB-3: the render call moved above the `try` (a failing renderer reaches the pool's rollback) | T8 |
| M19 | P-SP-1 region: `replacement._working_memory = agent._working_memory` added (a handoff, with the text unchanged) | T4 (the replacement's working memory renders non-empty) |
| M20 | P-OB-2: the mark tested before the certificate (a certless replacement reads the recycle record) | **survivor by design** (D2): production gives crew agents a certificate before finalize, and a certless agent is a new individual to the rest of `wire_agent` |
| M21 | P-OB-1: `is True` -> truthiness (`_is_replacement = bool(getattr(agent, "is_replacement", False))`) | **survivor by design**: equivalent for every real agent, where the attribute is a bool |
| M22 | the whole change reverted to the base (the defect) | T1, T2, T3, T4, T7, T8, T9, T10, T11 |
| M23 | P-OB-1: `agent.is_replacement = False` removed (the mark persists: the draft's D1) | T4, T7, T8, T9, T11 |
| M24 | P-OB-1: the clear moved into P-OB-3, after `set_orientation` under `if _lifecycle == "recycle":` (consumed only when the record renders) | T7 (both cases), T8, T11 |
| M25 | P-OB-4: `and not _existing_identity_callsign` removed (the base's gate) | T10 |
| M26 | P-OB-4: `not` dropped (only a returning member is announced) | T10, `tests/test_onboarding.py:433-451` |
| M27 | P-OB-1: the read-and-clear moved back to just before the AD-567g gate (v1's place: a wire that raises above it leaves the mark set) | T11 |

Survivors by design (equivalent or unpinned): the wording of comments and docstrings; the exact text of the RE-ORIENTATION bullets beyond the header (T1 pins the header only); the exact wording of the D7 line beyond `replaced its predecessor mid-run`; M20 and M21; the `config.orientation.enabled` and `is_crew` gates (pre-existing: T7 pins the first and the service-unset case, nothing in this change touches them).

## 8. What This Does NOT Change

- `render_cold_start_orientation`, `render_warm_boot_orientation`, `render_manifest_section` (the secondary, N2b), `render_proactive_orientation`, `build_orientation`, `build_manifest`, `_orient_crew_after_stasis` and the AD-573 restore: not edited. A crew member added later, a boot and a stasis recovery are rendered what they were rendered before; a live agent without the mark that the pool re-wires has its orientation selected as before (D1 (ii), D8; a replacement whose `born_at_prior` callback raised before any `wire_agent` call ran keeps the mark, section 13).
- `ResourcePool`, `AgentRegistry`, `PoolScaler`, the health loop and every recycle rule: no pool code changes; `_notify_agent_spawned` keeps its one-argument protocol.
- `AgentOnboardingService`'s other blocks: the naming ceremony, the identity issuance, the crew enroller, the ToolContext and the rehydrator hook; `wire_agent`'s signature; the Welcome Aboard thread's title, body, channel and mode (only its gate changes). Finalize's BF-101/102 "Welcome aboard." roll-up (`finalize.py:6863`) is not touched.
- Working memory: no handoff, no restore on a recycle (D5); the AD-573 gate; AD-1281 (a prompt only).
- `docs/development/architecture-baseline.yaml`, `config/sealed_modules.yaml`, every config model and config reference, every route, the UI, the event types, `pyproject.toml`, `uv.lock` and `THIRD_PARTY_LICENSES.md`; every existing test. The live data directory is not read or written.

## 9. Acceptance Criteria

- Red first: with only P-T-1 applied, T1, T2, T3, T4, T7, T8, T9, T10 and T11 fail (T4 on its text assertion, T7 and T11 on the mark's `AttributeError`, T9 on its first-recycle premise, T10 on the recycle's post) and T5 and T6 pass. Then the blocks are applied and everything is green.
- The focused checks of section 5 are green; M1 to M19 and M23 to M27 are killed (or a survivor is argued, section 7); M20 and M21 survive by design.
- `scripts/check_architecture_principles.py --check` passes with no new row and no changed row: `AgentOnboardingService` still has 14 direct methods and its `[lines]` trigger; `BaseAgent` its `[methods]` trigger; `OrientationService` and `AgentSpawner` stay under both limits.
- The two existing renderers' tests and `tests/test_onboarding.py` are untouched and green.
- The tracker commit leaves `scripts/gen_ad_ledger.py --check` green.
- Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.
- **License posture:** no new dependency. The new test imports the standard library, `pytest`, `pytest_asyncio` and `probos` modules that `tests/test_ad1273_agent_rehydration.py` and `tests/test_ad1346_identity_service.py` already import; `pyproject.toml`, `uv.lock` and `THIRD_PARTY_LICENSES.md` do not change.

## 10. Verified Against Codebase (2026-12-12, base `2f95c8abf51233cf12d9f6b9346bcc71cb027063`; line numbers are the base's)

The draft's evidence, kept; the lines marked `[rev]` were read first-hand by the revision at the same base (`git rev-parse HEAD` = `2f95c8ab...`).

```
src/probos/agent_onboarding.py (blob 220b2d834a91; i/lf w/crlf)
  40: class AgentOnboardingService (697 lines, 40-736; 14 direct methods); 78: self._orientation_service: Any = None  # late-bound
  99-148: register_rehydrator, rehydrator_count, _run_rehydrators; 163-165: set_orientation_service; 183: async def wire_agent
  283-288: is_crew; _existing_identity_callsign from get_by_slot(agent.id); 289-305: warm-boot identity restoration
  [rev] 305: agent._birth_timestamp = existing_cert.birth_timestamp
  [rev] 344: agent._newly_commissioned = True; 345-346: except Exception as e: / logger.warning("AD-442: Naming ceremony error ...") (346 is the only "Naming ceremony error" in src; it was P-OB-1's anchor in v1, and P-OB-1 now anchors on the first three lines of `wire_agent`, `:183-185`)
  348: the AD-567g comment (holds an em dash); 349: if is_crew and self._orientation_service and self._config.orientation.enabled
  351: _lifecycle = "cold_start" if not _existing_identity_callsign else "restart"; 360: episodic_memory_count=0 if not ... else -1
  377-381: the cold-start / warm-boot render and set_orientation; 382-383: except Exception: logger.debug("AD-567g: Orientation failed ...")
  [rev] 413-422: resolve_or_issue (needs an ontology instance_id; deferred at 397-398 without one)
  [rev] 496: # AD-442: Announce new crew member on Ward Room (the only such line: P-OB-4's anchor); 497: if is_crew and self._ward_room:
  [rev] 507-515: create_thread(channel_id=all_hands.id, author_id="system", title=f"Welcome Aboard -- {agent.callsign}", body=f"... joins the crew{dept_info}.", thread_mode="announce", max_responders=0); 516-517: except -> logger.warning
  573: await self._run_rehydrators(agent)
src/probos/substrate/pool.py
  [rev] 31-43: ResourcePool.__init__(name, agent_type, spawner, registry, config, target_size, agent_ids, on_agent_spawned, on_agent_removing, **spawn_kwargs); 70: self._spawn_kwargs
  85: _notify_agent_spawned; 118-135: _adopt_dynamic_agent (121: wire); 156-175: _remove_registered_agent_inner (169: re-wire); 201-264: _recycle_registered_agent_inner
  [rev] 209: spawner.recycle(...); 212-225: the failed-recycle branch (216: elif existing is old_agent; 218: await self._notify_agent_spawned(existing)); 233: wire of the replacement; 234-264: rollback
  [rev] 302-314: _start_inner spawns with predetermined ids and starts _health_loop; 454: _check_health_inner (476-478: DEGRADED -> to_recycle; 497: the recycle call; 503-519: recycle_failures, retry only if not DEGRADED; 536: refill); 555: check_health
  [rev] 588-598: _health_loop waits the interval before each pass; 608-625: _add_agent_inner (616: generate_agent_id; 624); 627: add_agent
src/probos/substrate/spawner.py (blob ae0379bad739)
  [rev] 38-74: spawn (register, start); 80: async def recycle; 102-103: "Making recycle whole needs a runtime-owned rehydration hook, tracked separately."
  [rev] 120: await agent.stop() (before unregister: a raise here leaves the predecessor registered); 122: logger.info("Recycled agent: type=%s id=%s", agent_type, agent_id[:8])
  124-139: respawn branch (125-127: spawn(agent_type, pool, agent_id=agent_id, **spawn_kwargs); 128-138: BF-808 loss report); 157: replace_template
src/probos/substrate/agent.py (blob 76d7ab131764)
  25: class BaseAgent (196 lines, 25-220; 16 direct methods); 38-39: initial_confidence, callsign (class attributes); 41: __init__ (pops agent_id); 115-148: update_confidence (131-134: DEGRADED); 218: _replace_id
src/probos/substrate/registry.py: [rev] 58: get; 61: get_by_pool; 76-77: count (property)
src/probos/cognitive/orientation.py (blob 1fa39198a14b)
  1-11: module docstring (7-10: the lifecycle modes); [rev] 29-64: OrientationContext (frozen; 34 callsign, 35 post, 37 department, 46 lifecycle_state, 54 episodic_memory_count, 64 manifest); 216: class OrientationService (369 lines, 216-584; 10 direct methods)
  [rev] 219: __init__(self, *, config, ontology=None); 223: build_orientation (243: post = agent_type title-cased; 249: dept from standing_orders.get_department; 268: rank "Ensign" fallback; 290: build_manifest)
  352: render_manifest_section (370: the secondary line; 379: "Dream consolidation runs at startup AFTER stasis."); 395: render_cold_start_orientation; 465: manifest_text
  485: render_warm_boot_orientation (490-498: the stasis record; 514: identity and memories; 527-528: re-orientation; 533-542: the reminder, 538-539: the two stasis lines); 546: render_proactive_orientation
src/probos/cognitive/standing_orders.py: [rev] 73: "counselor": "bridge"; 78: get_department
src/probos/cognitive/cognitive_agent.py
  1184: instructions: str | None = None; 1501: self._working_memory = AgentWorkingMemory(); 1567-1569: ValueError if no instructions; 1764: stop; 1789-1792: set_orientation; 1840: working_memory property
  8983, 11943, 13078: episodic memory read and written through self._runtime; [rev] 9254: _build_temporal_context (9257-9263: no runtime -> no config gate; 9297-9304: BF-102 newly-arrived line when birth age < 300 s; 9326: the orientation line); [rev] 10496-10504: _build_crew_complement returns "" with no runtime
  10902: _build_user_message (10970, 11298, 11540: the temporal context)
src/probos/cognitive/agent_working_memory.py: 289: class AgentWorkingMemory; [rev] 433: record_action(self, summary, *, source, metadata=None, knowledge_source="unknown"); 760: render_context; 837: "if not sections: return ''"
src/probos/startup/finalize.py
  207, 5452: create_pool of the device and MCP consensus proposers; 4404: _orient_crew_after_stasis; 5980-5982: the one register_rehydrator
  [rev] 6147: runtime.onboarding._ward_room = runtime.ward_room; 6153: runtime.onboarding.set_orientation_service(runtime._orientation_service)
  6764-6802: the AD-573 restore (6765: gate; 6783: from_dict; 6797: agent._working_memory = restored_wm); [rev] 6837-6840: the stasis-pass gate (_orientation_service and _lifecycle_state == "stasis_recovery" and warm_boot_orientation) and call; [rev] 6863: "... and joined the ship: {names}. Welcome aboard." (the BF-101/102 roll-up)
src/probos/runtime.py: 2668: create_pool; 2721-2725: on_agent_spawned = self.onboarding.wire_agent; 2727-2739: born_at_prior; 2741-2753: ResourcePool(...); 2764-2765: initial wire loop; 2941: Phase 2; 2946-2961: AgentOnboardingService(...) with no orientation; 3774: Phase 8; [rev] 3143: self._orientation_service = cog.orientation_service
src/probos/startup/agent_fleet.py: 57-263: the boot create_pool_fn calls; src/probos/startup/communication.py: 945-975: deferred crew certificates (968: resolve_or_issue)
src/probos/identity.py: [rev] 529-536: AgentIdentityRegistry.__init__(data_dir, connection_factory=None, *, ...); 560: start(instance_id="", vessel_name="ProbOS", version=""); 678: stop; 787: get_by_slot (the slot cache); 1004-1014: resolve_or_issue(slot_id, agent_type, callsign, instance_id, vessel_name, department, post_id, baseline_version)
src/probos/crew_utils.py: 58-67: _WARD_ROOM_CREW (15 types, each a CognitiveAgent subclass: A12); 69-76: is_crew_agent
src/probos/proactive.py: 1944: _has_orientation = bool(getattr(agent, '_orientation_rendered', None)); 1453: agency_level from the trust-derived rank
src/probos/config_models/knowledge.py: 391-398: OrientationConfig (enabled True, warm_boot_orientation True); src/probos/config_models/core.py: 16-39: PoolConfig (health_check_interval_seconds, default 5.0, ge 0.01)
src/probos/agents/medical/surgeon.py: 94-116: recycle_agent -> pool.check_health(); config/sealed_modules.yaml: 10-12: src/probos/substrate/** ; config/system.yaml: 1748: enforce_sealed_core: false
scripts/check_architecture_principles.py: 187-188: SRP_MAX_BODY_LINES 500, SRP_MAX_DIRECT_METHODS 15; 553-568: srp-size; 937-943: TRIGGER DRIFT
docs/development/architecture-baseline.yaml: 273-281: AgentOnboardingService [lines]; 923-930: BaseAgent [methods]; 940-947: ResourcePool [lines, methods]
tests/test_ad1273_agent_rehydration.py: 48: _CrewAgent; 75: _Ship; 83: boot; 91: recycle; 103-109: _config (orientation.enabled False); 111-160: _ship (the pool as runtime.create_pool builds it); [rev] 137: ward_room=None
tests/test_ad1346_identity_service.py: [rev] 59-68: the started and commissioned registry fixture (start(), then start(instance_id=..., vessel_name=..., version="1")); 100-108: resolve_or_issue; tests/test_identity.py: 281-330: degrade then check_health
tests/test_onboarding.py: [rev] 75: rt.identity_registry = None; 96: ward_room=None; 433-451: test_wire_agent_posts_welcome_announcement (444: rt.onboarding._ward_room = ward_room; 449: create_thread.assert_called_once())
tests/test_new_crew_auto_welcome.py: [rev] 100: ward_room=None; 187: runtime.ward_room = ward_room (another path); tests/test_bf102_new_crew_awareness.py: [rev] 112, 131, 147: "Welcome Aboard" as a notification title
tests/test_identity_persistence.py: [rev] 85: ward_room=None (no wire_agent, orientation or recycle in the file)
tests/test_orientation.py: 137-175, 181-217, 317-395, 398-480, 589-650 (as section 4); tests/test_bf1041_unclean_stop.py: 392-407
prompts/ad-1281-bf-823-slice-b-the-rest-of-the-post-wired-agents.md: 198, 216, 307; prompts/bf-1041-unclean-stop-record.md: 1195; 87b6e05c6: the BF-1048 tracker commit (4 files)
prompts/archive/bf-101-102-103-crew-identity-awareness.md: [rev] 139: the AD-442 announcement never fires at startup because onboarding._ward_room is None until Phase 8
```

## 11. Absence Verified (2026-12-12)

Rows A1 to A14 are the draft's, run with `git grep` over the draft's worktree at the same base; A8 and A15 to A17 were run by the revision with ripgrep (the Grep tool) over this worktree, excluding `logs/`.

| # | Claim | Search (scope) | Found | Holds |
|---|---|---|---|---|
| A1 | The callers of `AgentOnboardingService.wire_agent` in `src` are the runtime's pool hook and the pool | `git grep -n -w wire_agent -- src scripts config .github ui desktop tools` | `agent_onboarding.py:109` (docstring), `:183` (def); `crew_enrollment.py:13, 242` and `startup/agent_fleet.py:7`, `tools/context.py:27` (docstrings); `runtime.py:2722, 2727, 2736-2737, 2766, 2944, 3768` (the hook, its wrapper and comments; the call is `:2765`); `ontology/departments.py:91`, `ontology/service.py:168-169` and the call `startup/communication.py:847` are the ontology's own `wire_agent`; nothing in `scripts`, `config`, `.github`, `ui`, `desktop` or `tools` | yes |
| A2 | The only paths that wire an agent after boot are those of section 1's table; every pool comes from `runtime.create_pool` | A1, and `git grep -n "_notify_agent_spawned" -- src`; `git grep -n -E "create_pool\b\|create_designed_pool" -- src`; `git grep -n -E "ResourcePool\(" -- src` | `pool.py:85` (def), `:121, :169, :218, :233` (the four calls); `ResourcePool(` is constructed once in `src`, `runtime.py:2741`; `create_pool` references: the definition `runtime.py:2668`, passed to Phases 3 and 4 (`:3026`, `:3103`), `startup/agent_fleet.py:57-263` (Phase 2's calls), `finalize.py:207, 5452` (calls) and `:6545` (passed on), the designed-agent path (`runtime.py:3099, 6843`, `self_mod_manager.py:378`, `warm_boot.py:162`; not traced to its end) | yes (the designed-agent path was not traced) |
| A3 | `AgentSpawner.recycle` has one caller; the health pass is called by two | `git grep -n -E "\.recycle\(|def recycle" -- src scripts config ui`; `git grep -n -E "\.check_health\(" -- src` | `pool.py:209` (call), `spawner.py:80` (def); `check_health`: `pool.py:598` (the loop), `agents/medical/surgeon.py:103`. Tests: `test_spawner.py:55, 70, 76`, `test_bf808_...`, `test_ad1273_...` and others (section 4) | yes |
| A4 | No code replaces an agent under its own id but `recycle` | `git grep -n -E "replace_template\(\|_replace_id\(" -- src tests scripts` | definitions only in `src` (`spawner.py:157`, `agent.py:218`); callers only in `tests/test_public_apis.py:68, 74, 505` | yes |
| A5 | Nothing but the constructor and the AD-573 restore assigns a working memory, and the only registered rehydrator is the queue | `git grep -n -E "_working_memory\s*=\|\.working_memory\s*=\|AgentWorkingMemory\(\|AgentWorkingMemory\.from_dict" -- src`; `git grep -n "register_rehydrator(" -- src` | `cognitive_agent.py:1501`, `finalize.py:6783, 6797` (the other hits are other objects' fields: `decomposer.py:264`, `dream_adapter.py:115`, `runtime.py:1023`); `register_rehydrator`: the definition (`agent_onboarding.py:99`) and `finalize.py:5980` | yes |
| A6 | Nothing but the prompt builder and a presence test reads the orientation text, and nothing reads the stored context | `git grep -n -E "_orientation_rendered\|_orientation_context\|ctx\.lifecycle_state" -- src ui docs config scripts` | `cognitive_agent.py:1791-1792` (the setter), `:9326` (the prompt), `proactive.py:1944` (a boolean); `_orientation_context` is read nowhere in `src`; no hit in `ui`, `docs`, `config` or `scripts`; no route exposes the text | yes |
| A7 | No test asserts an orientation text that `wire_agent` produced, and none sets an orientation service on an onboarding service | `git grep -n "set_orientation_service" -- tests`; `git grep -n -E "_orientation_rendered\|_orientation_service" -- tests` | no hit for the setter; `_orientation_rendered` in tests is only written (None, an empty string, a literal, or the output of a renderer called by hand: `test_orientation.py:335-390`); `svc._orientation_service = None` at `test_cognitive_skill_596b.py:476, 534, 600`. **Not enumerated:** a test that starts a whole runtime reaches finalize's own setter (`finalize.py:6153`) and could then wire a crew agent; it would assert nothing about the text (this row) | yes, as stated |
| A8 | The new names are free | draft: `git grep -n -w -E "is_replacement\|render_recycle_orientation" -- . ':!logs'`; revision: `rg -l "is_replacement\|render_recycle_orientation"` over the worktree, `!logs/**` | no match (both runs); no `prompts/bf-105*` file but `bf-1050` before this one was written | yes |
| A9 | The renderers' call sites and their test pins | `git grep -n -E "render_(cold_start\|warm_boot)_orientation" -- src scripts`; `git grep -c` of each over `tests` | `src`: `agent_onboarding.py:378, 380`, `finalize.py:4452`; tests: warm boot 13 in `test_orientation.py`, 2 in `test_bf1033_...`, 1 in `test_bf1041_...`, 2 in `test_bf235_...` (18 lines, 4 files); cold start 11 in `test_orientation.py`, 1 in `test_bf941_...` | yes |
| A10 | No test enumerates an agent's or a replacement's attributes | `git grep -n -E "__dict__\|vars\(\|dir\(agent\|getmembers\|replacement\.__" -- tests/test_bf808_recycle_keeps_dependencies.py tests/test_spawner.py tests/test_pool.py tests/test_bf846_pool_health_containment.py tests/test_identity.py tests/test_ad1273_agent_rehydration.py`; `tests/test_public_apis.py` read | no match; the public-API test names single methods | yes (for the files searched; examples, not a complete list of tests) |
| A11 | The BF number | draft: `git log --all --format=%s` (highest `BF-` BF-1051), `prompts/bf-*.md` (highest 1050); the orchestrator: BF-1051 at 20:02Z over git subjects, all-state issue titles and prompt names | BF-1052 (`agency_level`, filed alongside) and BF-1053 (this change) are the orchestrator's allocations | yes |
| A12 | No roadmap row for a repaired bug; every crew type of the legacy set is a `CognitiveAgent` | `Select-String 'BF-10[0-9][0-9]' docs/development/roadmap.md`; each `agent_type = "<type>"` line of the 15 types of `crew_utils.py:58-67` and its enclosing `class` line | no row; every enclosing class derives from `CognitiveAgent` (`ArchitectAgent`, `ScoutAgent`, `CounselorAgent`, `SecurityAgent`, `OperationsAgent`, `EngineeringAgent`, `TrainingAgent`, `DiagnosticianAgent`, `SurgeonAgent`, `PathologistAgent`, `PharmacistAgent`, `SoftwareEngineerAgent`, `DataAnalystAgent`, `SystemsAnalystAgent`, `ResearchSpecialistAgent`), so `set_orientation` exists for them | yes |
| A13 | The cold-start manifest line is read by no test, and the two warm-boot sentences are pinned by one test file | `git grep -n -E "exactly as they were\|wake from stasis" -- src tests` | `orientation.py:370` (the manifest line) and `:538` (the warm-boot reminder); in `tests/test_bf1041_unclean_stop.py:404, 407` only the warm-boot sentences; no test holds the manifest line | yes |
| A14 | No lint or format gate constrains the new lines | `ruff`, `flake8`, `mypy`, `pylint`, `line-length` over `pyproject.toml`; the same over `.github/workflows` | no hit; the longest existing lines: `agent_onboarding.py` 151, `orientation.py` 176 | yes |
| A15 | No test pins a Welcome Aboard post for an agent whose identity was restored | `rg -n "Welcome Aboard\|joins the crew"` over the worktree, `!logs/**`; `rg -n "onboarding\._ward_room\|svc\._ward_room\|\._ward_room = \|set_ward_room" tests`; `rg -l "AgentOnboardingService\(" tests`, then `rg -n "ward_room=" ` over those 8 files | the post's one pin is `tests/test_onboarding.py:451` (no identity registry, `:75`); `test_bf102_new_crew_awareness.py:112, 131, 147` pass the title as a notification param; the only test that sets an onboarding Ward Room is `test_onboarding.py:444`; all 8 files that build the service pass `ward_room=None` (`test_ad1273...:137`, `test_ad423c...:74`, `test_ad490...:115`, `test_ad595b...:187`, `test_ad640...:132`, `test_identity_persistence.py:85`, `test_new_crew_auto_welcome.py:100`, `test_onboarding.py:96`) | yes |
| A16 | Nothing in `src` reads the Welcome Aboard thread | `rg -n "Welcome\|Naming ceremony error\|# AD-442: Announce new crew member" src/probos` | `agent_onboarding.py:510` (the post), `:517` (its warning), `:346` (the naming-ceremony warning, once: v1's anchor for P-OB-1, which now anchors on the first lines of `wire_agent`) and `:496` (P-OB-4's anchor, once), `finalize.py:6863` (the roll-up's own body) | yes |
| A17 | The onboarding service's orientation service is set in one place | `rg -n "set_orientation_service\(\|_orientation_service = " src/probos` | `agent_onboarding.py:163, 165` (the setter), `proactive.py:818, 820` (the proactive loop's own setter), `runtime.py:3143` (the runtime's field), `finalize.py:4726` (the proactive loop), `finalize.py:6153` (onboarding: the one call) | yes |

## 12. Check again at build time

- **In-memory oracle.** The draft's oracle ran over the draft's seven production blocks and its test file (each SEARCH matched once, each patched file parsed, ASCII, line lengths, labels, no unused import; the renderer's text checked as a pure string function against T1 and T2). **This revision changed P-OB-1 (new), P-OB-2 and P-OB-3 (the draft's P-OB-1 and P-OB-2, renumbered; P-OB-2's REPLACE changed), P-OB-4 (new), the comments of P-AG-1 and P-SP-1, and the test file (T4, T7, T8 edited; T9, T10 and one import added); it ran no oracle** (the bridge allows no script but `pytest` and the AD ceiling). What it checked by reading: the two new SEARCH anchors occur once each in the base file (A16: `:345-346` and `:496-497`), none of the four `agent_onboarding.py` SEARCH ranges overlap (`:345-346`, `:350-352`, `:377-383`, `:496-497`), every new line is ASCII and was counted at 118 characters or fewer (the test file 120). Whoever builds this re-runs the oracle on the tree they build on and records the `ast` class measurements (section 4's `AgentOnboardingService` span is an estimate). **Amended after review round 1:** P-OB-1's anchor is the first three lines of `wire_agent` (`:183-185`: the `def`, its docstring and the `# Set callsign from registry (AD-397)` comment; one `async def wire_agent` in the file), so the four `agent_onboarding.py` SEARCH ranges are `:183-185`, `:350-352`, `:377-383` and `:496-497`, none overlapping; the orchestrator's oracle ran over every block of this amended text (section 16).
- **Base blobs:** `git rev-parse 2f95c8ab:src/probos/agent_onboarding.py` should print `220b2d834a91...`; `substrate/agent.py` `76d7ab131764...`; `substrate/spawner.py` `ae0379bad739...`; `cognitive/orientation.py` `1fa39198a14b...`; `tests/test_orientation.py` `ed19e8f460cd...`. If one differs, re-run the uniqueness of its SEARCH blocks and the class measurement (14 methods in `AgentOnboardingService`) before building.
- **#2127 (BF-1049, PR #2134)** changes `src/probos/cognitive/codebase_index.py`, `tests/test_bf1049_progress_entry_sections.py`, its prompt and the four tracker files. Only the tracker files are shared. Build the tracker commit after it merges, put the entries at the top of each log, regenerate the ledger pair with `scripts/gen_ad_ledger.py` (never hand-merge), and run `scripts/gen_ad_ledger.py --check`.
- **The HXI lane** merges UI and route changes in parallel (`ui/`, `src/probos/routers/`): none of this change's files is one it could touch; the shared files are the tracker files only. A change on main that touches `src/` or `tests/` means a new gate on the merged head (the Captain's base-move ruling, #1968 comment 7420778370); a move by UI and trackers alone lets a green gate stand.
- **Phantom-API pre-check:** it will flag the names this change adds, each said to be added in its block: `is_replacement` (P-AG-1, set by P-SP-1, read and cleared by P-OB-1), the local `_is_replacement` (P-OB-1, read by P-OB-2), `render_recycle_orientation` (P-OR-3, called by P-OB-3); and in the test file the test-local names `INSTANCE_ID`, `VESSEL_NAME`, `SLOT`, `CALLSIGN`, `RECYCLE_LOG`, `RECYCLE_FACTS`, `STASIS_PROMISES`, `_Counselor`, `_Probe`, `_Ship`, `ship`, `_boot`, `_certify_and_orient`, `_recycle`, `_context`, `stop_fails`, `stop_fails_for_a_replacement`, `real_stop`, `stop_attempts`. T10 sets `ship.onboarding._ward_room` as finalize does (`finalize.py:6147`; the service has no setter; precedent `tests/test_onboarding.py:444`).
- **If the oracle or a test shows that `render_warm_boot_orientation` or `render_cold_start_orientation` changed,** a block has leaked into them: P-OR-3 inserts a method between them and `render_proactive_orientation` only.
- **If a test of a path in section 1's table fails because a recycled agent now carries an orientation or a log line, or posts no Welcome Aboard thread,** read the test before changing code: A7 says none asserts the text, A15 says the post's one pin has no certificate; the log line is new at INFO.
- **If T9's or T11's second recycle does not fail where intended** (for example, `CognitiveAgent.stop` is not what `spawner.recycle` calls first), make any earlier step of `spawner.recycle` raise instead; the core assertion is that the same object is re-wired (`pool.py:216-218`) and not told its working memory is empty.

## 13. Prior Art and Blind Spots

**Prior art.** External prior art: skipped; an in-repo text, one lifecycle mark and one announcement gate, with no outside analogue worth a search (the revision agrees with the draft). Internal sources applied: BF-144 (the AUTHORITATIVE header, against stasis-duration confabulation: a recycle record has no duration to cite, so it says none was measured), BF-1041 (the Stop line replaced the promise after an unclean stop: the precedent for scoping a promise by the state that makes it false; it kept the warm-boot text byte-identical for a clean stop, which is why this change does not edit that renderer), AD-1273 (per-instance state reapplied through `wire_agent`; its harness is the model of the test ship), AD-1281's prompt (the exclusion of the AD-573 restore from a recycle), BF-808 (the lost-dependency report, which is why the record makes no claim about reading episodic memory), BF-101/102 (the announcement never fired at boot; its archived prompt names the late-bound `_ward_room`), and the 2026-04-08 confabulation and echo-chamber case (a false crew-wide post is amplified, the reason D11 is absorbed rather than deferred).

**What discards a correct result** (the inverse of section 1's list of ways the text is false): the AD-567g gate drops the text when the service is unset or `config.orientation.enabled` is false (T7); the block's `except Exception` swallows a renderer or `set_orientation` failure at debug level, so the replacement then has no orientation (T8 pins that the pool does not roll back; the swallow is pre-existing and was not changed); a crew agent whose class has no `set_orientation` would lose it the same way (the 15 legacy crew types all derive from `CognitiveAgent`, A12; an ontology-named crew type outside that set was not checked); a recycled agent with no certificate takes the cold-start path (D2); `born_at_prior` (`runtime.py:2727-2739`) passes the agent through untouched once its own trust-record step has run, and that step (`create_with_prior`, `:2730-2731`) can raise before `wire_agent` runs, which leaves the mark set (the seam is recorded below); and the one-shot clear consumes the mark at the first statement of the replacement's first `wire_agent` call, so no later call on that object selects the recycle renderer, whatever the first call did (it rendered nothing, or it raised anywhere in `wire_agent`); a later call is oriented by the unchanged selection for an agent without the mark (by design, D1: a later wire cannot know the working memory is still empty), and one that does not reach `set_orientation` leaves what the object holds, a recycle record that the first call installed before it raised included (D1 (iii); the bullet below).

**Blind spots, recorded and deferred:**

- **N2b: the cold-start manifest line** (D6): `orientation.py:370`. Needs a decision on what to promise.
- **A live agent re-wired by the pool, and a new object with an old certificate** (paths 4 and 6): for an object without the mark, a replacement whose first `wire_agent` call ran included, the orientation is selected as at the base (D1 (ii), D8), and what the object holds after the wire follows D1 (iii). Where such a wire installs the warm-boot text, it replaces any orientation the agent held, so after a stasis recovery it overwrites the real record (`_orient_crew_after_stasis`) with "not measured". A replacement whose `born_at_prior` callback raised before any `wire_agent` call ran still has the mark at its first wire (the `born_at_prior` bullet below). A repair (leave a live agent's orientation alone on a same-object re-wire) is its own decision.
- **A replacement whose first wire raised** (the cost of D1's choice, review round 1). One that raised before `set_orientation` (base `:381`) holds no recycle record; one that raised after it (the `agent_wired` log, base `:474`, is unguarded) holds the record. Either way the mark was consumed at the first statement, so when the pool keeps the object (its rollback could not stop it) and re-wires it later, that wire does not select the recycle renderer: it is oriented by the unchanged selection for an agent without the mark (D1 (ii)), and it replaces what the object holds only if it reaches `set_orientation` (D1 (iii)). T11 pins the early case with the gate open (review rounds 2 and 4 and the second brake, findings F2 and R4-F1: earlier wordings said that the record is never read, that a later wire always delivers the warm-boot text, and that a later wire whose gate passes selects the warm-boot renderer; each held in some cells only).
- **The `born_at_prior` seam.** `create_with_prior` (`runtime.py:2730-2731`) can raise before `wire_agent` runs and then leaves the mark set on the replacement. Only `create_designed_pool` passes `trust_prior` (`self_mod_manager.py:390`), and orientation renders only for a crew agent: its type is assigned to a crew-tier post of the ontology (`ontology/departments.py:75-82`) or, with no ontology, is in the legacy `_WARD_ROOM_CREW` set (`crew_utils.py:69-76`); `self_mod_manager.py` mentions neither the ontology nor crew beyond a comment (`:383`). So the seam is reachable only if a designed agent's type is a crew assignment; even then, if the pool's rollback cannot stop that replacement and a later failed recycle re-wires it (`pool.py:216-218`), that wire is the replacement's first `wire_agent` call, so it reads and consumes the mark, and if its gate passes and an identity is restored from the slot's certificate it selects the recycle renderer, whose working-memory line may by then be false (the F1 case through this seam). Traced by reading, not proven; recorded, not repaired (the pool clearing the mark after its first attempt was rejected in D1: a second owner of the mark).
- **The Welcome Aboard thread:** absorbed (D11), no longer deferred.
- **Boot crew are given no orientation by `wire_agent`** (the service is late-bound): the fresh-start note (BF-034, `proactive.py:1944-1953`) covers a new crew, and the stasis pass covers a stasis recovery. Whether a boot that is not a stasis recovery should orient its crew is a product question, not judged here; to be filed as an item of #2116 (section 14).
- **A recycled crew agent with post-construction wiring comes back without it.** Example, not a complete list: `CounselorAgent.initialize` (`counselor.py:667-699`, "called after the counselor agent is created and wired into the runtime"; its one call is `finalize.py:6604`) sets its trust network, registry, episodic-memory reference and more, and a recycle does not call it again. That is AD-1281's scope (its prompt names the Counselor's `initialize`, `prompts/ad-1281-...md:185`; never built); AD-1273 slice A restored the queue only, and BF-808's report covers `_runtime` and `llm_client` only. The record says nothing about it: its identity, episodic-memory and working-memory lines are about the store and the instance's memory, not about the agent's wiring. A repair is AD-1281, not this slice.
- **The comment at `spawner.py:102-103`** is older than AD-1273 ("tracked separately"). Not edited.
- **The text's effect on the model** is not measured: whether a recycled agent stops saying it returned from a stasis, or over-announces its recycle in the Ward Room, is model behaviour, observed only after a recycle happens.
- **Not run by the draft or this revision:** any test, gate, generator, mutant or `gh` write; no live data was read. The identity-registry, `CognitiveAgent` and pool calls of the test ship were checked against the signatures and the precedents named in section 10, not executed.

## 14. Rollout

**Tracking**, in a separate tracker commit built after #2127 (PR #2134) merges (the precedent is `87b6e05c6`: `PROGRESS.md`, `DECISIONS.md` and the generated ledger pair; there is no roadmap row, A12). Put each entry at the top of its log at build time (PROGRESS.md directly under `# ProbOS Progress`; DECISIONS.md directly under `## Era V -- Civilization (Phases 31-36)`), then run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check`; commit whatever the generator writes. The number needs both entries: the PROGRESS entry is the shape the ledger reads (one bold line at column 0 with bullets under it) and the DECISIONS entry records D1 to D11.

PROGRESS.md entry:
```
**BF-1053 (2026-12-12), #2116 N2 -- a recycled crew agent reads that its instance was replaced and its working memory starts empty, not a stasis record that promises its memories are unchanged; and a returning crew member is no longer announced to All Hands as joining the crew.**
- **Cause.** `wire_agent` chose a crew agent's orientation by whether its slot had a birth certificate. A pool recycle builds a new instance under the predecessor's slot id, so the replacement found the certificate and read the warm-boot text: a "STASIS RECORD" with "Duration: not measured", "Your identity and memories are intact", "Nothing processed during your stasis -- memories are exactly as they were" and "Dream consolidation runs now (at startup)". No stasis had happened, and the replacement's working memory is a new empty one: nothing restores the predecessor's (the AD-573 restore runs once, at a stasis recovery). The same wire posted "Welcome Aboard -- X ... joins the crew" to All Hands for every crew wire after finalize, a recycle and a pool re-wire included. Found by the review of #2068 (BF-1041), round 2; decided as a follow-up on 2026-12-08; recorded as N2 of #2116; the announcement absorbed on 2026-12-12.
- **Change.** `AgentSpawner.recycle` marks the instance it builds (`BaseAgent.is_replacement`); `wire_agent` reads the mark once, at its first statement, and clears it, whatever the rest of the call then does (renders, renders nothing, or raises), so a later re-wire of the same live object is not a recycle. For a crew agent that has a certificate and the mark, `wire_agent` renders a new recycle record (`OrientationService.render_recycle_orientation`): the pool's health pass replaced your instance while the vessel kept running; not a stasis, no downtime measured; identity intact; episodic memories intact (stored outside the instance); working memory starts empty and was not carried over; then the re-orientation and architecture reminders without the stasis lines. One INFO line names each such agent. The Welcome Aboard post now runs only for a crew agent with no identity restored from a certificate. For a crew member added later, a boot and a stasis recovery, `wire_agent` renders what it rendered before, byte for byte; a live agent without the mark that the pool re-wires has its orientation selected as before; a crew member added later is announced as before. No config, no flag, no route, no UI.
- **The crew sees.** After the next restart, a crew agent that the pool health pass recycles reads the recycle record in every prompt, in place of the stasis record, and All Hands gets no Welcome Aboard thread for it. Nothing is deployed before then, and no recycle can be asked for: the item counted none in the six retained logs on 2026-12-08.
- **Recorded, not done.** The cold-start manifest line "When you wake from stasis, your memories are exactly as they were when you went offline" (N2b: the right wording is a decision); a live agent without the mark that the pool re-wires after a failed stop or recycle (a replacement whose first `wire_agent` call ran included, whether that call completed or raised) has its orientation selected as before, and can keep a recycle record an earlier call installed (the contract's D1 (iii); the `born_at_prior` case below keeps the mark); a recycled agent with no certificate takes the cold-start path as before; boot crew get no orientation from `wire_agent` (the service is late-bound: a product question, filed on #2116); a trust-prior pool's callback (`born_at_prior`) can raise before `wire_agent` runs and leave the mark set, reachable only for a designed agent whose type is a crew assignment; a recycled crew agent comes back without its post-construction wiring (the Counselor's `initialize` is an example; AD-1281's scope, never built); the comment at `spawner.py:102-103` is older than AD-1273.
- Tests `tests/test_bf1053_recycled_agent_orientation.py` (11 functions, 12 cases). Contract `prompts/bf-1053-recycled-agent-orientation.md`.
```

DECISIONS.md entry:
```
### BF-1053 -- a recycled crew agent is oriented as a recycle, by a one-shot mark the spawner sets, in a record of its own; a returning crew member is not announced as joining (2026-12-12, #2116 N2)

- **The signal.** `AgentSpawner.recycle` sets `BaseAgent.is_replacement` on the instance it builds, and `wire_agent` reads it. `wire_agent` had no way to tell a recycle from a restart: both find the slot's birth certificate. The spawner is the one place that builds a replacement (the pool is its only caller; no other code replaces an agent under its own id). Rejected: a table in the onboarding service of the instances it has wired per id (state that outlives the agent); a second argument to the pool's `on_agent_spawned` callback (a protocol change for every callback); the pool setting the mark (it does not build the object).
- **The mark is one-shot.** `wire_agent` reads it once, at its first statement, and clears it whatever the rest of the call does. A persistent mark would tell a long-running replacement that the pool re-wires after its own failed recycle that its working memory starts empty while it is full. The same holds for a replacement whose first wire raised: when the pool's rollback cannot stop it, the pool keeps it as a live agent and may re-wire it later, so the mark is cleared before anything in `wire_agent` can raise. Rejected: clearing only after a rendered record (a wire that renders nothing, or whose renderer raises, would keep the mark); clearing just before the orientation block (a wire that raises above it would); the pool clearing it after its first wiring attempt (a second owner of the mark). So after one `wire_agent` call no later call selects the recycle renderer: a later call is oriented by the unchanged selection for an agent without the mark, and `wire_agent` changes an agent's orientation only at its `set_orientation` call, so a later call that does not reach it (its gate closed, or the build or render raising) leaves what the agent holds, a recycle record that an earlier call installed included.
- **The text.** A third renderer, not a branch inside the warm-boot renderer. The whole stasis frame is wrong for a recycle (the header, the Duration, "pre-stasis", "Dream consolidation runs now", the stasis reminder); the warm-boot renderer is pinned by 18 call sites in 4 test files and by BF-1041's byte-identity for a clean stop, and it is what a real stasis boot with an unmeasured interval needs. Every line of the new text is a fact the code makes true: the pool's health pass replaced the instance; nothing went offline; the certificate gives the identity back; episodic memory lives in the runtime's store; the replacement's working memory is a new empty one. The record makes no claim that the replacement can read its episodic memory (BF-808's lost-dependency case) and prints no rank (`agent.rank` is never set) and no memory count.
- **The announcement.** The AD-442 Welcome Aboard post runs only when no identity was restored from a birth certificate. A crew member with a certificate is ship's company already; a false crew-wide "joins the crew" post is shared confabulation fuel. The certificate is enough here, with no mark: a re-wired live member and a returning slot are returning members too. A crew member added later (no certificate) is announced as before.
- **Working memory is not handed over.** The decision of AD-1281 stands (a prompt only, never built): a recycle is not a stasis resume, and the AD-573 restore stays a stasis-recovery step. A handoff needs a capture seam before the predecessor stops, a place to carry the state across the swap (the substrate knows nothing of working memory) and a decision whether a degraded predecessor's context is worth carrying: its own AD. The test that pairs the record's claim with the fact (a predecessor that held an entry, a replacement whose working memory renders empty) makes such a change update the text in the same change.
- **The order of the checks.** No certificate first (cold start, as before), then the mark (recycle), then restart. A recycled agent with no certificate is a new individual to every other branch of `wire_agent`, so it keeps the cold-start orientation with them.
- **Not done, on purpose.** The cold-start manifest line (N2b): scoping it to "episodic" memory is not obviously true either (startup dream consolidation runs after the stasis), so it needs a decision on what to promise, and it changes what every new crew member reads, a population this change leaves byte-identical. A live agent without the mark that the pool re-wires is not a recycle, and its orientation is selected as before. A trust-prior pool's callback (`born_at_prior`) can raise before `wire_agent` runs and leave the mark set, so that replacement's first wire, however late, can be oriented as a recycle (reachable only for a designed agent whose type is a crew assignment; recorded in the contract, section 13).
```

**The PR:** title `#2116 N2: a recycled crew agent reads that its instance was replaced, not a stasis record, and is not announced as joining the crew`; body `Refs #2116` (no closing keyword: the orchestrator ticks the item and keeps #2116 open), the "proves" and "does not prove" paragraph below, and the focused and gate receipts. The PR carries `Refs #2116` only.

**After the merge** (the orchestrator, on #2116):

- Edit the checklist line of N2 (body line 143, Part N; the index of Parts at body line 25 names Parts, not items, and needs no edit while N1 stays open; no sentence of the body counts open items): tick it in the form of B1 to B8, with the prefix below in place of `- [ ] `, remove the sentence beginning `Secondary:` from that line (249 characters), and add the N2b line below it:
  ```
  - [x] (primary done in BF-1053, PR #<pr>, merge <sha>: a recycled crew agent reads a recycle record, not a stasis record, and is not announced as joining; the secondary is N2b) **N2. A recycled crew agent reads a warm-boot stasis orientation that promises unchanged memories** ...
  - [ ] **N2b. The cold-start manifest line "When you wake from stasis, your memories are exactly as they were when you went offline" (`orientation.py` `render_manifest_section`) should scope itself or name the unclean-stop exception** (P3, the secondary of N2; read by every new crew member; BF-1053 left it unchanged on purpose: the right wording is a decision, see its contract D6).
  ```
  Measured by the draft on the local copy of the body: the N2 line is 2,617 characters, the edit shortens it by about 80 now (the prefix grew by about 32), the N2b line is about 383, so the body grows by about 305 characters (a few more once `<pr>` and `<sha>` are filled), inside the 606 characters of room the draft measured. The boot-crew item below needs room too; if the body cannot take both, put the N2b line or the item in a comment.
- Record on #2116 as the design finding: the three corrections of the header, the revision's two (the one-shot mark, the announcement absorbed) and review round 1's amendment (the mark is consumed at the first statement of `wire_agent`: a replacement the pool keeps after a failed first wire and re-wires later was told its working memory starts empty over a full one, and D1's premise that it "was never oriented" was false); the working-memory decision (AD-1281 stands; it was never built); the three recorded siblings (a live agent re-wired by the pool, a recycled crew agent's post-construction wiring such as the Counselor's `initialize` (AD-1281's scope), the stale comment at `spawner.py:102-103`); and that the `agency_level` finding of the same consult is BF-1052 (its own issue, P3; its repair derives the rank from the live trust score, the BF-263 pattern).
- File the boot-crew orientation finding as an item of #2116 (its text is in the revision's answer to the orchestrator).
- Tell the Captain that after the next restart a recycled crew agent will read a recycle record and will not be welcomed aboard as new, and that nothing can show it on demand.

**What the PR proves:** that, with a real pool health pass, spawner, registry, intent bus, onboarding service, orientation service, identity registry and a real crew agent, a degraded crew agent that the pool recycles ends as a different object with the same id whose context holds the recycle record and none of the ten stasis promises, whose working memory is a new empty one while its predecessor's held an entry; that the mark is consumed by that wire (also when it renders nothing, when its renderer raises and when the wire raises before it gets there), so the same replacement re-wired after its own failed recycle, or kept by the pool after its first wire raised and re-wired later, is not told its working memory is empty by the re-wire; that a crew member added later reads the cold-start orientation, and an existing identity wired without the mark reads the warm-boot renderer's output, as before; that only `AgentSpawner.recycle` marks an instance; that with no orientation service, or with orientation off, a recycle sets none; that a renderer failure does not undo the wiring; and that a recycle's replacement and a re-wired member post no Welcome Aboard thread while a crew member added later posts one. **What it does not prove:** that any running vessel shows it (nothing is deployed before the Captain's restart; no live data was read); that any recycle has happened or will; what a model does with the text (whether it stops saying it returned from a stasis, or announces its recycle); that boot crew are oriented (they are not, before or after); that the warm-boot text a same-object re-wire renders (a replacement whose first wire raised included), or a certless recycle, are right (unchanged); that the cold-start manifest line is right (N2b).

**Live check (Q4), after the Captain's next restart.** None can be provoked: a recycle happens only when the pool's health pass finds a degraded member (`pool.py:598`) or the Surgeon's `recycle_agent` action runs the pass (`surgeon.py:103`), and no route recycles an agent (A3). The item counted none in six retained logs; this consult read no live data. When one happens, the vessel's log shows two INFO lines for the same agent, in this order: `Recycled agent: type=<type> id=<8 hex>` (`spawner.py:122`) and `BF-1053: <callsign> (<type>, id <slot>) replaced its predecessor mid-run and was oriented as a recycle, not as a stasis recovery` (P-OB-3), and All Hands has no new "Welcome Aboard" thread for that callsign. Read-only check, with the vessel's own log path (not verified here): `Select-String -Path <log> -Pattern 'Recycled agent: type=|replaced its predecessor mid-run'`. The first line without the second means the branch did not run (a replacement with no certificate, orientation off, the service unset, or a renderer failure, which logs only at debug: `AD-567g: Orientation failed for <type>`). The text itself is in the agent's prompts and no route shows it (A6); whether the cognitive journal keeps prompt text was not checked, so the contract claims no way to read it.

**What could go wrong.** (1) The mark is not set (a future change builds a replacement another way): the replacement reads the warm-boot text again, and the second INFO line is absent; T3 and T4 pin the spawner's mark. (2) The renderer raises: the replacement has no orientation, logged at debug (T8 pins that it stays wired and that the mark is consumed). (3) A recycled agent with no certificate reads the cold-start text, "no memories yet" included, and is announced as joining (D2; production gives crew agents a certificate before finalize). (4) The record is quoted: "cite this" invites it, so a recycled agent may tell the Ward Room it was recycled, which is true. (5) A same-object re-wire of an agent without the mark, and a new object with an old certificate, are oriented by the base's selection (D1 (ii), D8), and what the object holds afterwards follows D1 (iii) (recorded, section 13; the `born_at_prior` exception is in (7)). (6) If working memory is ever handed over, the record's last line becomes false: T4's fact assertion fails first. (7) A replacement whose first `wire_agent` call rendered nothing or raised is not oriented as a recycle by any later call: a later call is oriented by the unchanged selection for an agent without the mark, and one that does not reach `set_orientation` leaves what the object holds, a recycle record the first call installed before it raised included: by design (D1). A replacement whose `born_at_prior` callback raised before `wire_agent` ran is the exception (section 13).

**What this contract must not claim about the vessel:** that any recycle has run or will; that any agent has read, quoted or acted on the recycle record; that the crew confabulates less about stasis or about new arrivals; that the retained logs hold no recycle today (the count is the item's, of 2026-12-08); that boot crew are oriented; anything about the live data directory, which was not read; or that the rendered text can be read from the vessel.

## 15. Revision notes (`claude-architect`, 2026-12-12)

- **Removed:** the Q0 answer (the `agency_level` filing is settled: BF-1052, P3, rank derived from the live trust score; named only in section 14's record).
- **Required (the Captain's direction 1):** the mark is one-shot. New P-OB-1 reads and clears it before the AD-567g gate; P-OB-2 selects on the local; D1, D5, D8, the path table (rows 3 and 4), Reach, section 4, T4/T7/T8 assertions, new T9, M4/M5/M10/M22 re-read, new M23/M24, acceptance, Diff Reviewer property 1.
- **Absorbed (direction 2):** the Welcome Aboard gate, P-OB-4 (`and not _existing_identity_callsign`), D11, new T10, M25/M26, the existing pin `tests/test_onboarding.py:433-451` (still passes: no certificate), property 8, the PR title and tracker entries.
- **A consequence of the revision:** T7 now reads the mark, so it is red at the base (`AttributeError`), not green as the draft's T7 was ("Red on the base" and acceptance updated).
- **Review findings on the draft:** `tests/test_identity_persistence.py` builds the onboarding service and was missing from section 4 (it never wires; added); the announcement block ends at `:517`, not `:519`; the AD-567g region's em dash also sits on `:510`, inside no SEARCH. No error was found in the draft's other premises, blocks or line numbers at `2f95c8ab`.
- **Counts:** nine production blocks (was seven), 10 test functions and 11 cases (was 8 and 9), mutants M1 to M26 (was M22).

## 16. Amendment after review round 1 (the orchestrator, 2026-12-12, on `claude-architect`'s decision)

- **Finding F1** (Diff Reviewer on GPT-6.1 Sol; P2, reach injected-only, regression yes, Size findings 0), verified by execution twice: the reviewer's inline probe and the orchestrator's scratch probe on the committed head (the gossip update raising once in the replacement's first wire, the rollback's `stop` raising, a second health pass re-wiring the same object: the mark stayed set after the failed wire, the re-wire read `recycle`, its working memory was not empty, and its text said "Your working memory starts empty").
- **Cause:** D1 placed the read-and-clear before the AD-567g gate and argued that a wire that raised above it "has not consumed it" and that "a later wire that reads it as a recycle is still true". The second clause was false: a replacement the pool keeps after its rollback fails is a live agent whose working memory fills.
- **Decision** (the Architect through the bridge, `Design: holds`, read-only consult, session `e3330db8`): P-OB-1 moves to the first statement of `wire_agent`; fixed in this candidate; a delta review is enough. Rejected: the pool clearing the mark after its first attempt (a second owner of the mark and a `pool.py` change, for the one seam outside `wire_agent`, `born_at_prior`), and a `try`/`finally` around the body.
- **Changed:** P-OB-1 (anchor and comment), D1, D5, D8, the Reach paragraph, the path-table row 4, section 4's class-span estimate, T11 added, M22 to M24 re-read, M27 added, the acceptance criteria, Diff Reviewer property 1, sections 12 and 13, the tracker entries and the PR texts. Not changed: the attribute, the spawner, the pool, the renderers, the callback protocol, P-OB-2 to P-OB-4.
- **Counts:** nine production blocks (unchanged), 11 test functions and 12 cases (was 10 and 11), mutants M1 to M27 (was M26).
- **Review round 2** (a delta review by the Diff Reviewer on GPT-6.1 Sol; F1 resolved, Size findings 0): one finding, **F2** (P3, reach injected-only, a regression of this section's wording, documentation only; executed by the reviewer and read by the orchestrator in the base file). The cost sentences of D1, section 13 and the DECISIONS entry said that a replacement whose first wire raises never reads the recycle record. The record is installed by `set_orientation` (base `:381`), and the `agent_wired` log (base `:474`) is an unguarded `await` after it, so a first wire that raises there leaves the record installed; the pool keeps such a replacement only when its rollback cannot stop it, and a later wire of the same object replaces the record where it installs a new orientation, that is, where its `set_orientation` call returns (D1 (iii), as amended after round 5). The three sentences are now qualified (a first wire that raises before it installs the record, and the late case described); the sentences were the Architect's replacement texts, pasted without a test of the late-failure case. No production code changes.
- **Review round 3** (a delta review of the F2 repair by the Diff Reviewer on GPT-6.1 Sol; the four qualified statements hold in both cases, executed; Size findings 0): one finding, **R3-F1** (P3, reach injected-only, a regression of the round-1 amendment's wording, documentation only). The last clause of the paragraph "What discards a correct result" in section 13 still said that a replacement whose first wire raised (anywhere in `wire_agent`) never reads the record later; for a first wire that raises after `set_orientation` the record stays installed until a later wire's `set_orientation` call writes over it, in whole or in part (D1 (iii)). The clause now says that no later wire of the object selects the recycle renderer, whatever the first wire did, and that an installed record stays until a later wire's `set_orientation` call writes over it. At the round-three brake the Architect (read-only bridge consult, `Design: holds`, decision: continue) found two more sentences of the same family, now repaired: the last clause of section 13's `born_at_prior` bullet ("even then the mark is consumed at the first statement of the next wire") left out that, when `create_with_prior` raises before `wire_agent` runs and the pool keeps the replacement, a later re-wire reads the still-set mark and selects the recycle renderer (the F1 case through the outer seam), and item (7) of section 14's "What could go wrong" was silent on the installed-record case and on that seam. No production code changes.
- **Review round 4** (a delta review of the round-three brake's repair by the Diff Reviewer on GPT-6.1 Sol; the lifecycle of the four states executed and the `born_at_prior` bullet confirmed; Size findings 0): **R4-F1** (P3, reach injected-only, a regression of the round-3 and brake wording, documentation only). The new sentences promised the warm-boot text from "any later wire", which confuses selecting the warm-boot renderer with delivering its text: a later wire whose AD-567g gate is closed (the service still unset, orientation disabled) renders nothing, and a record that a first wire installed before it raised then stays (executed by the reviewer with real objects). The unconditional claim is only that no later wire selects the recycle renderer once the mark is consumed; the warm-boot text is delivered in full, and replaces an installed record in full, only when the wire's gate passes and rendering and `set_orientation` succeed. At the second brake the Architect (read-only bridge consult, `Design: holds`, decision: continue) found that the family's case lists still missed two cells (a later re-wire whose renderer raises after a first wire that completed keeps the record; with no identity restored a later wire selects cold start, not warm-boot) and replaced them by three invariants stated once in D1, and rewrote the family's sentences to cite them (D8, path 4 of section 1's table, section 13's clause and three bullets, items (5) and (7), the "does not prove" clause, section 14's decision and "not done" lines, `PROGRESS.md`, `DECISIONS.md`, and the test module's docstring); round 5 found that this did not make every such sentence a case of the invariants (below). **R4-F2** (P3, reach injected-only, not a regression): the docstring of the test module, which the P-T-1 block repeats, said that a later re-wire of the same live object is not told its working memory is empty; with an installed record and a closed gate a later wire leaves the record in place. Repaired here: the docstring and the P-T-1 block now say that no later re-wire of the same live object is oriented as a recycle (a docstring-only change of the test blob). No production code changes.
- **Review round 5** (a delta review of the second brake's repair by the Diff Reviewer on GPT-6.1 Sol; the three invariants and the code executed true in 112 cells; Size findings 0): **R5-F1** (P3, reach injected-only, a regression of the round-4 repair's wording plus one older sentence, documentation only). Sentences said that a later wire that renders the warm-boot text replaces what the object holds. Rendering does not install: the only write is `set_orientation` (`agent_onboarding.py:403`), which writes the text and then the context (`cognitive_agent.py:1791-1792`). A setter that raises at its first write leaves both as they were (the record stays; executed by the reviewer and by the orchestrator with real objects), and one that raises at its second leaves the new text with the old context (a half write; executed by the orchestrator); the real setter is two plain assignments, so only an injected fault reaches either. D1's sentence "Every other sentence ... is a case of (i) to (iii)" was therefore false. At the third brake the Architect (read-only bridge consult, `Design: holds`, decision: continue) added the setter to D1 (iii), defined *installs* as the setter returning, deleted the blanket assurance and its repetition in this section, and rewrote the delivery sentences (section 1's path 4 and reader table, D8's title, section 13's bullet, item (5), the round-2 and round-3 notes, `PROGRESS.md`, `DECISIONS.md`) in terms of installation. The orchestrator tightened four of the Architect's sentences before applying them: those that said a text is held or replaces what the agent held only where the wire installs it would be false after a half write, which holds the new text without installing it, so they now state installation as a sufficient condition; and the round-4 note's clause on delivery says "in full". The reader table's third cell, which compared what the object holds with the base, was cut to the selection and the rendered text and pointed to D1 (iii) for the rest, because a replacement whose first wire half-wrote (an injected double fault) would falsify the comparison; round 6 found that the cut cell still covered an object that still had the mark (below). No production code changes.
- **Review round 6** (a delta review of the third brake's repair by the Diff Reviewer on GPT-6.1 Sol; Size findings 0): **R6-F1** (P3, reach injected-only, a regression of the round-5 repair's wording, documentation only; reproduced by the orchestrator with the candidate's test ship). Sentences said that a live agent re-wired by the pool has its orientation selected and rendered as before. A replacement whose `born_at_prior` callback raised before any `wire_agent` call ran, and which the pool kept, still has the mark: the pool's later re-wire of that object is its first `wire_agent` call and, with the gate open and a certificate found, selects the recycle renderer over a full working memory (D1 (i)'s exception). **R6-F2** (P3, not a repository finding): the orchestrator's brief read "writes over" as reaching a write; it means a write that succeeded. At the fourth brake the Architect (read-only bridge consult, `Design: suspect`: the family's sentences restated D1's selection and outcomes for a wider population than D1 states; decision: continue) had every such sentence scoped to an object without the mark and pointed to D1 (ii), D8 and D1 (iii) for the selection and the outcome: section 1's path 4, section 2's reader table, section 8, section 13's two bullets, item (5), the round-5 note, section 14's change, recorded and not-done lines, `PROGRESS.md` and `DECISIONS.md`; the `born_at_prior` exception is named beside the path table's row, the reader table's row, section 8, section 13's first bullet, item (5) and the progress and decision entries. No production code changes.
