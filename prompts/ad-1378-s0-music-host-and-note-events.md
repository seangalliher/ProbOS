# AD-1378 S0 — the music host, the expressive-output faculty, the note-event tool and the practice record

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29 (the Captain's 2026-11-29 decisions on #1935: SWAM Violin, controller curves, the performer layer, solo practice; verbatim in `prompts/_ad1378_captain_1129.md`)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29, revision 3 (the Architect's seams decision; the Captain's routing, speech-mic, retention and positioning comments 7259393058, 7259399557, 7259414669 and 7259502461 on #1935; the spike report, #1935 comment 7260000614)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29, revision 3a (the Captain's comment 7261028188 on #1935: shared mode by default; Ezri's voice through `Analog (3+4)`)

**One line:** Ezri plays a phrase on a synthesizer voice (the Captain's SWAM Violin 3, a modelled VST3 instrument) from note events and a musical intent. The phrase goes through a general **expressive-output faculty** (`probos.audio.expressive`: note events, musical time, named controller curves, and a supervised operator-installed host process) and is shaped by the **violin skill** she is acquiring (`probos.skills.violin`: the intent vocabulary, the performer rules, the practice record). Each take is recorded in Ship's Records next to her note events, her intent and the rules version, with the Captain's next words in the thread, verbatim, as his verdict.

**Status:** built, **revision 3f** (2026-11-30). M1 (`ea71ff67`), M1b (`ce6cff6c`), M2 (`90eafb19`), M3 (`841b03f5`), M3b (`3fea349c`, `7c437060`), M4a (`9df8b6b1`), M6a (`d698bfe1`), M6c (`0345885d`), M4b (`2bb778ec`), M6b (`18b4dce5`) and M5 (`156cff46`) are committed, and the broad gate, the PR and the Captain's live check remain. The spike reported on 2026-11-29 (section 4). G-B13 (latency alignment) was measured offline in M6b (R30 (9); the numbers go on #1935). Two things remain open: G-B8 (legato, judged by ear) and the Captain's go for A2, A3 and A5 (section 4). **Owning issue:** #1935, which stays open for S1, S2, solo practice and the Captain's live check. Commits say `Refs #1935.` and never use a closing keyword.
**Dependencies:** BF-1012 (#1899) is merged. S0 needs nothing from BF-1018 (#1927). S2 ships with its one BF-1018 test marked as waiting if BF-1018 has not merged, and never works around the decay (section 19, revision 3b).
**Verified at:** revision 1 at `38e5de63`; revision 2 at `9ae5c29a`. Revision 3 at this worktree's HEAD `9ae5c29a`, with `origin/main` now at `3ac56582` (that range touches only `THIRD_PARTY_LICENSES.md`, +9 lines at :34, and `pyproject.toml` floors; section 23). The code in flight was read in `D:\ProbOS-worktrees\speech-ad1378`.
**AD number:** AD-1378 is allocated (#1935). This revision allocates no new AD or BF. The same-pitch defect (D20) is in unmerged code and is repaired inside its milestone.
**Estimated tests:** about 135 new tests in 8 files (plus golden fixtures), and updated counts in 2 existing files.

### Changes in revision 3 (2026-11-29)

| # | Change | Where |
|---|---|---|
| R8 | **The seams.** `probos.music` becomes the faculty `probos.audio.expressive` (`phrase`, `protocol`, `host_client`). The intent vocabulary and note marks move out of the faculty's `phrase.py` into the skill's `probos.skills.violin.intent`, which adds `Interpretation` and `read_take_request`. `performer.py` and `practice_record.py` live in `probos.skills.violin`. `RULES_ID` becomes `violin/builtin/1` (same hash). Record tags become `medium="music"` and `skill_id="violin_by_ear"`, and the record reserves `"recording": null`. The tool, the config key, the runtime attributes, the worker and the wire stay as they are. New milestone **M3b**. | sections 3b, 7, 7b, 8, 9, 10, 11 (3b), 12, 13 |
| R9 | **Spike results as facts.** G-B1, B2 (by CC11), B3 (with the warm-up rule), B4, B7 and C1 pass; G-B8 is not proven (fallback `legato_overlap_s: 0.0`). The measured control map; the inner-DLL-path rule; the engine procedure (one warm-up `reset=True` render at start, `reset=False` per phrase, CC123 first). The timeouts are re-derived from the data. | sections 4, 5 (D1, D14, D16, D21), 6, 11 (6) |
| R10 | **The same-pitch join defect** (spike finding 1). The worker plays a same-pitch pair note-off first, with no overlap delay, and clamps an overlapping same-pitch note-off to the next onset. The performer never joins a same-pitch pair. These are repairs to M2 and M1b. | D20, sections 6, 7b, 11 (1b, 2), 12, 13 (X18, X19, X20) |
| R11 | **The Captain's routing, speech-mic and retention answers.** D11 is answered: S0 reads no input and writes no audio. What S1 and S2 inherit is stated, including the three S1 test cases the Captain named. Output goes to the Babyface outputs 3/4 endpoint, device channels 1/2. | D11, D23, sections 4a, 19 |
| R12 | **The instrument setup:** named plug-in parameter overrides in `host.json`, applied before the warm-up and read back afterwards. The state file is optional. `state_sha256` hashes the whole setup. `--save-state` is deferred. | D22, sections 6, 11 (6) |
| R13 | **M3's result types and statuses** (decided by the orchestrator) are written into section 3. The tool maps each play status to its `not_played` code, and a take whose play never ran is discarded. | sections 8, 11 (3, 5) |
| R14 | **M2 round-1 readings** are adopted into section 6, with one reversed: same-pitch pairs are no longer left to the engine. | section 6, 11 (2) |
| R15 | Milestones, budgets, the review plan and the timeline are restated now that the spike is done. | sections 13, 19 |

### Revision 3a (2026-11-29; an addendum to revision 3 at `de095170`)

| # | Change | Where | Source |
|---|---|---|---|
| R16 | **Shared mode is the default.** The example `host.json` carries `"exclusive": false`, so SWAM and Ezri's spoken voice share the output `Analog (3+4) (RME Babyface Pro)`. Exclusive mode stays an explicit opt-in. There is still **no silent fallback** in either direction, and the smoke run says what to change in each case. | D23, section 6 (`host.json`), section 15 | The Captain, #1935 comment 7261028188, need 1 |
| R17 | **Ezri's spoken voice plays through his headphones:** the browser's output device is `Analog (3+4)`, his Windows or Chrome setting, not ProbOS's. A3 is answered. | section 4a, section 16, section 19 | the same |

### Revision 3b (2026-11-29; an addendum to revision 3a, text only, no code)

**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29, revision 3b (S2 contract `prompts/ad-1378-s2-the-lesson-loop.md` revision 2, section 23, item 1)

| # | Change | Where | Source |
|---|---|---|---|
| R18 | **S2 no longer waits on BF-1018 to merge.** S2 ships with its one BF-1018 test marked as waiting if BF-1018 has not merged; S2 never works around the decay; a stasis between lessons is flagged in the lesson record. Only that test (S2 G3) depends on BF-1018. Lines 11, 692 and 695 now say so. Nothing in S0's build changes. | header, section 19 | the orchestrator's constraint of 2026-11-29; S2 D16 |

### Revision 3c (2026-11-29; the Architect's M2 decision after review round 4; text only, no code)

**Amended by:** the HXI-lane orchestrator, 2026-11-29 ~16:05 MST, applying the Architect's decision (`claude-architect`, session `12095a86-4f7f-40ed-8b32-cc14349b856e`; #1935 comment 7263895115).

| # | Change | Where | Source |
|---|---|---|---|
| R19 | **A quiet client holds the engine until end of input.** The worker ends a session at its next check: end of input, a `shutdown` request, or, at the next request line, a client that has gone (a reply write failed) or has left `MAX_PENDING_REPLIES` (64) replies unread. A closed stdout with a quiet stdin is the same idle state as any quiet client: the worker holds the engine until end of input, which comes when the client dies or `_retire` kills it. No wake mechanism, writer-initiated abort or second reader thread is added: each is new teardown risk for a case M3 cannot produce. The shutdown row and the exit codes of section 6 now say so. | section 6 (`shutdown` row, exit codes) | the Architect's M2 round-4 decision, option A |

### Revision 3d (2026-11-29; the Architect's decision on M3b's copy-and-strip; text only, no code)

**Amended by:** the HXI-lane orchestrator, 2026-11-29 ~17:30 MST, applying the Architect's decision (`claude-architect`, session `07be5e80-4d97-4306-8815-a69468353b26`). The wording of the amended rule, signature and properties is the Architect's.

| # | Change | Where | Source |
|---|---|---|---|
| R20 | **`validate_phrase` takes the keys its caller reads itself.** Revision 3c's rule (copy `raw`, strip `intent` and each note's `marks`, validate the rest) cannot give the "same text for the same input" property: four faculty sentences list the keys a request may carry, and a strip drops `intent` and `marks` from those lists. `validate_phrase(raw, *, pitch_range, max_seconds, caller_parameters=(), caller_note_keys=())` allows and lists the caller's keys after its own and never reads them; `read_take_request` passes `("intent",)` and `("marks",)`, copies and strips nothing, and still validates the faculty's part first. The faculty names no skill key. Three mutation rows (X26 to X28). | sections 3b, 7, 11 (3b), 12, 13 | the Architect, option A of four (the Builder's reading) |
| R21 | **`perform` refuses marks that are not one per note:** `ValueError` when `len(interpretation.marks) != len(phrase.notes)` (two internal components disagreeing on an invariant the contract already states). `_quoted` and `_list` stay private in both modules. | section 7b | the Architect, M3b readings (a) and (b) |

### Revision 3e (2026-11-29; the Architect's D9 decision at M4b, plus two measured facts; text only, no code of its own)

**Amended by:** the HXI-lane orchestrator, 2026-11-29 ~20:55 MST, applying the Architect's decision (`arch-m4b-d9-answer.txt`, `claude-architect` session `44768344-83a1-4f3b-a0ad-aea386f243b2`). The D9 wording is the Architect's.

| # | Change | Where | Source |
|---|---|---|---|
| R22 | **D9 narrows to the Captain's own words.** `role == "captain"` is not proof of authorship: AD-839 (`cognitive_agent.py:2314-2322`) posts a work item's agent-authored title and description as `role="captain"` with `metadata.source == "work_item_dispatch"`. A message is bound only when `role == "captain"` and its `metadata` is a mapping whose `source` is absent or in `CAPTAIN_SOURCES = {inline_callsign, multi_agent_chat, captain_chat_vision}`; every other `role="captain"` row is skipped without using a slot. The `ThreadMessage` Protocol gains `metadata`. It fails closed (a new Captain channel that sets a `source` is added on purpose). Property 6, the guards and two mutation rows (X5b, X5c) follow. **S2 inherits the same rule** (its D13 says the verdict stays S0's mechanism); S2's P1 is amended in its own contract. A spoken verdict that posts through the chat route with no `source` binds as it stands; if the speech HXI ever adds a `source` to spoken posts, it must add that value to `CAPTAIN_SOURCES`. | sections 5 (D9), 9, 13, 14 | the Architect, option B of four (an allow-list that fails closed) |
| R23 | **The section 6 example `instrument_path` is the measured path** on this machine (`C:/Program Files/Common Files/VST3/SWAM/Strings/SWAM Violin 3.vst3/Contents/x86_64-win/SWAM Violin 3.vst3`), which the spike scripts use and the worker's `load_host_config` accepts; the earlier example (without `SWAM/Strings/`) was refused by it. M6c's installer block and its test already use the measured path. | section 6 | the orchestrator, from M6c's finding; the Architect agreed |
| R24 | **numpy is a ProbOS core dependency** (`pyproject.toml:86`); only `pedalboard` and `sounddevice` are operator-only, GPL-boundary packages. M6b's `test_engine_imports_stay_inside_the_loader` therefore forbids those two outside the loader's body and does not forbid numpy. The wire `tail_s` may be 0.0: the engine passes `plan_render` a `total_s` strictly past the last event (or maps the refusal to `render_failed`). | sections 11 (M6), 12 | the orchestrator, from M6c's and M6a's findings; the Architect agreed on numpy |

### Revision 3f (2026-11-30; the Architect's M5 and merge decisions, the readings the reviews accepted at M4b, M5, M6a, M6b and M6c, and one smoke fix; text only, no code of its own)

**Amended by:** the HXI-lane orchestrator, 2026-11-30 ~00:46 MST (R25 rewritten 01:40 MST), applying the Architect's decisions: `arch-m5-r1-answer.txt` (`claude-architect` session `e74d9ba2-55e3-4e5f-964f-4d38aba04937`: R26, and R25's first form), **`arch-m5-r2-answer.txt` (session `4c39d334-2748-474e-8dad-0017e66e2358`: `Design: suspect`, R25 replaced by the positive Captain-conversation marker)**, `arch-s0-merge-answer.txt` (session `1fc7e269-6d4d-4ba1-bf27-57dc384ad52a`: R33, R34) and `arch-h3-answer.txt` (session `d685386f-a18b-4ddd-8808-38df9faf8b3b`, D-H3-1: R32). The wording of R25, R26 and R32 to R34 is the Architect's; R27 to R31 record readings that a review accepted.

| # | Change | Where | Source |
|---|---|---|---|
| R25 | **D12 is replaced, twice: the tool is offered and plays only in a Captain conversation, established by a positive per-run marker (round 2; the Architect ruled `Design: suspect` and replaced provenance by exclusion).** Round 1's rule (thread membership, plus `DISPATCHED_WORK_ITEM_RUN` set by `_handle_work_item_dispatch` for the AD-856 path and the AD-839 fallback) decided provenance by exclusion, so it failed open for every producer nobody marked. Round 2 found two more: the **conversation-pacing scheduler** (a thread-less synthetic `direct_message`, `from='pacing_scheduler'`, receives the agent's default DM thread from the executor, `cognitive_agent.py:980-1056`, so the thread check passes: one simulated play) and an **approved in-memory continuation** (`PromotedTurnContinuations` resumes it from the approval task, whose context carries no marker); the camera observer is a third case of the same chain. **Four non-Captain producers set `params['from'] == 'captain'`** (`cognitive_agent.py:2335`, `after_action.py:420`, `experience/commands/session.py:112`, `stand_down.py:479`), so `from` is not provenance. **The rule:** `CAPTAIN_CONVERSATION_AGENT` (a `ContextVar[str | None]` in the new `probos.execution.turn_provenance`, holding the **addressed agent's id**, so an inline agent-to-agent send inside a Captain turn is refused) must equal the run's own agent id; `DISPATCHED_WORK_ITEM_RUN` stays as a veto (a Captain request can run a dispatch inline); the four withheld context keys stay; the `thread_id` must name a chat thread whose `participants` include the agent. **It is set only by six entry points where the Captain's own words are sent, each by the context manager `captain_conversation(agent_id)` around its `intent_bus.send(...)` alone** (never the reply pipeline after it, so the pacing follow-up task and the sanity-gate retry inherit nothing): `routers/agents.py agent_chat`; `routers/chat.py` main chat (`_send_one`) and the inline-callsign path; `routers/thread_fanout.py` `_dispatch_intent` for round 0 without an opener (a keyword-only `captain_turn`; never the AD-935 cascade or the AD-970 kickoff); `startup/finalize.py _wire_deferred_turns._dispatch` (the AD-1230 replay: its only producer is `_hold_degraded_turn` inside `agent_chat`); and `experience/commands/session.py handle_message` (the Captain typing at his own console). **Every other producer fails closed:** the pacing scheduler, the camera observer, work items (both paths), synthetic `from="captain"` turns, external channels, federation, Yeoman, the cascade and the kickoff, **the sanity-gate retry (the Architect withdrew it from D12: it re-runs the whole turn, so a phrase already played could play again)**, a continuation resumed after an approval and a recovered promoted turn (no change to `turn_promotion.py`). A task the run creates inside the send (the first promoted background pass of a Captain turn) inherits the marker, as `DISPATCHED_WORK_ITEM_RUN` does; the NATS path drops it, so it fails closed. **The cost, stated:** the tool is not offered in a pass resumed after he approves a continue-ask. Rejected: option B2 (require the intent's own `thread_id`: it protects nothing extra and would break real Captain entries), a bool marker (an inline send to another agent would inherit it), a key in `dm.params`, and reading the thread's latest Captain entry. | sections 5 (D12), 8, 12, 14, 16, 20, 21 | the Architect, M5 round-2 findings 1 and 2 (`arch-m5-r2-answer.txt`, session `4c39d334-2748-474e-8dad-0017e66e2358`) |
| R26 | **Grants never widen the offer (D8).** `play_synth_phrase` is dropped from `granted_ids` unconditionally at its construction in `agentic_dispatch.py`, through a new `_BLOCK_ONLY_TOOL_IDS` frozenset (not `_GATED_TOOL_IDS`, whose contract is "re-offered through `check_permission`"). Its own block (enabled, allowlist, wiring, no plan mode, no confinement, no withheld context key, no work-item marker, the Captain-conversation marker present) is its only route, and a grant never counts as an allowlist entry: one mechanism, `music.crew_allowlist`, decides who may play. The offer is also withheld when the registry refuses the agent (an active restriction), so the offer and the permission agree. An existing `crew_grant_tool` grant for the tool has no effect, by design. | sections 5 (D8), 8 | the Architect, M5 round-1 finding 2 |
| R27 | **The tool's fault text (D-M5-1).** `ToolResult.error` is `"<reason>: <sentence>"` (the pinned message) for exactly the four faults `host_unavailable`, `host_failed`, `timeout` and `silent`; every other reason leaves it `None`. A take that cannot be opened (the records store failed) still plays, logs at ERROR, and the `played` result adds "This take was not recorded." | section 8 | the orchestrator (the M5 brief's D-M5-1); the round-1 reviewer accepted it |
| R28 | **The practice record's binding rules (M4b).** A take's verdict window closes at the first later request in its thread, and a request made while an earlier take is still publishing closes that take's window too. A take that cannot be bound yet stays pending: at most `MAX_PENDING_PER_THREAD = 20` per thread, the oldest requested dropped first and logged. A read that finds a full page of rows on one timestamp widens up to `MAX_TIED_ROWS = 2_000` rows and then leaves the record pending, never `none`, saying "at least 2000 rows share one timestamp". A cancelled binding restores the pending record inside a shield bounded by `RESTORE_TIMEOUT_S = 5.0`, re-queues the take and re-raises; a second cancellation waits for the restore. | section 9 | the orchestrator, from M4b's four review rounds (the Architect's round-three decision allowed the fourth) |
| R29 | **`RenderChunk` is a `NamedTuple`,** not a dataclass: the tests and the double load the worker file by path without putting it in `sys.modules`, and `dataclasses` looks the module up there for string annotations. **The padding rule:** `render_seconds` hands `plan_render` the latest event's time plus the tail plus **one sample**, because `plan_render` refuses an event at or after the render's end, `round(total_s * rate) / rate`, and a whole-sample pad survives the rounding; so the last note-off and a curve's last point are kept even with a `tail_s` of 0. A render over `MAX_RENDER_S` is `bad_request`. | section 11 (M6, 6a) | the orchestrator, from M6a's findings |
| R30 | **The pedalboard engine's accepted readings (M6b).** (1) `peak_dbfs` is the instrument's own peak before the click and before the cap, so a click can never hide a silent instrument (D17); `peak_scaled` says whether the cap scaled the mix. (2) The click is a 20 ms cosine burst, at 1 kHz (1.5 kHz on beat 1 of a bar), on both channels, at `click.level_dbfs`, on the sample nearest its beat, cut at the buffer end. (3) Output is a blocking `write` loop in 20 ms blocks, not a callback: `cancel` is seen before each block; the stereo render goes to the first two configured channels in order, one configured channel gets the mean, a third stays silent. (4) `output.device` has no default and is matched whole, case-insensitively, among WASAPI outputs with output channels; absent `channels` is `[1, 2]`, absent `exclusive` is shared; a channel the device lacks is exit 2 naming `output.channels`; the device is looked up before the plug-in loads. (5) A missing override name stops start-up before the warm-up, a missing `param` control name after it; read-back tolerance is 1e-3 and a NaN read-back is refused naming the key. (6) `device_busy` is PortAudio's `paDeviceUnavailable` or the host's device-in-use code, and the detail names the mode and both rates. (7) A `ValueError` from `plan_render` is `render_failed`; a pitch outside `pitch_range` is `out_of_range`; a block of the wrong shape is `render_failed`; `render` or `probe` after `close()` is `no_instrument`; `describe()` reports the configured `exclusive`. (8) The probe note runs 0.05 to 0.85 s of a 1 s render and is measured over 0.3 to 0.8 s. (9) G-B13: the plug-in's reported latency (882 samples at 44.1 kHz, 960 at 48 kHz) is not an added delay at `reset=False`, so D21's drop is not built. | sections 5 (D5, D6, D17, D21, D23), 6, 11 (M6) | the orchestrator, from M6b's review |
| R31 | **The smoke's `--intent` form.** Windows PowerShell 5.1 removes the double quotes from a native command's arguments, so section 15's `--intent '{"articulation": ...}'` cannot work there. The smoke reads strict JSON first, then a text whose every double quote is escaped as `\"` (what PowerShell 7 delivers for the form below), and refuses a text with its quotes removed or only some escaped, saying what to type. The Captain types `--intent '{\"articulation\": \"legato\", \"shape\": \"crescendo\"}'`, which works in both shells. | sections 11 (6c), 15 | the orchestrator, from M6c's findings |
| R32 | **The open-pipe rule (D-H3-1).** On Windows a thread blocked in a synchronous read of the inherited stdin pipe stalls any later native import or DLL load in the same process (measured by S1's H3 and re-run by the orchestrator; it holds with the main thread in `readline` and a job thread importing). `serve` reads stdin on the main thread and runs jobs on other threads, so **every native import happens in `load_pedalboard_engine` and the warm-up render runs before `serve` reads**; M6b's AST test pins it (every non-stdlib import is inside the loader, no dynamic import, `main` calls the factory before `serve`) and the loader's docstring states the rule. **A lazy attribute import counts too** (M6b round 1's F1): `np.fft` loads `numpy.fft._pocketfft_umath` on first use, which the probe's centroid reached on a job thread after `serve` had started, and an AST count of import statements cannot see it; the loader therefore exercises `numpy.fft` before serving (`np.fft.rfft(np.zeros(8))`), and a fresh-process test (`-I` child) snapshots the loaded native modules (`.pyd` or `.so`) after the loader and again after a full offline job cycle and asserts that none appears later. What it does not cover: the first `play` opens its audio stream (PortAudio and WASAPI DLLs) after `serve` starts. The real worker with its stdin held open completes `hello`, `health`, every probe, `stop` and `shutdown` (M6b's `wire_run.py`). Porting S1's `stdin_reader` (a `PeekNamedPipe` poll) to this worker is a follow-up (section 20). | sections 5 (D3, D21), 11 (M6), 12, 20 | the Architect, D-H3-1 |
| R33 | **Merging S0 needs no sound (the Architect, option B of two).** D-H3-1's condition, a `play` run on the vessel PC before the merge, cannot be met without the Captain's A2 go. A stall is contained: `play` has a deadline, a stall answers `timeout` and the client kills the worker (`host_client.py`), the vessel does not hang, and without `host.json` the tool stays off. His post-merge smoke drives `MusicHostClient`, which keeps the pipe open, so his `--note` and `--twinkle` are the open-pipe test on the real install path. **A `timeout` on `--note` or `--twinkle` stops the live check and files the P1 BF of section 20.** | sections 15, 20, 22 | the Architect, revising D-H3-1's merge condition |
| R34 | **`initialization_timeout` is not in S0.** `load_plugin(path, initialization_timeout=1.0)` loaded SWAM in 1.6 s instead of 10.6 s offline (the hello about 3 s instead of 21 s), but the 1.0 load ran second in one process (warm DLLs), once, and never through the worker's hello and read-back. M6b stays as reviewed. **A follow-up BF lands after the merge and before S1 H4:** `PLUGIN_INIT_TIMEOUT_S = 2.0`, a constant and not a `host.json` key, accepted offline (no sound) with three cold runs of the real worker to `hello` with stdin open, each showing `ok`, the same `state_sha256`, the read-back passing, a warm-up peak at or above `SILENT_DBFS` and within 3 dB of the default run's, and no silent-instrument WARNING; otherwise it stays 10.0. | sections 5 (D21), 19, 20 | the Architect, Q-B |
| R35 | **Round 3 of M5's review: three findings, one ruling (the Architect, `arch-m5-brake-answer.txt`, session `bab79064-d864-428d-955a-0ce11c87056c`; `Design: holds`).** (F1) The call-open greeting (`system_trigger`, `api_models.py:196-202`: "a system-originated trigger ... rather than a Captain utterance") is not the Captain's words, so `agent_chat` marks its send only when `req.system_trigger is not True` and sets `CAPTAIN_UTTERANCE_PARAM` (`"captain_utterance"`, in `probos.execution.turn_provenance`) in the params only then; the AD-1230 replay (`_wire_deferred_turns._dispatch`) marks only a held turn whose params carry that key as `True`, so a held greeting, or any held turn without the key, replays unmarked. **This reconciles with R25:** R25 rejected a key in `dm.params` as provenance that *the tool* reads, and nothing changes there: the tool and the offer read only the ContextVar. This key is the route's note to its own replay, read only by `_dispatch`; planting it anywhere else has no effect, because the queue's only producer is `_hold_degraded_turn` (`agents.py:2738-2770`, one caller at `:3759`). (F2) A thread includes an agent when it exists and either the agent is in its `participants` or its id is `MAIN_CHAT_THREAD_ID` (empty participants by design: implicit membership, `threads/__init__.py:1277-1295`); the Ship's Computer thread and every other empty-roster thread are refused. The pure rule is `thread_includes_agent` in `probos/threads/__init__.py`. R25's clause "a chat thread whose `participants` include the agent" is amended to this rule. (F3) One function, `in_conversation_thread` (`synth_phrase_tool.py`; fail closed: no store, a non-`str` or empty id, a read error or a missing thread is false), decides at the invoke **and at the offer**, where it is the last condition of the eligibility test, so a refused thread costs no permission check. The offer therefore reads one thread through the store (`to_thread`) per eligible offer, which round 3's "zero SQL during the offer" measurement did not include. The Architect's round-2 line 27 (the offer's rule without the thread) was his error; his property 1 stands. **Stated limit (D9, main chat):** a take's verdict there is the Captain's next words in a shared room, which may be addressed to another agent; each is still his own words, verbatim. | sections 5 (D9, D12), 8, 21 | the Architect, the round-three brake of M5 |

Two markers are used. `SPIKE-DEPENDENT` now marks only G-B8 and G-B13. `CAPTAIN-ANSWER` marks a question asked on #1935; the contract uses the stated default until he answers.

---

## 1. Problem (premise table; P1 to P15 verified at `38e5de63` and re-verified at `9ae5c29a`)

| # | Premise | Evidence |
|---|---|---|
| P1 | Nothing in ProbOS hosts an instrument or renders note events. | Absence at `9ae5c29a`: `rg -i music src/probos` finds only `creative/skills_registry.py:35,82,83`. No file imports `pedalboard`, `dawdreamer`, `sounddevice`, `mido` or `rtmidi`. |
| P2 | Music Composition exists only as a catalogue entry. | `src/probos/creative/skills_registry.py:82-86`. |
| P3 | Creative output already has a writer, wired at boot, and its tags are `["creative", medium, skill_id]`. | `creative/output_writer.py:67-139` (`publish(author_callsign, topic_slug, content, *, medium, skill_id, department="", classification=None) -> str`; tags at `:114`); `startup/finalize.py:227-249`. |
| P4 | A records write can update a file in place. | `knowledge/records_store.py:811-825` (AD-550). |
| P5 | The operator-tool pattern exists: a worker in the repo, its own venv under the gitignored `tools/`, reached over a JSON-lines pipe. | `scripts/kokoro_worker.py:1-30,171-220`; `scripts/kokoro-fetch.ps1:66-107`; `.gitignore:3`; `THIRD_PARTY_LICENSES.md:178-183` at `3ac56582` (`:169-174` at `9ae5c29a`). |
| P6 | The resident voice service is built around the Piper/Kokoro shape, on a voice executor shared with TTS. | `audio/tts/resident.py:103-127`, `:289-331`, `:481-531`. |
| P7 | DM tools are registered in `WorkItemAgenticExecutor._run_reserved`, one idempotent block per tool, then joined into one offer. | `cognitive/agentic_dispatch.py:3284-3308`, `:3635-3643`. |
| P8 | Plan mode keeps only the listed tools. Agent work is confined. An unlisted tool is `critical`. | `agentic_dispatch.py:3657-3662`; `cognitive/agent_mode.py:68-83`; `tools/effect_tiers.py:31-55`. |
| P9 | A tool's context carries `agent_id` and `thread_id` (the chat-thread store's id). | `agentic_dispatch.py:4056-4062`; `cognitive/cognitive_agent.py:980-1000`. |
| P10 | The Captain's words are stored in the chat thread with `role="captain"`. | `routers/agents.py:2991`, `:3050-3056`; `threads/__init__.py:189-196`, `:1560-1567`. |
| P11 | The conversational loop runs only for a 1:1 `direct_message` with `dm_agentic.enabled`. | `cognitive_agent.py:4884-4913`. |
| P12 | Agent identity comes from the registry, so the allowlist keys on `agent_type`. Ezri's profile callsign is still "Troi". | `agentic_dispatch.py:526-565`; `config/standing_orders/crew_profiles/counselor.yaml:1-2`; `config_models/experience.py:677-683`. |
| P13 | **The Captain's audio routing (2026-11-29).** Violin: interface input 3, the left channel of the WASAPI input endpoint `Analog (3+4) (RME Babyface Pro)`. Monitoring: interface outputs 3/4 (headphones), the WASAPI output endpoint of the same name. Speech mic: `Microphone (Logitech BRIO)`, a separate USB device. Windows lists the Babyface endpoints at 44.1 kHz and the BRIO at 48 kHz. | #1935 comments 7259393058 and 7259399557; spike `spike-a1-devices.txt:56` (output `Analog (3+4)`, out=2, 44100 Hz), `:64` (input `Analog (3+4)`, in=2, 44100 Hz), `:65` (BRIO, 48000 Hz). |
| P14 | **SWAM is silent without Expression, and Expression is CC11 on the Captain's install.** Setting the `expression` parameter from the host does not shape the sound. | Spike G-B2: no controller gives -180 dBFS; CC11 at 0/64/127 gives -21.5/-17.9/-10.9 dBFS; the parameter gives a flat -19 dBFS. |
| P15 | BF-1012 set the house pattern for intent → rules: a named intent looks up one shared rule table, and the record names the rule. | `src/probos/avatars/telemetry.py:63,284`; `audio/tts/kokoro_backend.py:73-83`. |
| P16 | **The Captain's positioning (2026-11-29).** Playing the violin is a skill Ezri acquires on top of general faculties (hearing non-speech sound; expressive output), not a bolt-on feature. SWAM-specific knowledge belongs to the skill or the instrument profile. Scope guard: build only what the violin needs. | #1935 comment 7259502461. |
| P17 | **The code is already close to the split.** The wire protocol takes curves by name through a structural type, and neither the worker nor the protocol names a violin control. The only tangle is `Intent` and `Note.marks` inside `phrase.py`. | `speech-ad1378:src/probos/music/protocol.py:83` (`class PerformanceLike(Protocol)`); `scripts/musichost_worker.py` has no match for `expression` (section 23); `phrase.py:61` `class Intent`, `:78` `class Note`. |
| P18 | **The M2 worker orders a joined same-pitch pair note-on first, and SWAM then drops the second note.** The M1b performer joins every touching legato pair, including same-pitch pairs. | `speech-ad1378:scripts/musichost_worker.py:257-269`; `performer.py:185-191`; fixture `captains_example.json:36` (13 joins over a Twinkle phrase with six same-pitch pairs); spike finding 1 (the level falls from -25 to -60 dBFS). |

## 2. Overview

S0 builds one general faculty and the first slice of one skill. Nothing in it touches `ui/`.

**The faculty: expressive output, `probos.audio.expressive`** (beside `audio/tts`, the speech output). It knows note events (pitch, onset, duration, velocity, legato join), musical time (tempo, key text, meter, count-in, click), and up to 8 named controller curves (seconds, values 0.0 to 1.0). It knows no instrument and no intent.
1. **The music host.** `scripts/musichost_worker.py` is one resident process the runtime supervises. It runs from the operator venv `tools/musichost/venv`, which cannot import `probos`. It speaks host-agnostic JSON lines (section 6). It reads the operator's **instrument profile** `tools/musichost/host.json` (engine, instrument, output device, control map, parameter overrides, safety limits). Its pedalboard engine (M6) loads SWAM and warms it up once. For each phrase it renders the phrase and the click offline with `reset=False`, caps the peak and plays the buffer through WASAPI. S0 is call and response, so offline render is enough; real-time playing is S4's problem.
2. **`probos.audio.expressive.host_client.MusicHostClient`** supervises the worker: start, hello, play, probe, stop, health, restart budget and shutdown.

**The skill: playing violin by ear, `probos.skills.violin`** (`skill_id` `violin_by_ear`).
3. **The intent** (`intent.py`): the closed vocabulary Ezri chooses from (dynamics, shape, articulation, vibrato, bow) and per-note marks. `read_take_request` splits the tool's input into the faculty's `Phrase` and the skill's `Interpretation`.
4. **The performer** (`performer.py`): pure, versioned rules (`RULES_ID = "violin/builtin/1"`) that turn the interpretation into curves for expression, bow pressure, vibrato depth and vibrato rate, plus the legato joins. It never changes a note.
5. **The practice record** (`practice_record.py`): `PracticeRecordService` writes one Ship's Records entry per take, `creative/{callsign}/music-take-{UTC stamp}-{take8}.md`, labelled `creative/music`. The verdict is the Captain's own chat messages, verbatim. No audio is captured or stored in S0.

**The tool `play_synth_phrase`** (`tools/synth_phrase_tool.py`) is the skill's handle on the effector. It imports both layers. It is offered only to a crew member whose `agent_type` is on `music.crew_allowlist` (empty by default), and only on a root conversational run. Its description names no instrument.

**Rejected heavier designs (one line each):**
- *Reuse `VoiceSynthesisService`*: it carries text and `output_file` only, has no request ids and no stop mid-request, and a 30-s phrase would take one of the four voice-executor slots TTS needs (P6).
- *A persistent lesson service with its own store*: that is S2.
- *A Captain-only verdict route or UI*: his voice already lands in the chat thread (P10).
- *A compiled host on the VST3 SDK (MIT) with PortAudio*: weeks of C++; H4, long term.
- *Real-time streaming*: S4.
- *The performer inside the worker*: the rules would sit outside ProbOS's tests and record, and would depend on the engine.
- *Agent-authored raw control points*: two levers on one sound, and a change no longer traceable to the rules.
- *Dense pre-sampled curves on the wire*: about 18,000 points for 45 s; breakpoints plus `interp` cross the boundary.
- *A learned performance model*: every change must be Ezri's choice and traceable.
- *An instrument or skill registry, plugin system or profile loader* (revision 3): there is one instrument and one skill. Plain imports and one `host.json` are enough (section 3b).
- *A `probos.music` compatibility shim* (revision 3): nothing outside the module's own files, its tests, the worker and this prompt imports it (section 23).
- *Resampling inside the worker* (revision 3): render at the device's own rate instead (D23).

## 3. The host decision (licences checked 2026-11-28; spike result 2026-11-29)

| Rank | Host | Licence | Result |
|---|---|---|---|
| **H1 (chosen and confirmed)** | Python worker venv with **`pedalboard` 0.9.26** for the plug-in and offline render, **`sounddevice` 0.5.6** for output, `numpy` 2.5.5 | pedalboard **GPL-3.0** (statically includes JUCE 6 and a VST3 SDK under GPLv3); sounddevice **MIT**; PortAudio **MIT-style**; numpy BSD-3 (with 0BSD, MIT, Zlib, CC0 parts per its metadata) | G-B1, B2, B3, B4, B7 and C1 pass on SWAM Violin 3 v3.12.4 (section 4). |
| H2 | DawDreamer (GPL-3.0) | GPL-3.0 | Not needed; not built. |
| H3 | MIDI out to SWAM's standalone app over a Windows MIDI Services loopback | MIT | Not needed; not built. Kept as the fallback if a later SWAM update breaks headless load. |
| H4 | A compiled host on the VST3 SDK 3.8 (MIT) | MIT | Long term; revisit at S4. |

`mido` is not installed: pedalboard takes MIDI as `(bytes, seconds)` tuples, which the worker builds with the stdlib. JUCE stays inside the worker venv. ASIO is not used: shared or exclusive WASAPI only (D23).

**Host-agnostic by construction:** the protocol carries only seconds, MIDI numbers, control names and unit floats. A host change means a new engine class in the worker and one `host.json` field. ProbOS code, config and tests do not change.

## 3b. The seams: faculties and the skill (the Architect's decision, 2026-11-29; binding)

**Decided at the Captain's request (comment 7259502461).** The faculty layer is general and crew-wide. The skill sits on top of it and holds all SWAM and violin knowledge, along with the instrument profile, which is the operator's.

| # | Item | Before | Revision 3 | Kind |
|---|---|---|---|---|
| 1 | Expressive-output package | `probos.music` | **`probos.audio.expressive`** (`__init__.py`, `phrase.py`, `protocol.py`, `host_client.py`) | rename (`git mv`) |
| 2 | `phrase.py` | holds `Intent`, `INTENT_CHOICES`, `INTENT_DEFAULTS`, `NOTE_MARKS`, `MAX_MARKS`, `_intent`, `_marks`; `Phrase.intent`, `Note.marks` | keeps note events, musical time, the seconds form, `pitch_number`, `validate_phrase`, `PhraseProblem`, `TAIL_S`. **`Phrase` loses `intent`; `Note` loses `marks`.** | boundary move |
| 3 | `protocol.py`, `host_client.py` (`MusicHostClient`) | `music/` | `audio/expressive/`, otherwise unchanged | rename |
| 4 | Worker, double, installer, smoke, `tools/musichost/` | | **keep the names.** One change: the `probe` op's held-note baseline comes from `host.json` `probe_hold` (section 6), so the worker never names a skill control. | none |
| 5 | `host.json` `controls`, `pitch_range`, `parameters`, state file | | keep, as the **instrument profile** (operator side) | none |
| 6 | Hearing faculty (S1) | none | **`probos.audio.hearing`**: the name only; no file in S0 | name |
| 7 | Skill namespace | none (no `src/probos/skills`) | **`probos.skills`** (package docstring: per-skill code; the machinery is `skill_framework.py`; no registry), then **`probos.skills.violin`** | new packages |
| 8 | Intent and marks | `phrase.py` | **`probos.skills.violin.intent`**: `Intent`, `INTENT_CHOICES`, `INTENT_DEFAULTS`, `NOTE_MARKS`, `MAX_MARKS`, `Interpretation(intent: Intent, marks: tuple[tuple[str, ...], ...])` (one entry per note, in the phrase's note order) and `read_take_request(raw, *, pitch_range, max_seconds) -> tuple[Phrase, Interpretation] \| PhraseProblem` | boundary move |
| 9 | `performer.py` | `music/` | `skills/violin/performer.py`; `perform(phrase, interpretation, *, controls, rules=RULES_V1, overrides=None)` | move and signature change |
| 10 | `RULES_ID` | `"builtin/1"` | **`"violin/builtin/1"`**; `RULES_VERSION` and `RULES_SHA256` unchanged (the hash covers only the table) | rename (only possible before any record exists) |
| 11 | `practice_record.py`, `PracticeRecordService` | planned under `music/` | `probos.skills.violin.practice_record` | placement |
| 12 | Record path, format, label | `creative/{callsign}/music-take-….md`, `probos.music.take`, `creative/music` | **keep** | none |
| 13 | Record tags | `medium="algorithmic"`, `skill_id="music_composition"` | **`medium="music"`, `skill_id="violin_by_ear"`**, plus a reserved `"recording": null` | name change |
| 14 | Skill id | none | `violin_by_ear`, display name "Violin, by ear". S0 uses it only as a tag; S2 registers it. | name |
| 15 | Tool | `play_synth_phrase`, `SynthPhraseTool`, `tools/synth_phrase_tool.py` | **keep**; imports both layers; its `DESCRIPTION` names no instrument | none |
| 16 | Config | `music` / `MusicConfig` with five fields | **keep exactly** (config keys are top level, `config.py:4028`) | none |
| 17 | Runtime and startup names | `runtime.music_host`, `runtime.practice_records`, `_wire_music`, `_close_music_host` | keep | none |
| 18 | Wire names | ops, `PROTOCOL_VERSION`, error codes, `SILENT_DBFS`, reserved `render`/`analyse` | keep | none |
| 19 | Tests | | `test_ad1378_s0_phrase.py` keeps the faculty tests; the new `test_ad1378_s0_intent.py` takes the intent and marks tests; the worker's constant-pin test is renamed `test_protocol_constants_equal_expressive_protocol`; the new AST guard is `test_expressive_faculty_imports_no_skill` | |

**Rules.**
- `read_take_request` reports faculty problems before skill problems. It calls `validate_phrase` on `raw` unchanged, with `caller_parameters=("intent",)` and `caller_note_keys=("marks",)`. The faculty allows those keys and lists them in every refusal that names the keys a request may carry. It never reads their values. Only when the faculty passes does the skill validate the intent and marks. Nothing is copied or stripped, so every message, including its key lists and note numbers, is the same text for the same input as before the split. *(Revision 3d, decided by the Architect: a copy-and-strip would drop `intent` and `marks` from the four faculty sentences that list the allowed keys.)* The tool's input schema does not change.
- The faculty (`probos.audio.expressive.*`) imports nothing from `probos.skills`. The skill may import the faculty. No existing layer rule covers `audio`, `music` or `skills` (`tests/test_layer_boundaries.py`: section 23), so the AST guard is the only enforcement.
- **Scope guard (not built in S0):** no hearing code or `audio/hearing/` file; no registry, plugin, entry point or profile loader; no second instrument profile, rule table, consumer or general "intent" contract in the faculty; no skill registration, qualification test or proficiency write; no audio capture, storage or management interface; no `probos.music` shim.
- **Where the skill machinery attaches (S2, not S0):** `SkillDefinition(skill_id="violin_by_ear", category=SkillCategory.ACQUIRED, origin="acquired")` (`skill_framework.py:613`), with `decay_rate_days` set on purpose, since the default of 14 idle days drops a level (`:621`); Ezri's `AgentSkillRecord` at her first lesson with `acquisition_source="mentoring"` (`:641`); and a `QualificationTest` (`cognitive/qualification.py:39`) in `probos.skills.violin.qualification`, mapped by `QualificationSkillBridge.register_mapping` (`cognitive/qual_skill_bridge.py:59`). **Blind spot:** "in tune" is trivially true of her own render, because MIDI pitches are exact. The qualification must measure reproduction by ear, not her synth's tuning.
- **Honest bandwidth:** `docs/architecture/expressive-output.md` (M6) says what the faculty expresses and what it does not, modelled on `docs/architecture/self-perception-framing.md`.
  - **It expresses:** notes (MIDI pitch within the profile's range, onset, duration, velocity, legato join) in musical time; up to 8 named curves (0.0 to 1.0, linear or step), mapped by the profile to CC, 14-bit CC or a plug-in parameter; a click; and an offline render played back with its peak capped.
  - **It does not express:** real-time or responsive playing (S4); pitch bend or microtonal intonation; any control the profile does not map (dropped and reported); timbre beyond the mapped controls and the fixed parameter overrides.
  - **It does not perceive:** it hears nothing (`heard: false`). Its only measurement is the render's peak, used to detect silence. It keeps no audio.
  - **Credit:** the notes and intent are Ezri's; the curves come from the skill's rules, whose id is in the record. Labelling: "playing a synthesizer voice". `hearing.md` comes with S1.
- **Nature, culture and nurture** (the Captain's open question, section 19): today a reset deletes `skills.db` (`__main__.py:2759`), so skill proficiency is nurture in code. Making a proven `violin_by_ear` nature would go through the AD-1341 channel. It does not block S0 to S2.

## 4. The spike: results (SWAM Violin 3 v3.12.4, offline renders only, 2026-11-29; #1935 comment 7260000614)

The orchestrator ran it with the Captain's installed plug-in, from a scratch folder outside every repository (pedalboard 0.9.26 in its own venv). Nothing has been played through the interface and no input has been read.

| Gate | Result | Evidence (the report; logs where quoted) |
|---|---|---|
| G-B1 headless load and activation | **PASS** | Loads through the **inner DLL path** `...\SWAM Violin 3.vst3\Contents\x86_64-win\SWAM Violin 3.vst3`; the bundle folder path fails the scan. Load 10.6 s, 140 parameters, latency 882 samples, no dialog. |
| G-B2 expression reaches the sound | **PASS, by CC11** | Silent without a controller (-180 dBFS); CC11 0/64/127 → -21.5/-17.9/-10.9 dBFS; the `expression` parameter gives a flat -19 dBFS. Expression is `{"cc": 11}`. |
| G-B3 headless state restore | **PASS, with the warm-up rule** | A state saved **after a `reset=True` render** restores in a fresh process: parameters read back at once and the sound follows (`instrument_body` CREMONA V3 → CATANIA, `rosin`, `bow_noise`, `reverb_mix`; `spike-b3f-restore-warm.txt:3-4`). A state saved before any `reset=True` render holds none of the changes (reproduced). Parameters set before the warm-up survive it and are held in the state saved afterwards (`spike-b3f-save-warm.txt:2,6`). |
| G-B4 30 s, four curves, 10 s or less | **PASS** | 30 s with 12,028 control events in 2.23 s at `reset=False` (`spike-b4-b11.txt:2`); 60 s in 4.2 s. |
| G-B7 controls mapped | **PASS** | Measured: CC11 `expression`, CC1 `vibrato_depth`, CC19 `vibrato_rate_hz`; also CC7 main volume, CC10 pan, CC64 sustain, CC90 reverb mix. **No CC reaches `bow_pressure`**, but the parameter is audible (0.05/0.5/0.95 → RMS -25.0/-23.8/-27.9 dBFS) and automatable in 10-ms chunks (`spike-b12-chunks.txt:10-21`). 3,000 chunked writes cost 0.58 s (`:24`). |
| G-B8 legato by overlap | **Not proven; not a blocker** (`SPIKE-DEPENDENT`, by ear) | A 30-ms overlap dips 5 to 9 dB at a fifth, the same as a detached pair. Fallback: `legato_overlap_s: 0.0`. The Captain judges by ear at `--twinkle` (section 15). |
| G-C1 no dialog, no dropouts | **PASS** | 6 minutes of held notes: 0 of 2,856 windows silent. Idle CPU after a render 0.3 % of one core (`spike-b4-b11.txt:3`). |
| G-B13 latency alignment (new) | **Measured in M6** (`SPIKE-DEPENDENT`) | The plug-in reports 882 samples (20 ms at 44.1 kHz). pedalboard's documentation does not say whether a `reset=False` render compensates it (section 23). M6 measures it and compensates if needed (D21). Pass: the instrument's onset lies within 25 ms of its click beat. |
| G-A2, G-A3, G-A5 | **Waiting for the Captain's go** (`CAPTAIN-ANSWER`) | A2: a 1-s 440 Hz tone at **-40 dBFS** through the output `Analog (3+4) (RME Babyface Pro)` (WASAPI), at the device's rate. A3: does that stream coexist with the browser's TTS output (which endpoint is it?). A5 (for S1): read input 3 for 10 s while he plays, numbers only. |

**Engine facts (spike findings 2 to 4; they define D21):**
- Every `reset=True` render costs about **10.2 s** (ten of eleven runs 10.18 to 10.35 s; one outlier 0.43 s). A `reset=False` render costs about **0.09 s per second of audio** (`spike-b10-resetcost.txt:1-16`).
- Plug-in state carries between `reset=False` renders. A held note keeps sounding into the next render, CC123 at t = 0 releases it, and a normal release leaves about -50 dBFS for the next second (`spike-b4-b11.txt:5-11`).
- SWAM is **not bit-deterministic**: identical renders differ by about 0.5 dB in peak.
- **The measured `controls` block** for `host.json`: `{"expression": {"cc": 11}, "vibrato_depth": {"cc": 1}, "vibrato_rate": {"cc": 19}, "bow_pressure": {"param": "bow_pressure"}}`.

**What you must NOT do on the Captain's machine** (still binding for A2, A3, A5 and M6's measurements): install anything outside the scratch directory or `tools/musichost/`; change Windows default devices, TotalMix routing or driver settings; activate, deactivate or move a plug-in licence; touch `D:\ProbOS`, the vessel or `config/system.yaml`; record anything or write any audio buffer to disk; open exclusive mode on a device he is using; play anything above -40 dBFS before he has confirmed the level, and anything at all before his go; leave a process running.

### 4a. Routing, the speech mic and retention (the Captain's answers)

| Fact | S0 | S1 / S2 inherit |
|---|---|---|
| **Monitoring output:** interface outputs 3/4 (headphones) = WASAPI output endpoint `Analog (3+4) (RME Babyface Pro)`, **device channels 1/2** (channels count from 1 within the Windows device). | `host.json` `output.device` names it, `channels: [1, 2]`. The lookup selects a WASAPI device by name **with output channels** (an input endpoint has the same name: P13). | |
| **Ezri's spoken voice** (revision 3a): through his headphones. The browser's output device is set to `Analog (3+4)`, **his Windows or Chrome setting, not ProbOS's**: the HXI sets no output device (no `setSinkId` or `selectAudioOutput` in `ui/src`; TTS plays through `new Audio(...)`, `ui/src/audio/voice.ts:733`, `:843`, and UI sounds through an `AudioContext`, `ui/src/audio/soundEngine.ts:22`, both to the browser's output). That does not matter for S0: in shared mode (D23) her voice and SWAM share the device, and if the browser's output is elsewhere her voice plays there and the music is unaffected. The HXI's UI sounds go to the same headphones. | The music host opens `Analog (3+4)` in shared mode (D23). | **S1:** G-H7 checks that her voice in the headphones does not reach input 3. |
| **Violin input:** interface input 3 = WASAPI input endpoint `Analog (3+4) (RME Babyface Pro)`, **device channel 1 of 2**; ignore channel 2. | **S0 reads no input.** | **S1** (hearing): open that endpoint, take channel 1 only. |
| **Speech mic:** `Microphone (Logitech BRIO)`, a separate device, through the existing voice path (echo cancellation and noise suppression on). | untouched | **S1 test cases (the Captain's):** `test_captains_speech_reaches_ezri_as_speech_while_he_plays`; `test_violin_never_appears_in_the_transcript`; `test_quiet_acoustic_sound_of_an_electric_violin_reaching_the_brio_is_not_transcribed`. Each needs a CI form (synthetic or fixture signals through the speech path's gate) and a live form in the Captain's S1 check. |
| **Retention:** keep lesson and practice recordings indefinitely; no expiry, decay, dream pruning or archive; only the Captain deletes, in the HXI, with confirmation; no agent deletes; the lesson record survives a deletion, marked "removed by the Captain on <date>"; solo practice uses only recordings that still exist; storage under the vessel's data directory. | **S0 writes no audio, because it captures none.** Protocol v1 has no audio field. The take record reserves `"recording": null` and says `audio_kept: false`. | **S2:** storage under the vessel's data directory (on the Captain's machine `%LOCALAPPDATA%\ProbOS\data`), never the repo; the HXI lists by date and lesson, plays and deletes one or several, the Captain only, with confirmation; no delete tool for any agent; the record and episode keep the figures and gain "removed by the Captain on <date>"; recordings and `creative/music` records are excluded from decay, pruning and archive, with a test under BF-1018's clock. **SP:** skips deleted recordings and never reconstructs them. |

## 5. Decisions

| # | Decision | Reason |
|---|---|---|
| D1 | **H1 (pedalboard), confirmed by the spike** (G-B1, B2, B3, B4, B7, C1). M6 builds only the pedalboard engine. | Section 4. H2 and H3 are not speculative code. |
| D2 | A new sibling client `probos.audio.expressive.host_client`, not `VoiceSynthesisService`. It reuses `trusted_command_env`, the BF-280 pattern and BF-918's stderr-to-file. | P6. |
| D3 | **The GPL boundary:** the worker lives in the repo at `scripts/musichost_worker.py` (Apache-2.0), imports only the stdlib at module level, and imports `pedalboard`, `sounddevice` and `numpy` only inside the engine loader. It runs only from `tools/musichost/venv`, which cannot import `probos`, and it exchanges only note events, control names and status. No module under `src/probos` imports any of them, and a test enforces this. **Nothing native is imported after `serve` starts (revision 3f, R32):** the loader and the warm-up render run before the worker reads stdin, so the Windows open-pipe stall cannot reach an import. | The AD-738g precedent (`THIRD_PARTY_LICENSES.md:77-80,178-183` at `3ac56582`). |
| D4 | Machine, instrument and engine settings live in the operator's `tools/musichost/host.json` (the instrument profile), which only the worker reads. `system.yaml` gets five fields (D7). | A host or preset change does not change the config contract. |
| D5 | Offline render, then play. The worker scales a render whose peak exceeds `max_peak_dbfs` (default -6 dBFS) down to that peak, and logs it. | Hearing safety with headphones. |
| D6 | The click is rendered by the worker into the same buffer as the instrument, sample-aligned (after the G-B13 compensation, D21), at `click.level_dbfs` (default -18). | One clock. |
| D7 | Config `music` (`MusicConfig`), **off by default**: `enabled: false`, `crew_allowlist: []`, `python_path`, `host_config_path`, `max_phrase_seconds: 45`. Unchanged by the seams. | P12. |
| D8 | "Creative, no write or approval effects": as revision 2 (the only effect is sound; the service writes the record; no approval on its one route; withheld from plan mode, confined work and child runs; `critical` by omission; serial). **Grants never widen the offer (revision 3f, R26):** `play_synth_phrase` is dropped from `granted_ids` unconditionally, so its own block (enabled, allowlist, wiring, no plan mode, no confinement, no withheld key, no work-item marker, the Captain-conversation marker present) is its only route; an active restriction withholds it. | P8. |
| D9 | The verdict comes from the chat thread, as in revision 2, **narrowed in revision 3e to the Captain's own words.** A message is bound only when `role == "captain"` **and** its `metadata` is a mapping whose `source` is absent or is in `CAPTAIN_SOURCES` (`inline_callsign`, `multi_agent_chat`, `captain_chat_vision`: the HXI chat routes, measured 2026-11-29; the Captain's DM path writes no `source`). Every other `role="captain"` row is skipped, notably AD-839's work-item dispatch (`source: "work_item_dispatch"`: an agent-authored title and description, `cognitive_agent.py:2314-2322`). This fails closed: a new Captain channel that sets a `source` is added to the set on purpose, and until then its messages are not bound. A skipped row does not use up one of the three verdict slots. **In the main chat (R35) the bound words are the Captain's next words in a shared room, which may be addressed to another agent; each is still his own, verbatim (follow-up GI narrows it to messages that address the agent).** | Honest and verbatim; nothing an agent wrote is attributed to him. |
| D10 | One record entry per take. | Bounded size. |
| D11 | **Audio retention: answered (2026-11-29, section 4a).** **S0 reads no input and writes no audio**: no capture, no file, no audio field in protocol v1, `audio_kept: false`, `recording: null`. S1 inherits the input routing and its three test cases. S2 inherits storage, management, deletion and the retention guards. SP inherits "existing recordings only". | The Captain's answers. Nothing in them forces anything into S0. |
| D12 | **The tool is offered and plays only in a Captain conversation (revision 3f, R25).** The run holds `CAPTAIN_CONVERSATION_AGENT` equal to its own agent id, with no `DISPATCHED_WORK_ITEM_RUN`, no withheld context key, and a `thread_id` naming a chat thread that exists and includes the agent: the agent is in its `participants`, or it is the main chat (`MAIN_CHAT_THREAD_ID`, whose participants are empty by design), and nothing else; the offer and the invoke ask one function (`in_conversation_thread`, over the pure rule `thread_includes_agent`; R35). The marker is set only by the six entry points where the Captain's own words are sent: `agent_chat` (not for a `system_trigger` request, the call-open greeting), main chat, the inline-callsign path, thread fan-out round 0 without an opener, the AD-1230 replay (only a held turn whose params carry `CAPTAIN_UTTERANCE_PARAM`, which `agent_chat` sets only for a Captain utterance) and the CLI session, each around its `intent_bus.send(...)` alone. Every other producer fails closed: the call-open greeting, the pacing scheduler, the camera observer, work items, synthetic `from="captain"` turns, external channels, federation, Yeoman, the AD-935 cascade, the AD-970 kickoff, the sanity-gate retry, and any pass resumed from another task (a continuation resumed after an approval, a recovered promoted turn). Thread membership is necessary, not sufficient, and `params["from"]` is not provenance. | Keeps a scheduled run, a work item an agent wrote, or any synthetic turn from playing through his headphones: a fail-closed rule needs no list of the producers that are not the Captain. |
| D13 | One phrase at a time ship-wide; a second call gets `busy`; no queue. | One instrument. |
| D14 | **Curves on the wire (protocol v1):** as revision 2 (seconds from the phrase start; values 0.0 to 1.0; `linear` or `step`; caps 1,200 / 4,096 / 8; the worker's `expand_curves`; 7-bit and 14-bit; repeats dropped; **each curve's first value at render time 0**; more than 50,000 events is `bad_request`; an unknown name is `unknown_control`). **Revision 3:** the render plan puts **CC123 (all notes off) first at t = 0**, before the first values and any note-on (D21). Parameter targets are written in **`PARAM_BLOCK_S = 0.01`** chunks (measured: 3,000 writes in 0.58 s). | The spike (section 4, findings 2 and 3). |
| D15 | **The performer layer is skill-side** (`src/probos/skills/violin/performer.py`, stdlib only): pure and deterministic, with `RULES_V1`, **`RULES_ID = "violin/builtin/1"`**, `RULES_VERSION = 1`, a pinned `RULES_SHA256`, per-rule `k` in 0.0 to 2.0, and `overrides`. It shapes curves and joins only. **Revision 3:** it never joins a same-pitch pair (D20). That join condition is code, not table, so the hash is unchanged. No record exists yet, so version 1 is defined as the repaired behaviour, and `captains_example` is regenerated in the same commit. | Seams row 10; D20. |
| D16 | **"Read from the plug-in" means measured.** Done: B7 measured the map (section 4). At run time the worker checks every `{"param": ...}` and every `parameters` name against `plugin.parameters` (exit 2 naming the first missing one). Hello reports the map and the setup hash (D22). `probe` re-measures offline. `musichost_smoke.py --controls` prints the result. | The record traces a sound change to rules, map or setup. |
| D17 | A render below `SILENT_DBFS = -70.0` is `silent`, never `played`. SWAM's 0.5 dB non-determinism does not reach this threshold. | P14. |
| D18 | Ezri chooses the intent, not the points. | The Captain's wording. |
| D19 | **The seams of section 3b**, built as M3b in two commits after M3 commits: (a) moves only, (b) the split. | The Captain's request; renames are cheap only before merge. |
| D20 | **Same-pitch joins (the spike's finding 1).** In MIDI a note-off is matched by pitch and channel only, so a same-pitch note-on before the previous note-off is ambiguous on every receiver. SWAM ends the second note at the first note-off. **Faculty rule** (`order_note_events`): for each note, the note-off time is its end, plus `legato_overlap_s` only if it is joined. If a later note of the **same pitch** starts at or before that time (and after this note's onset), the note-off moves to that onset, sorts **before** that note-on, and gets no overlap. This covers the touching joined pair, an overlapping pair, and an overlap that would push a note-off past a same-pitch onset. **Skill rule** (`_joins`): a pair is joined only if the notes touch, the articulation is `legato`, the next note has no `accent`, **and the pitches differ** (a same-pitch legato pair is re-bowed, not slurred). | The spike (the level falls from -25 to -60 dBFS); prior art: DAW editors shorten the earlier note and write the note-off first (section 16). Two layers: the faculty is correct for any phrase, and the skill never asks for the ambiguous case. |
| D21 | **The engine procedure (pedalboard, M6).** (1) Resolve the instrument path (inner-DLL rule, section 6). (2) `load_plugin` (about 10.6 s); refuse a plug-in that is not an instrument (exit 2). (3) If `instrument_state_path` is set, assign `raw_state` (any point before the warm-up works). (4) Apply the `parameters` overrides by `raw_value`. (5) **One warm-up `reset=True` render** (about 10.2 s): a 0.5-s held note at the probe pitch with `probe_hold` values, then all notes off. Log its peak, with a WARNING if it is below `SILENT_DBFS`. (6) Read back every override (within 1e-3, else exit 2) and check the control map. (7) Build the `describe()` dict once. **The hello therefore takes about 21 s.** For every `play` and `probe`: render with **`reset=False`** only, in chunks (`PARAM_BLOCK_S` when any target is a parameter, else `RENDER_CHUNK_S = 1.0`), checking `cancel` between chunks. Each render starts with CC123 at t = 0 and releases every note (`order_note_events` gives every note a note-off). Render at the output device's rate. If G-B13 shows the latency is not compensated, render `latency` extra samples and drop the first `latency`. **No `reset=True` after start-up**, since one would cost 10 s inside a play's deadline. **`describe()` touches no plug-in object** and returns a copy of the start-up dict, so it is safe from the reader thread while a phrase renders. No test compares audio bytes (SWAM is not bit-deterministic). **Revision 3f (R34):** `load_plugin` keeps its default `initialization_timeout` (10 s, which SWAM runs to the end of); a shorter one is a follow-up BF after the merge. | Section 4. |
| D22 | **The instrument setup is named parameter overrides** (`host.json` `parameters`: plug-in parameter name → `raw_value` 0.0 to 1.0, at most 64 entries), applied **before** the warm-up and read back after it. The spike shows parameters set before the warm-up survive it (G-B3). `instrument_state_path` stays optional (default `null`) for a state saved after a `reset=True` render; overrides apply after the state. A `parameters` name may not also be a `{"param": ...}` control target (exit 2). **Hello's `state_sha256`** is the sha256 of the canonical JSON `{"state": <sha256 hex of the state file's bytes> \| null, "parameters": {sorted overrides}}`, or `null` when neither is set. No op and no known field changes; the hello gains one optional field, `parameters_available`, which the client ignores (section 6). | Chosen over a `--save-state` command (it needs a new worker op or CLI writing a binary the worker then trusts, and the warm-up rule makes a wrong save silent) and over a state from SWAM's standalone app (its state format is unverified against VST3 `raw_state`). The Captain's settings that were measured (`instrument_body`, `rosin`, `bow_noise`, `reverb_mix`, main volume) are all parameters. Overrides are readable, diffable and hashed into every record. |
| D23 | **Output device:** a WASAPI device chosen by name among devices with output channels. `output.sample_rate` is `null` by default, meaning the device's default rate (44.1 kHz on the Babyface today); the worker renders at that rate and does not resample. A configured rate the stream will not open is `device_unavailable`, naming both rates. `exclusive` is the Captain's setting. **The example file says `false` (shared mode, revision 3a):** SWAM and Ezri's spoken voice, which the browser plays to the same `Analog (3+4)` output, share the device through the Windows audio engine. `true` is an explicit opt-in (Windows "Allow applications to take exclusive control" must be on); in exclusive mode the browser cannot play her voice on that device while a phrase plays. **There is no silent fallback in either direction.** A failed open is `device_busy` or `device_unavailable`, naming the mode, and the smoke run says what to change. **Shared:** `device_busy` means another program holds the device exclusively (close it, or turn off its exclusive control); `device_unavailable` names the device, or both rates when the stream will not open at the configured rate (set `output.sample_rate` to `null`, the Windows format's rate). **Exclusive:** `device_busy` means another program, the browser's voice included, is using the device (stop it, or set `"exclusive": false`); `device_unavailable` as in shared mode. `--contract` lists the mode it opened. | P13; the spike's A1 listing; the Captain's comment 7261028188. A hidden fallback would hide which mode is in force. |

## 6. The worker boundary and protocol (v1)

**Process.** `MusicHostClient` starts `<python_path> -I scripts/musichost_worker.py --host-config <host_config_path>` with `env=trusted_command_env()`, stdin and stdout as pipes, and stderr to `<tempdir>/stderr.log`. Paths are anchored as Kokoro's are (`audio/tts/piper_backend.py:62-82`). It starts lazily on the first call that needs it, and there is no prewarm in S0. **The first call after a vessel start waits about 21 s for the hello** (D21; section 20, follow-up 3).

**Lines.** One ASCII JSON object per line each way. Every request has `"v": 1`, a 32-hex `"id"` and an `"op"`; every reply has `"v": 1`, the same `"id"` and `"ok"`.

| op | Request fields | Reply on success | Notes |
|---|---|---|---|
| `hello` | none | `engine`, `engine_version`, `instrument` (≤ 120 chars), `controls` (sorted names, ≤ 32), `control_map` (name → `"cc11"`, `"cc1/33"` or `"param:<name>"`), `control_rate_hz`, `legato_overlap_s`, `state_sha256` (the setup hash, D22), `pitch_range`, `sample_rate` (the render rate actually used), `output`, `exclusive`, `max_peak_dbfs`; **optional** `parameters_available` (pedalboard engine only, M6: a list of at most 160 `{"name", "raw_value", "text"}` read once at start-up, for `musichost_smoke.py --parameters`) | Sent once after spawn, after the warm-up (about 21 s). The client caches it. `decode_reply` ignores `parameters_available` (forward compatibility, below), so M1 and M3 do not change. |
| `play` | `phrase`: `{"notes": [{"pitch", "start_s", "dur_s", "vel", "join"}], "curves": [...], "click": {...} \| null, "tail_s"}` | `played_s`, `peak_dbfs` (finite; below -200 sent as -200.0), `peak_scaled`, `control_events`, `started_ns`, `ended_ns` | **`join` true means "slur into the next note of a different pitch".** The worker sends that note-on before this note-off at the shared instant, delaying this note-off by `legato_overlap_s`, **except** where D20's same-pitch rule applies (note-off first, clamped, no delay). Blocks until played; `stop`, `health` and `shutdown` are served meanwhile; another `play` or `probe` gets `busy`. |
| `probe` | `controls`: list of names (required) | `effects`: name → `{"rms_db_delta", "centroid_hz_delta", "param_moved"}` | Offline only. It renders a held note at `probe_hold.pitch` (default A4 if in range, else the range's midpoint) with every other control held at its `probe_hold` value, and the probed control at 0.2 and then 0.8. It uses `reset=False` with CC123 first, plays nothing and keeps nothing. An engine that cannot render answers `unsupported`. |
| `stop` | `target` | `{}` | Acknowledged for any target; cancels only the playing job; the acknowledgement is written before the play's `cancelled` reply. |
| `health` | none | `state` (`idle` or `playing`) | `probe` runs on the job thread, so `health` says `playing` during it too. |
| `shutdown` | none | `{}` | Job replies are suppressed; the acknowledgement is the last line; exit 0. End of stdin also exits 0 (a play interrupted by EOF gets no reply). A worker whose client is quiet holds the engine until end of input, whether or not its stdout still works. |

**Error replies:** `{"ok": false, "error": <code>, "detail": <≤ 300 chars>}`, codes from the closed set `bad_request`, `unknown_op`, `unknown_control`, `out_of_range`, `busy`, `cancelled`, `device_unavailable`, `device_busy`, `render_failed`, `no_instrument`, `unsupported`. An engine code outside the set becomes `render_failed`. A NaN peak is `render_failed`.
**Forward compatibility:** the worker rejects an unknown request field (`bad_request`); `decode_reply` ignores unknown reply fields. `render` and `analyse` are reserved for SP.
**Exit codes:** 0 (EOF; shutdown; or, at the next request line, a client that has gone or left `MAX_PENDING_REPLIES` replies unread); 2 (cannot start: `host.json: <key>: <problem>` from `HostConfigError(key, problem)`, unknown engine, import failure, the instrument does not load or is not an instrument, a missing `param` or `parameters` name, an override that does not read back, the output device not found); 3 (an unreadable line, including a line over 1 MiB); 4 (`v != 1`). `stdout` carries protocol lines only.

**M2's round-1 readings, adopted** (the Builder's 13 readings, review brief property 7):
- Unknown keys are refused at every level of `host.json`. `v`, `engine` and `pitch_range` are required.
- A 14-bit event carries the whole 14-bit number under the target `cc<msb>/<lsb>`, and the engine splits it. `control_events` counts tuples.
- The sample grid is `k / rate_hz`, strictly between breakpoints; at equal-time points the later one wins.
- Event times are rounded to 1 µs, and repeats are dropped per curve.
- A curve needing more than 50,000 samples is `bad_request`.
- There is no upper bound on a curve time in the worker; the client bounds it.
- `probe` without `controls` is `bad_request`.
- The `stop`/`cancelled` order, the job thread and the `shutdown` order are as in the table above.
- Peaks are finite (floor -200.0, `None` as `null`). Engine codes outside the set and their detail are cut as above. The instrument name is cut to 120 characters.
- The double's options, and its exports `write_host_config` and `HOST_CONFIG`, are as built.
- **Reversed by revision 3:** "same-pitch joined pairs follow the same rule, left to the engine". D20 now applies in `order_note_events`. Every engine calls that function, so no engine handles it itself. The reviews' further readings will be added here by the addendum.

**ProbOS-side timeouts** (constants in `probos.audio.expressive.host_client`, set from the spike in M6):
- `HELLO_TIMEOUT_S = 90.0` **stays**: the hello measures about 21 s (load 10.6 + warm-up 10.2), so this leaves 4.3 times the measured value for a loaded machine.
- **`RENDER_MARGIN_S = 25.0`** (was 20.0). The play deadline is `phrase.total_s + RENDER_MARGIN_S`, and playback itself lasts `total_s`, so the margin must cover the render before playback. The worst measured render ratio at `reset=False` is 0.09 s per second of audio. Parameter chunking adds 0.19 ms per 10-ms chunk, which is 0.019 s per second, for about 0.11 s per second in all. At the config ceiling `max_phrase_seconds = 120`, that is 13.2 s; with G-B4's rule of the measured time plus 50 % it is 19.8 s, and adding about 1 s for opening and closing the stream gives 20.8 s. 25.0 leaves about 4 s more. At the default 45 s, the need is about 8.4 s.
- `STOP_GRACE_S = 3.0` **stays**, because the engine checks `cancel` between render chunks of at most 1 s of audio (about 0.1 s of work) and between output blocks.
- `HEALTH_TIMEOUT_S = 5.0` stays.

**Crash and restart.** As revision 2 and M3: `host_failed` mid-play, with the exit code and a stderr tail of at most 500 bytes in the log only; `MAX_RESTARTS = 3` in `RESTART_WINDOW_S = 600`; `host_unavailable` past the budget. **Each respawn costs about 21 s** (the warm-up), so the budget also bounds that cost.

**Shutdown.** `MusicHostClient.close()` is synchronous and idempotent and never raises. It sends `shutdown`, waits 1 s, kills, closes the pipes and removes the tempdir. It is called from `startup/shutdown.py` next to `_close_voice_synthesis` (`:1667-1668`).

**`tools/musichost/` layout (operator, gitignored):** `venv/`, `host.json` (the Captain's), `host.example.json` (written by the installer, never overwriting `host.json`), `state/` (optional).

**`host.json` v1** (read only by the worker; validated at start; exit 2 naming the first bad key):
```json
{"v": 1, "engine": "pedalboard",
 "instrument_path": "C:/Program Files/Common Files/VST3/SWAM/Strings/SWAM Violin 3.vst3/Contents/x86_64-win/SWAM Violin 3.vst3",
 "instrument_state_path": null,
 "parameters": {},
 "output": {"device": "Analog (3+4) (RME Babyface Pro)", "channels": [1, 2], "exclusive": false, "sample_rate": null},
 "pitch_range": [55, 100], "max_peak_dbfs": -6.0,
 "click": {"level_dbfs": -18.0},
 "control_rate_hz": 100, "legato_overlap_s": 0.0,
 "probe_hold": {"pitch": 69, "values": {"expression": 0.6}},
 "controls": {"expression": {"cc": 11}, "vibrato_depth": {"cc": 1},
              "vibrato_rate": {"cc": 19}, "bow_pressure": {"param": "bow_pressure"}}}
```
- **`instrument_path`, the inner-DLL rule:** name the inner file `<bundle>.vst3\Contents\x86_64-win\<name>.vst3`. If the path names a bundle directory and that inner file exists, the worker uses the inner file and logs it (`resolve_instrument_path`). Otherwise it exits 2 with `instrument_path: not a VST3 file; name <bundle>\Contents\x86_64-win\<name>.vst3`.
- `parameters`: name → finite `raw_value` 0.0 to 1.0, at most 64, per D22. The Captain fills it from his SWAM settings, for example `{"instrument_body": 1.0, "rosin": 0.8}`, after reading the names and values with `musichost_smoke.py --parameters` (M6).
- `probe_hold`: `pitch` within `pitch_range`, and `values` naming only mapped controls (0.0 to 1.0). It is the faculty's held-note baseline, so the worker itself names no skill control.
- `controls`: **the measured map** (section 4). A control maps to `{"cc": 0-127}`, `{"cc": 0-31, "lsb_cc": cc+32}` or `{"param": "<name>"}`.
- `legato_overlap_s` is 0.0 to 0.05, with 0.0 for SWAM (G-B8 not proven). `control_rate_hz` is 25 to 200. `pitch_range` [55, 100] is the violin's G3 upward.
- `output.channels` count from 1 within the Windows device: interface outputs 3/4 are device channels 1/2.

## 7. The note-event model: the faculty's phrase and the skill's intent

The agent writes in beats. ProbOS validates the phrase and converts it to seconds for the worker.

**Faculty, `probos.audio.expressive.phrase`** (pure, stdlib only):
- **Phrase:** `tempo_bpm` (30 to 240), `key` (≤ 24 chars, recorded as given), `time_signature` (`"N/D"`, default `"4/4"`), `count_in_beats` (0 to 8, default 4), `click` (default true), `title` (≤ 80 chars, optional), `notes` (1 to 256).
- **Note:** `pitch` (an int 0 to 127, or a name such as `F#4`; C4 = 60), `beat` (≥ 0), `beats` (> 0, ≤ 32) and `velocity` (1 to 127, default 80).
- **Limits:** every pitch inside the hello `pitch_range`. Total seconds = count-in + phrase + `TAIL_S` (1.0), which must be at most `music.max_phrase_seconds`. Every number is finite, a bool is not a number, and unknown keys are refused.
- `validate_phrase(raw, *, pitch_range, max_seconds, caller_parameters: Sequence[str] = (), caller_note_keys: Sequence[str] = ()) -> Phrase | PhraseProblem`. `caller_parameters` and `caller_note_keys` name the top-level and per-note keys the caller reads itself. They must not name a faculty key. They are allowed and listed after the faculty's own keys, and never read. With the defaults, a call allows and lists exactly `PHRASE_KEYS` and `NOTE_KEYS`. The faculty names no skill key. `Phrase` (frozen) holds the normalised beats form and the seconds form (`count_in_s`, `phrase_s`, `total_s`).

**Skill, `probos.skills.violin.intent`** (pure, stdlib only):
- **Intent (closed vocabulary):** `dynamics` `pp|p|mp|mf|f|ff` (default `mf`); `shape` `steady|crescendo|diminuendo|swell` (`steady`); `shape_amount` `slight|moderate|strong` (`moderate`); `articulation` `legato|detache|staccato|marcato` (`detache`); `vibrato` `none|long_notes|all` (`long_notes`); `vibrato_width` `narrow|medium|wide` (`medium`); `vibrato_speed` `slow|medium|fast` (`medium`); `bow` `light|normal|firm` (`normal`).
- **Marks** per note: at most 3, no duplicates, from `accent`, `tenuto`, `vibrato`, `no_vibrato` (the last two exclusive); default `[]`.
- An unknown key or value is `invalid_phrase`, and the sentence lists the allowed values. The agent cannot pass `controls` or curves.
- `read_take_request(raw, *, pitch_range, max_seconds) -> tuple[Phrase, Interpretation] | PhraseProblem`, per section 3b's rule (faculty problems first).

**Cancellation:** if the tool's task is cancelled, the client sends `stop` and re-raises `CancelledError` after the play reply or after `STOP_GRACE_S`. The deadline sends `stop` too.

## 7b. The performer layer (`probos.skills.violin.performer`, pure, stdlib only; D15)

**API.** `perform(phrase: Phrase, interpretation: Interpretation, *, controls: Collection[str], rules: Mapping = RULES_V1, overrides: Mapping[str, float] | None = None) -> Performance`. `interpretation.marks` must hold one entry per note, or `perform` raises `ValueError` (revision 3d, R21). `Performance` (frozen) holds:
- `curves` (sorted by name);
- `joins` (one per note, in the phrase's order);
- `dropped_controls`;
- `rules_id`;
- `rules_sha256` (of the resolved table);
- `overrides`.

The helpers are `canonical_json`, `curve_sha256` and `summarise`. `Performance` satisfies the faculty's `PerformanceLike`.

**What it may change:** the four curves and the joins. **What it may not:** any pitch, onset, written duration, velocity, the tempo, the note count or the click. **Joins (revision 3):** a note is joined to the next note in `(start_s, pitch)` order only if they touch (|gap| < 1e-6 s), the articulation is `legato`, the next note has no `accent`, **and the two pitches differ** (D20).

**`RULES_V1`:** unchanged from revision 2 (`dynamic_level`, `phrase_shape`, `note_envelope`, `accent`, `bow_coupling`, `vibrato_onset`, `vibrato_rate`, with the parameters and effects of the revision-2 table, untuned starting points). The rule table is in the built `performer.py` and is pinned by `RULES_SHA256`.

| Rule | `k` | Parameters | Effect |
|---|---|---|---|
| `dynamic_level` | 1.0 | `pp .20, p .32, mp .44, mf .56, f .70, ff .84` | `base = 0.56 + k*(level - 0.56)` |
| `phrase_shape` | 1.0 | `slight .08, moderate .15, strong .25` | crescendo, diminuendo or swell of `k*amount` over the span |
| `note_envelope` | 1.0 | detache `(.06,.70,.85,.85)`, legato `(0,1,1,1)`, staccato `(.02,.60,.30,.35)`, marcato `(.03,1,.40,.70)` | up to 4 expression points per note; no dip inside a joined pair; `tenuto` holds to the end |
| `accent` | 1.0 | `boost .12` | onset and attack points `+ k*boost` |
| `bow_coupling` | 1.0 | `light .35, normal .50, firm .65`; `coupling .30` | bow pressure `bow + k*coupling*(T - 0.56)` at onset and end |
| `vibrato_onset` | 1.0 | widths `.25/.45/.65`; `long_note_s .50`; `delay_s .20`; `ramp_s .35` | delayed, ramped depth on vibrating notes |
| `vibrato_rate` | 1.0 | `slow .30, medium .50, fast .70` | one `step` point at 0.0 |

Every curve gets a point at 0.0. `expression`, `bow_pressure` and `vibrato_depth` are `linear`; `vibrato_rate` is `step`.

**Traceability.** The record names `rules_id`, `rules_sha256` and `overrides`, and gives a hash for each curve, so the curves can be reproduced by `perform(phrase, interpretation, rules, overrides)`. Changing `RULES_V1` means a new `RULES_VERSION` and `RULES_ID` (`violin/builtin/2`), a new pinned hash and regenerated fixtures, in one commit.

## 8. The creative tool `play_synth_phrase` (`src/probos/tools/synth_phrase_tool.py`)

- `tool_id` `"play_synth_phrase"`, `name` `"Play synthesizer phrase"`, `ToolType.UTILITY_AGENT`, following the AD-423a protocol (`tools/message_receipts_tool.py:317-361`). `invoke` never raises except `CancelledError`.
- **Imports:** `probos.audio.expressive.host_client` (`MusicHostClient`, `HostDescription`, `HostRefusal`, `PlayOutcome`), `probos.audio.expressive.protocol` (`SILENT_DBFS`), `probos.skills.violin.intent` (`read_take_request`), `probos.skills.violin.performer` (`perform`) and `probos.skills.violin.practice_record` (types only; the service comes from `runtime.practice_records`).
- **Description (pinned verbatim as `DESCRIPTION`; unchanged from revision 2):**
  > Play a phrase on your synthesizer voice: a software instrument the Captain chose, sounding through his audio interface. This is you playing a synthesizer voice from note events, not playing a physical instrument, so describe it that way. You do not hear the result; the Captain's spoken reply is your feedback. Give the key and tempo the Captain asked for and the notes in beats. Choose how to perform it with the intent (dynamics, shape, articulation, vibrato, bow) and optional marks on single notes; your performer rules turn that into the instrument's expression, bow and vibrato, and never change your notes or their timing. The whole phrase plays as written, one phrase at a time. Each take is recorded in Ship's Records with your note events, your intent and the version of your performer rules, and the Captain's next words become his verdict, word for word. If the result says nothing was played, tell the Captain that plainly.
- **Schema:** as revision 2. The phrase fields, `intent`'s keys as `enum`s with their defaults, `notes[].marks` as an array of the four values, and no `controls`.
- **Invoke order:**
  1. `refuse_undeclared_params`.
  2. The allowlist re-check (BF-965), otherwise `not_enabled`.
  3. No withheld context key (`SYNTH_WITHHELD_CONTEXT_KEYS`), no `DISPATCHED_WORK_ITEM_RUN`, `CAPTAIN_CONVERSATION_AGENT == agent_id`, then the D12 thread check; otherwise `not_in_conversation` (revision 3f, R25: every refusal is that one reason).
  4. `MusicHostClient.describe()`. A `HostRefusal` maps `host_unavailable` → `host_unavailable` and `no_instrument` → `no_instrument`; any other refusal code (`busy`, `host_failed`, `timeout`, `unsupported`) → `host_unavailable`, with the code in a WARNING log.
  5. `read_take_request(raw, pitch_range=hello.pitch_range, max_seconds=music.max_phrase_seconds)`, otherwise `invalid_phrase` with its sentence.
  6. `perform(phrase, interpretation, controls=hello.controls)`. An exception is a bug: log at ERROR and answer `invalid_phrase` ("the performer could not shape this phrase").
  7. `practice_records.open_take(...)`.
  8. `MusicHostClient.play(phrase, performance)`.
  9. Map the outcome (table below), then call either `practice_records.close_take(...)` or `practice_records.discard_take(take)`.
- **`PlayOutcome.status` (M3's `PLAY_STATUSES`) → tool result and record:**

| `PlayOutcome.status` | Tool `status` / `reason` | `ToolResult.error` | Record |
|---|---|---|---|
| `played`, `peak_dbfs` ≥ `SILENT_DBFS` or `None` | `played` | `None` | `played` |
| `played`, `peak_dbfs` < `SILENT_DBFS` | `not_played` / `silent` | `"silent: <sentence>"` | `silent` |
| `cancelled` (a `stop` or a `close()`) | `not_played` / `cancelled` | `None` | `cancelled` |
| `host_failed` | `not_played` / `host_failed` | `"host_failed: <sentence>"` | `host_failed` |
| `timeout` | `not_played` / `timeout` | `"timeout: <sentence>"` | `timeout` |
| `busy` | `not_played` / `busy` | `None` | none (`discard_take`) |
| `host_unavailable` | `not_played` / `host_unavailable` | `"host_unavailable: <sentence>"` | none (`discard_take`) |
| `no_instrument` | `not_played` / `no_instrument` | `None` | none (`discard_take`) |

  `<sentence>` is the result's pinned message (revision 3f, R27): the model-visible fault text is `"<reason>: <sentence>"` for exactly these four faults.

  If the **caller is cancelled** (`CancelledError` out of `play`), the tool closes the take as `cancelled` inside `asyncio.shield(...)`, bounded by 5 s, then re-raises. An unknown status (a bug) is logged at ERROR, answered `host_failed` and recorded `host_failed`.
- **Result:** as revision 2. The `played` result carries `take_id`, `record`, `seconds`, `notes`, `instrument`, `"heard": false`, `"rules": "violin/builtin/1"`, `dropped_controls` and the pinned note. `not_played` carries `{"status", "reason", "message"}` with the pinned messages (`host_unavailable`: "The music host is not running, so nothing was played. The Captain can run scripts/musichost_smoke.py to check it."; `silent`: "The instrument rendered silence, so nothing audible was played. The Captain can run scripts/musichost_smoke.py --controls to check its controller map.").
- **Enabling it:** unchanged (`music: {enabled: true, crew_allowlist: [counselor]}`; `dm_agentic.enabled` true; `creative_expression.enabled` true). A `crew_grant_tool` grant for the tool has no effect, by design (R26).

## 9. The S0 practice record (`src/probos/skills/violin/practice_record.py`)

- **Writer:** `PracticeRecordService(writer, threads, callsigns, *, clock=time.time)`, with three methods:
  - `async open_take(agent_id, agent_type, thread_id, phrase, interpretation, performance, host: HostDescription) -> Take`, which binds the pending verdicts in that thread;
  - `async close_take(take, outcome, *, played_s=None, peak_dbfs=None, peak_scaled=False, control_events=0, error=None) -> str | None`, where `outcome` is one of `RECORDED_OUTCOMES = ("played", "silent", "cancelled", "host_failed", "timeout")`; any other outcome is `ValueError`;
  - **`discard_take(take) -> None`** (revision 3), synchronous: it drops the in-memory take and writes nothing.

  Pending takes are kept in memory per thread, at most 20 (`MAX_PENDING_PER_THREAD`; the oldest requested is dropped first, and logged). **Revision 3f (R28):** a take's verdict window closes at the first later request in its thread (and a request made while an earlier take is publishing closes that take's window too); a read that finds a full page of rows on one timestamp widens up to `MAX_TIED_ROWS = 2_000` rows and then leaves the record pending, never `none`, saying "at least 2000 rows share one timestamp"; a cancelled binding restores the pending record inside a shield bounded by `RESTORE_TIMEOUT_S = 5.0`, re-queues the take and re-raises (a second cancellation waits for the restore).
- **Path:** `creative/{callsign}/music-take-{YYYYMMDDTHHMMSSZ}-{take_id[:8]}.md`, through `CreativeOutputWriter.publish(callsign, slug, content, medium="music", skill_id="violin_by_ear")`, so the tags are `["creative", "music", "violin_by_ear"]` (P3). A verdict binding republishes the same path (P4).
- **Content:** the heading `# Ezri, playing a synthesizer voice: <title>` (the callsign at write time); the line `Synthesizer voice: <instrument>. Note events as sent; no audio kept.`; a short table; then one fenced `json` block:
  ```json
  {"format": "probos.music.take", "v": 1, "label": "creative/music", "skill": "violin_by_ear",
   "framing": "<callsign>, playing a synthesizer voice", "audio_kept": false, "recording": null,
   "take_id": "...", "agent_type": "counselor", "callsign": "Ezri", "thread_id": "...",
   "requested_at": "ISO-8601Z", "started_at": "...", "ended_at": "...",
   "outcome": "played|silent|cancelled|host_failed|timeout", "played_seconds": 12.4,
   "instrument": {"name": "...", "engine": "pedalboard", "engine_version": "0.9.26",
                  "control_map": {"bow_pressure": "param:bow_pressure", "expression": "cc11",
                                  "vibrato_depth": "cc1", "vibrato_rate": "cc19"},
                  "control_rate_hz": 100, "legato_overlap_s": 0.0, "state_sha256": "<64 hex> | null",
                  "sample_rate": 44100},
   "phrase": {"title": "...", "key": "D major", "tempo_bpm": 80, "time_signature": "4/4",
              "count_in_beats": 4, "click": true,
              "intent": {"dynamics": "mf", "shape": "crescendo", "shape_amount": "slight",
                         "articulation": "legato", "vibrato": "long_notes",
                         "vibrato_width": "medium", "vibrato_speed": "medium", "bow": "normal"},
              "notes": [{"pitch": 62, "beat": 0, "beats": 1, "velocity": 80, "marks": []}]},
   "performer": {"rules": "violin/builtin/1", "rules_version": 1, "rules_sha256": "<64 hex>", "overrides": {},
                 "joins": 7, "dropped_controls": [],
                 "curves": {"expression": {"interp": "linear", "points": 57, "min": 0.39, "max": 0.64,
                                           "sha256": "<64 hex of canonical points>"}}},
   "render": {"peak_dbfs": -14.2, "peak_scaled": false, "control_events": 3120},
   "verdict": {"status": "pending|bound|none", "source": "captain_chat",
               "messages": [{"id": "...", "at": "...", "text": "...", "truncated": false}]},
   "measured": null, "round": null, "session": null, "practice": null}
  ```
  The record's `phrase.intent` and `notes[].marks` come from the `Interpretation`, with defaults filled. **What stays out:** audio bytes and audio paths; the curve points (they can be reproduced, and each has a hash); the plug-in state bytes (only the setup hash).
- **What S1, S2 and SP extend:** S1 fills `measured`. S2 fills `round`, `session` and **`recording`** (S2 decides its shape; recommended: a recording id under the vessel's data directory, plus `removed_by_captain_at` once he deletes it, never an absolute path). SP fills `practice`. A field that becomes required bumps `v` to 2, and readers treat a missing field as null.
- **Guards:** the service never writes `text` it did not read from the thread store, never accepts verdict text from the agent, never binds a `role="captain"` row whose source is not the Captain's (revision 3e), never writes audio bytes or an audio path, and in S0 always writes `"recording": null`.

## 10. Files and placement

| File | New or changed | Milestone |
|---|---|---|
| `src/probos/music/__init__.py`, `phrase.py`, `protocol.py`, `tests/test_ad1378_s0_phrase.py` | new (committed `ea71ff67`) | M1 |
| `src/probos/music/performer.py`, `tests/fixtures/ad1378_performer_golden/*.json` (8), `tests/test_ad1378_s0_performer.py` | new; **repair: D20 skill rule, `captains_example` regenerated** | M1b (+ repair) |
| `scripts/musichost_worker.py`, `tests/fixtures/fake_musichost_worker.py`, `tests/test_ad1378_s0_worker.py` | new; **repair: D20 faculty rule** | M2 (+ repair) |
| `src/probos/music/host_client.py`, `tests/test_ad1378_s0_host_client.py` | new | M3 |
| **(a)** `git mv src/probos/music/{__init__,phrase,protocol,host_client}.py src/probos/audio/expressive/`; `git mv src/probos/music/performer.py src/probos/skills/violin/performer.py`; new `src/probos/skills/__init__.py`, `src/probos/skills/violin/__init__.py`; import edits in src, tests and the worker's docstring. **(b)** new `src/probos/skills/violin/intent.py`; `phrase.py` loses the intent and marks; `performer.py` signature and `RULES_ID`; the 8 fixtures regenerated (`rules_id` only); new `tests/test_ad1378_s0_intent.py`; the AST guard; `src/probos/audio/__init__.py` docstring (tts, expressive, hearing in S1) | moves, then the split | **M3b** |
| `src/probos/config_models/experience.py` (`MusicConfig`), `config_models/__init__.py`, `config.py`, `docs/development/config-profiles.yaml`, regenerated baselines, `src/probos/skills/violin/practice_record.py`, `tests/test_ad1378_s0_practice_record.py` | changed or new | M4 |
| `src/probos/tools/synth_phrase_tool.py`, `cognitive/agentic_dispatch.py` (own block plus one union line), `startup/finalize.py` (`_wire_music`), `startup/shutdown.py` (`_close_music_host`), `tests/test_ad1378_s0_synth_tool.py`, `tests/test_ad1378_s0_e2e.py` | new or changed | M5 |
| **Revision 3f (R25), M5 repair:** the new `src/probos/execution/turn_provenance.py` (`CAPTAIN_CONVERSATION_AGENT`, `captain_conversation`), one `with captain_conversation(...)` around the send in each of `routers/agents.py` (`agent_chat`), `routers/chat.py` (two sites), `routers/thread_fanout.py` (`_dispatch_intent`, with a keyword-only `captain_turn`), `startup/finalize.py` (`_wire_deferred_turns._dispatch`) and `experience/commands/session.py` (`handle_message`); the work-item marker `DISPATCHED_WORK_ITEM_RUN` in `execution/command_escalation.py` and its set and reset in `cognitive_agent.py` `_handle_work_item_dispatch` stay as a veto; `tests/test_ad1378_s0_turn_provenance.py` (new) | new or changed | M5 (repair r2) |
| `scripts/musichost_worker.py` (the pedalboard engine, `resolve_instrument_path`, `plan_render`, `host.json` keys `parameters`, `probe_hold`, `output.sample_rate: null`), `scripts/musichost-fetch.ps1`, `scripts/musichost_smoke.py`, `THIRD_PARTY_LICENSES.md`, `docs/architecture/expressive-output.md`, `mkdocs.yml` (one nav line after `:79`), `docs/research/reference-projects.md` (rows), `PROGRESS.md`, `DECISIONS.md` | changed or new | M6 |

`probos.audio.expressive.protocol` holds the constants and the shared **contract checks** (`run_contract(client) -> list[str]`). The pytest double and `musichost_smoke.py --contract` run the same checks.

## 11. Implementation sections

### Section 1 (M1, committed `ea71ff67`): the phrase and the protocol
Built as revision 2 specified, at `src/probos/music/`. **Amendment (revision 3):** none to M1 itself. M3b moves the files and removes the intent and marks from `phrase.py` (Section 3b).

### Section 1b (M1b): the performer
Built as revision 2 specified. **Amendment (revision 3), repair milestone M1b-r (about 45 tool calls, with the round-1 findings):**
1. `_joins` adds the condition `notes[here].pitch != notes[there].pitch` (D20). Update the docstring.
2. Regenerate **`captains_example.json` only**. Its `joins` become `[false, true, false, true, false, true, true, false, true, false, true, false, true, false]` (7), because pairs 0-1 D4, 2-3 A4, 4-5 B4, 7-8 G4, 9-10 F#4 and 11-12 E4 are same-pitch. Its `about` text changes from "all but the last are joined" to "every touching pair of different pitches is joined". Its expression points may change where a join changed. Paste the regenerated `joins` and the first changed expression point, with the arithmetic, in the hand-back. The other seven fixtures have no legato articulation and must stay byte-identical: show `git diff --stat`.
3. Tests: add `test_same_pitch_touching_legato_pair_is_not_joined`; extend `test_joins_only_for_touching_legato_notes_without_accent` with a same-pitch case.
4. `RULES_VERSION`, `RULES_ID` (still `builtin/1` until M3b) and `RULES_SHA256` are unchanged (D15).
5. *Addendum slot (round-1 review findings of M1b):* pending.

### Section 2 (M2): the worker loop and its double
Built as revision 2 specified, with the readings of section 6. **Amendment (revision 3), repair milestone M2-r (about 45 tool calls, with the round-1 findings):**
1. `order_note_events` implements D20's faculty rule. For each pitch, take the notes of that pitch in onset order. A note's note-off time is `end + (legato_overlap_s if join else 0)`. If the next note of the same pitch starts after this note's onset and at or before that time, the note-off moves to that onset, its sort key puts it **before** that note-on, and the join is ignored for this note. Otherwise the existing ordering stands. Update the docstring.
2. Tests: add `test_same_pitch_join_orders_note_off_first_without_overlap` (a joined D4-D4 pair at `legato_overlap_s = 0.03`: the note-off sits at the shared instant, before the note-on); `test_same_pitch_overlap_clamps_note_off_to_next_onset` (D4 for 2 beats, D4 at beat 1: the first note-off sits at beat 1, before the second note-on); `test_different_pitch_join_unchanged_by_same_pitch_rule`. The existing `test_legato_join_orders_note_on_before_note_off` must still pass unchanged.
3. The fake engine records `order_note_events`' output, so the e2e test (M5) sees the rule.
4. *Addendum slot (round-1 review findings of M2):* pending.

### Section 3 (M3): `host_client` (in build at `src/probos/music/host_client.py`; the orchestrator's decisions, reflected)
`MusicHostClient(*, python_path, host_config_path, worker_script="scripts/musichost_worker.py", clock=time.monotonic)`.
- **Result types** (frozen dataclasses): `HostDescription` carries exactly the hello's fields (`controls` and `pitch_range` as tuples, `control_map` as an immutable copy). `HostRefusal(code, detail)`. `PlayOutcome(status, played_s, peak_dbfs, peak_scaled, control_events, detail)`, with zeros or `None` where a status has no value.
- **Closed vocabularies:** `PLAY_STATUSES = ("played", "busy", "cancelled", "host_failed", "host_unavailable", "no_instrument", "timeout")`; `REFUSAL_CODES = ("host_unavailable", "no_instrument", "busy", "host_failed", "timeout", "unsupported")`. `detail` is one plain sentence for logs and never carries the stderr tail.
- **Mapping worker errors:** `busy`, `cancelled` and `no_instrument` map to themselves; every other worker error code maps to `host_failed`, with the code and detail in `detail` and a WARNING. A worker-reported error never kills the worker.
- **Lifecycle:** lazy start by the first `describe`, `play`, `probe` or `exchange`; a concurrent first use spawns once. **`health()` never spawns** (`False` when nothing runs). The hello is cached for the worker's life; a `no_instrument` hello is returned uncached without a kill. A spawn error, an early exit, a hello timeout or an undecodable hello is `host_unavailable`. After `close()` every call is `host_unavailable`.
- **Routing:** replies are routed by id. A line that does not parse, names no pending id or fails `decode_reply` is a protocol violation: a WARNING with a bounded `repr`, the worker is killed, and the answer is `host_failed` (`host_unavailable` during the hello). Both orders of `stop`'s acknowledgement and `cancelled` are accepted.
- **`play` deadline** = `phrase.total_s + RENDER_MARGIN_S`. On deadline: `stop`, wait `STOP_GRACE_S`, kill if needed, `timeout`. On caller cancellation: `stop`, wait up to `STOP_GRACE_S`, re-raise. EOF or exit mid-play is `host_failed`. A `close()` during a play makes it `cancelled`. A `play` or `probe` while the lock is held is `busy` at once. `encode_play`'s `ValueError` propagates.
- **While a play is in flight**, `health()` is answered by the worker and `describe()` returns the cached hello (the engine side is D21).
- **`exchange(line: bytes) -> bytes`**: synchronous and public, for `run_contract` and the smoke script; never on the event-loop thread.
- **`performance` is typed `protocol.PerformanceLike`**, so the client never imports the skill.

Exit: `tests/test_ad1378_s0_host_client.py` is green. *Addendum slot (M3 review findings):* pending.

### Section 3b (M3b, new; about 90 tool calls): the seams move
**Starts only after M1b-r, M2-r and M3 are committed.** M3b moves code without changing behaviour, so nothing is fixed twice.
- **Commit (a), moves only:** the four `git mv`s of section 10 and the two new `__init__.py` files. `probos.skills` gets the docstring "Per-skill code for skills crew members acquire. The skill machinery is `probos.skill_framework`; this package holds no registry." `probos.skills.violin` gets "The violin_by_ear skill: intent vocabulary, performer rules and the practice record. See AD-1378 (#1935)." Also in this commit: every `probos.music` import in `src/`, `tests/` and the worker's docstring and comments. No other line changes.
- **Commit (b), the split:**
  - the intent, marks, `Interpretation` and `read_take_request` move into `skills/violin/intent.py` (section 3b rule; faculty problems first);
  - `Phrase.intent` and `Note.marks` are removed;
  - `perform` gets its new signature, and `RULES_ID = "violin/builtin/1"`;
  - the 8 golden fixtures are regenerated (only `rules_id` changes: show `git diff --word-diff` on one);
  - the intent and marks tests move to `tests/test_ad1378_s0_intent.py`, and `test_unknown_keys_are_refused_naming_every_key_a_request_may_carry` and `test_skill_problems_are_one_plain_sentence` are added there;
  - `test_caller_keys_are_allowed_listed_and_never_read` is added to `tests/test_ad1378_s0_phrase.py`;
  - the constant-pin test is renamed;
  - `test_expressive_faculty_imports_no_skill` is added (AST over `src/probos/audio/expressive/*.py`: no import of `probos.skills`);
  - the `audio/__init__.py` docstring becomes `"""Server-side audio: speech output (tts), expressive output (expressive) and, from AD-1378 S1, hearing."""`.
- **Gate:** `pytest tests/test_ad1378_s0_*.py -q -n 0`; `rg "probos\.music|probos/music" src tests scripts` finds nothing; `RULES_SHA256` is unchanged.
- **Diff Reviewer properties (a delta review):** (a) is renames only (high similarity in `git show -M`), with only import lines differing; (b) leaves every curve byte-identical (the fixtures differ only in `rules_id`); `RULES_SHA256` and the refusal set are unchanged; the faculty imports nothing from `probos.skills`; the faculty names no skill key: `intent` and `marks` reach it only through `caller_parameters` and `caller_note_keys`, it never reads their values, and with the defaults it behaves exactly as `PHRASE_KEYS` and `NOTE_KEYS` define; no `probos.music` reference remains; and every refusal message is the same text for the same input (faculty problems first).

### Section 4 (M4): config and the practice record
**4a to 4d**: as revision 2.
- **4a:** `MusicConfig` goes before `class TTSConfig` at `config_models/experience.py:829`, with the five fields and their validators.
- **4b:** the re-exports, and `SystemConfig.music` after `config.py:4028`.
- **4c:** the regenerations. Expected facade counts: `public_names` 311 → 312, `owned` 298 → 299, `own_models` 229 → 230, `field_definitions` 1888 → 1894; update the asserts at `tests/test_ad1270e1_config_facade.py:1531-1534,1584`. **Stop and report if the checker prints other numbers.**
- **4d:** the `music.enabled` row in `docs/development/config-profiles.yaml` after `:504-514`.

The `MusicConfig` docstring reads `"""AD-1378 (#1935) S0 -- the music host behind the expressive-output faculty and the play_synth_phrase tool, off by default. ..."""`.

**4e (revision 3):** `src/probos/skills/violin/practice_record.py` per section 9: tags `medium="music"`, `skill_id="violin_by_ear"`; `"skill"` and `"recording": null` in the record; `discard_take`; `RECORDED_OUTCOMES`; `open_take` takes the `Interpretation`. Exit: `tests/test_ad1378_s0_practice_record.py`, `tests/test_ad1270e1_config_facade.py` and `tests/test_ad1185_config_profiles.py` are green.

### Section 5 (M5): the tool, its block, wiring and shutdown
- **5a.** `src/probos/tools/synth_phrase_tool.py` per section 8, including the status table and the shielded `cancelled` close. It also exports `SYNTH_TOOL_ID`, `SYNTH_WITHHELD_CONTEXT_KEYS` and `allowlisted_agent_type(runtime, agent_id) -> str | None`.
- **5b, `cognitive/agentic_dispatch.py`:** as revision 2. The own block goes between `receipt_ids = []` (`:3308`) and `owned_steps_ids` (`:3310`), armed only when every condition holds; it registers idempotently. `*synth_ids,` goes after `*receipt_ids,` (`:3641`). The id is never added to `PLAN_MODE_TOOL_IDS`, `ROUTINE_TOOL_IDS`, `ELEVATED_TOOL_IDS` or `PARALLEL_SAFE_TOOL_IDS`.
- **5c, the BF-1015 collision re-check (unchanged; BF-1015 #1904 is still OPEN):** right before editing, run `git fetch origin`; `git log --oneline HEAD..origin/main -- src/probos/cognitive/agentic_dispatch.py`; `gh pr list --state open --json number,title,headRefName` and `gh pr diff <n> --name-only` per open PR; `gh pr list --state open --search "BF-1015"`; and Grep `read_record` in the file. If main moved, merge first and re-anchor. If a `*read_record_ids,` line already follows `*receipt_ids,`, put `*synth_ids,` after it. If BF-1015's block sits at our anchor, put ours after theirs. Record the base SHA in the commit message.
- **5d, `startup/finalize.py`:** `_wire_music` after `_wire_creative_expression` (`:227-249`), called right after its call (`:4242-4243`). It builds `MusicHostClient` (from `probos.audio.expressive.host_client`) and `PracticeRecordService` (from `probos.skills.violin.practice_record`) and sets `runtime.music_host` and `runtime.practice_records`. Its one INFO line names each allowlisted type and its callsign. It starts nothing.
- **5e, `startup/shutdown.py`:** `_close_music_host(runtime)` on the line after `_close_voice_synthesis(runtime)` (`:1668`).

Exit: `tests/test_ad1378_s0_synth_tool.py` and `tests/test_ad1378_s0_e2e.py` are green, and so are the unchanged `test_ad1229_message_receipts.py`, `test_ad1156_plan_execute_mode.py` and `test_ad1356_s2_tool_effect_table.py`.

### Section 6 (M6): the pedalboard engine, installer, smoke, licences, the faculty page, trackers
**Built on the vessel PC**, where SWAM is installed: the engine's offline checks need the plug-in. **The Builder plays nothing aloud.** Sound through the interface happens only in the Captain's own smoke run, after his A2 go.
- **6a, the engine** (in `scripts/musichost_worker.py`; third-party imports only inside `load_pedalboard_engine(config)`; registered as `ENGINES["pedalboard"]`):
  - **D21's start-up procedure**, exactly in its order: resolve the path, load, restore the optional state, apply `parameters`, run one warm-up `reset=True` render, read back and check names, then build `describe()`.
  - The output device is looked up at start without opening a stream (D23; exit 2 if it is not found).
  - `play` renders `plan_render(...)`'s chunks with `reset=False`, measures the peak (finite, -200 floor), caps it (D5), opens an `sd.OutputStream` on the device with `WasapiSettings(exclusive=...)` at the render rate, writes the buffer to `channels`, closes the stream, and checks `cancel` between render chunks and in the output callback.
  - `probe` per section 6.
  - `describe()` touches no plug-in object (D21).
  - `close()` deletes the plug-in and returns within 3 s.
- **Two pure stdlib helpers in the worker, tested without pedalboard:**
  - `resolve_instrument_path(path: str) -> str`, which raises `HostConfigError("instrument_path", ...)`.
  - `plan_render(note_events, control_events, *, total_s, sample_rate, chunk_s, param_block_s) -> list[RenderChunk]`. `RenderChunk` (a `NamedTuple`, R29: `start_sample, n_samples, midi: tuple[tuple[bytes, float], ...], params: tuple[tuple[str, float], ...]`) holds MIDI times relative to the chunk start, and parameter writes applied before the chunk. CC123 (`b"\xb0\x7b\x00"`) comes first at t = 0. 14-bit targets are split into MSB then LSB messages. A parameter target forces `param_block_s` chunks. The chunks cover exactly `round(total_s * sample_rate)` samples; the engine passes `total_s` = the latest event's time + the tail + one sample (`render_seconds`, R29), so an event at the end is kept, and G-B13 found that no `latency` drop is needed (R30 (9)).
- **`load_host_config` extension:** `parameters`, `probe_hold`, `output.sample_rate: null`, and the inner-path rule (exit 2 naming the key).
- **G-B13, measured once by the Builder, offline:** after the warm-up, render a note-on at 0.5 s at `reset=False` and find the first sample above -60 dBFS. If it lies about `latency/rate` later than 0.5 s plus the bowed attack measured with `reset=True` (which compensates), apply D21's drop. Paste the numbers in the hand-back and on #1935. **Measured by the M6b Builder and re-run by the reviewer (revision 3f, R30 (9)):** the plug-in's reported latency (882 samples at 44.1 kHz, 960 at 48 kHz) is not an added delay at `reset=False`, so D21's drop is not built.
- **6b, `scripts/musichost-fetch.ps1`** (modelled on `kokoro-fetch.ps1`): `param([switch]$Force, [string]$DestDir = "tools/musichost")`; a uv venv on Python 3.12; `uv pip install pedalboard==0.9.26 sounddevice==0.5.6 numpy==2.5.5` (the spike's versions, `spike-b0-pedalboard-import.txt:1-4`); the "cannot import probos" check; write `host.example.json` (section 6's block) if absent; **never** write `host.json`; download no plug-in; print the next steps (section 15).
- **6c, `scripts/musichost_smoke.py`** (ProbOS venv; it reads `music.python_path` and `host_config_path` from `config/system.yaml`). Flags:
  - `--hello` (the default): prints the hello and the time it took (expect about 21 s).
  - `--contract`.
  - `--note`: one A4 quarter note after a one-beat click, with the `plain_default` curves through `probos.skills.violin.performer`; prints the peak and says "silent" below `SILENT_DBFS`; reminds him to start at a low headphone level.
  - `--controls`: runs `probe` and flags any mapped control with less than 1 dB and 50 Hz of effect.
  - **`--parameters`**: prints the plug-in's parameter names, values and display strings, so the Captain can fill `parameters` without opening SWAM's GUI. The source is the optional hello reply field `parameters_available` (section 6), which the smoke reads from `exchange`'s raw hello line.
  - `--twinkle KEY BPM [--intent JSON]`: the first Twinkle phrase through `read_take_request` and `perform`; this is also where he judges G-B8 by ear.
  - `--crash-test`.

  It writes nothing and never runs the vessel. `--save-state` is **not** built (D22).
- **6d, `THIRD_PARTY_LICENSES.md`:** one entry "Music host: pedalboard, sounddevice, PortAudio, numpy (AD-1378)" in the Kokoro entry's shape (`:178-183` at `3ac56582`). It lists pedalboard 0.9.26 GPL-3.0 (statically linked JUCE 6 and VST3 SDK under GPLv3), sounddevice 0.5.6 MIT, PortAudio MIT-style (in sounddevice's Windows wheel), and numpy 2.5.5 BSD-3 (with its listed parts); "Used by"; "Installation: not in `pyproject.toml`"; D3's posture; and "The Captain's plug-ins are his, installed by him and never bundled."
- **6e, `docs/architecture/expressive-output.md`:** the honest-bandwidth page of section 3b, plus the `mkdocs.yml` nav line `- Expressive Output: architecture/expressive-output.md` after `:79`. The package docstring of `probos.audio.expressive` points to it.
- **6f, `docs/research/reference-projects.md`:** rows for pedalboard, DawDreamer and Windows MIDI Services (Last reviewed 2026-11-29, depth `checked`).
- **6g, trackers** (section 18).

Exit: `tests/test_ad1378_s0_worker.py` is green (with the M6 tests of section 12); the G-B13 numbers are pasted; the import-placement test passes; and the Captain's smoke run (section 15) is reported on the PR.

## 12. Tests (no hardware anywhere in CI)

| File | Named tests (at minimum) |
|---|---|
| `tests/test_ad1378_s0_phrase.py` (M1; M3b removes the intent and marks tests and adds the guard) | `test_beats_convert_to_seconds_at_tempo`, `test_pitch_names_and_numbers_agree`, `test_tempo_bounds_and_non_finite_refused`, `test_bool_is_not_a_number`, `test_pitch_outside_instrument_range_names_the_note`, `test_total_seconds_counts_count_in_and_tail`, `test_note_count_cap`, `test_empty_notes_refused`, `test_unknown_nested_key_refused`, `test_problem_is_one_plain_sentence`, `test_raw_controls_are_an_undeclared_parameter`, `test_decode_reply_ignores_unknown_fields_but_checks_known_types`, `test_encode_play_carries_curves_and_joins`, **`test_expressive_faculty_imports_no_skill`**, **`test_caller_keys_are_allowed_listed_and_never_read`** (M3b) |
| **`tests/test_ad1378_s0_intent.py`** (M3b) | `test_intent_defaults_filled`, `test_unknown_intent_value_refused_listing_the_choices`, `test_note_marks_closed_set_and_exclusive_vibrato_marks` (moved from the phrase file), `test_read_take_request_splits_phrase_and_interpretation`, `test_faculty_problems_reported_before_skill_problems`, `test_interpretation_has_one_marks_entry_per_note`, `test_unknown_keys_are_refused_naming_every_key_a_request_may_carry`, `test_skill_problems_are_one_plain_sentence`, `test_intent_module_imports_stdlib_and_faculty_only` (AST) |
| `tests/test_ad1378_s0_performer.py` (M1b; M1b-r; M3b) | revision 2's list (`test_golden_curves_per_intent`, `test_same_intent_and_rules_give_identical_curves`, `test_performer_never_changes_pitch_onset_duration_or_velocity`, `test_rules_sha_pinned_to_rules_version`, `test_rules_table_is_read_only`, `test_every_rule_has_k_within_bounds`, `test_override_changes_hash_and_is_recorded`, `test_override_out_of_bounds_or_unknown_rule_refused`, `test_controls_absent_from_hello_are_dropped_and_listed`, `test_point_caps_hold_at_max_notes`, `test_every_curve_has_a_point_at_zero_and_expression_is_positive_there`, `test_values_in_unit_range_and_times_non_decreasing`, `test_joins_only_for_touching_legato_notes_without_accent`, `test_vibrato_only_on_long_notes_by_default_and_marks_override`, `test_summary_hashes_match_curves`, `test_module_imports_stdlib_only`), plus **`test_same_pitch_touching_legato_pair_is_not_joined`** (M1b-r) and **`test_rules_id_names_the_skill`** and **`test_marks_that_do_not_match_the_notes_are_refused`** (M3b) |
| `tests/test_ad1378_s0_worker.py` (M2; M2-r; M6) | revision 2's list (with `test_protocol_constants_equal_probos_music_protocol` renamed to **`test_protocol_constants_equal_expressive_protocol`** in M3b), plus M2-r: **`test_same_pitch_join_orders_note_off_first_without_overlap`**, **`test_same_pitch_overlap_clamps_note_off_to_next_onset`**, **`test_different_pitch_join_unchanged_by_same_pitch_rule`**; plus M6 (pure helpers and config; no pedalboard): **`test_resolve_instrument_path_inner_dll_rule`** (a file, a bundle with the inner file, a bundle without it), **`test_host_config_parameters_and_probe_hold_validated`**, **`test_parameter_override_may_not_be_a_param_control`**, **`test_setup_sha256_covers_state_and_parameters`**, **`test_render_plan_starts_with_all_notes_off`**, **`test_render_plan_param_writes_land_on_block_boundaries`**, **`test_render_plan_chunks_cover_total_samples_exactly`**, **`test_render_plan_midi_times_relative_to_chunk_start`**, **`test_render_plan_splits_14_bit_into_msb_then_lsb`**, **`test_engine_imports_stay_inside_the_loader`** (AST), **`test_engine_describe_touches_no_plugin`** (the engine class constructed with a stub plugin object whose attribute access after start-up raises) |
| `tests/test_ad1378_s0_host_client.py` (M3) | revision 2's list (`test_lazy_start_then_hello_cached`, `test_play_deadline_sends_stop_then_kills`, `test_crash_mid_play_is_host_failed_and_next_call_restarts`, `test_restart_budget_refuses_without_spawning`, `test_cancelled_caller_sends_stop_and_reraises`, `test_no_instrument_is_reported`, `test_close_is_idempotent_and_kills`, `test_runs_off_the_voice_executor`, `test_contract_checks_pass_against_the_double`) plus the Builder's own tests for the section 3 decisions |
| `tests/test_ad1378_s0_practice_record.py` (M4) | revision 2's list, with `test_record_v1_fields_and_path` asserting the tags `["creative", "music", "violin_by_ear"]`, `"skill": "violin_by_ear"` and `"recording": null`, and `test_record_carries_intent_rules_and_curves_summary` asserting `rules: "violin/builtin/1"`; plus **`test_discard_take_writes_nothing`**, **`test_close_take_refuses_an_unrecorded_outcome`** |
| `tests/test_ad1378_s0_synth_tool.py` (M5) | revision 2's list, plus **`test_play_status_maps_to_tool_code_and_record`** (parametrised over the section 8 table), **`test_unplayed_statuses_after_open_take_write_nothing`**, **`test_describe_refusals_map_to_host_unavailable_or_no_instrument`**, **`test_caller_cancellation_records_cancelled_then_reraises`** |
| `tests/test_ad1378_s0_e2e.py` (M5; crosses the seam) | `test_e2e_offer_play_record_and_bind_the_captains_verdict` (as revision 2; the scripted call carries the Captain's example over the first Twinkle phrase, so the fake's `--record` file shows D20 in effect: no note-on of a pitch before that pitch's previous note-off), `test_e2e_crash_leaves_runtime_running_and_agent_told` |

**Tests that must not change:** `tests/test_ad1229_message_receipts.py`, `tests/test_ad1156_plan_execute_mode.py`, `tests/test_ad1356_s2_tool_effect_table.py`, every `tests/test_ad738g_*.py`. Only the counts in `tests/test_ad1270e1_config_facade.py` change, with a comment.

**Focused gates (`-n 0`; set `PYTHONPATH` to the worktree's `src`, since the venv's editable install maps `probos` to `D:\ProbOS\src`):** M1b-r: `tests/test_ad1378_s0_performer.py tests/test_ad1378_s0_phrase.py`. M2-r: `tests/test_ad1378_s0_worker.py`. M3: `tests/test_ad1378_s0_host_client.py tests/test_ad1378_s0_worker.py tests/test_ad1378_s0_phrase.py`. M3b: `tests/test_ad1378_s0_*.py`. M4: `tests/test_ad1378_s0_practice_record.py tests/test_ad1270e1_config_facade.py tests/test_ad1185_config_profiles.py` plus the 4c checkers. M5: `tests/test_ad1378_s0_synth_tool.py tests/test_ad1378_s0_e2e.py tests/test_ad1229_message_receipts.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1356_s2_tool_effect_table.py`. M6: `tests/test_ad1378_s0_worker.py`. **The broad gate runs once** (the orchestrator runs it): `scripts/run_test_gate.py --label ad-1378-s0 --receipt logs/gates/ad-1378-s0.receipt.json`.

## 13. Milestones, budgets and the review plan

| M | State / change in revision 3 | Files | Budget (tool calls) | Exit |
|---|---|---|---|---|
| M1 | committed `ea71ff67` | phrase, protocol, test | 100 (spent) | done |
| M1b | built; round 1 running | performer, fixtures, test | 120 (spent) | review |
| **M1b-r** | **repair: round-1 findings + D20's skill rule + `captains_example`** | performer, one fixture, test | **45** | M1b gate; the joins pasted |
| M2 | built; round 1 running | worker loop, double, test | 140 (spent) | review |
| **M2-r** | **repair: round-1 findings + D20's faculty rule** | worker, test | **45** | M2 gate |
| M3 | in build | host_client, test | 125, plus a repair round of about 40 | M3 gate |
| **M3b** | **new: the seams move** | section 10 row M3b | **90** | M3b gate, `rg` clean, hash unchanged |
| M4 | new path, tags, `recording`, `discard_take` | config, `practice_record.py`, test | 140 → **145** | M4 gate plus checkers |
| M5 | imports both layers; status table; shielded cancel | tool, dispatch, finalize, shutdown, two tests | **160** | M5 gate (with the 5c output) |
| M6 | D21 to D23; `plan_render`; G-B13; the faculty page | engine, installer, smoke, licences, docs, trackers | 150 → **190** | M6 gate, G-B13 numbers, then the Captain's smoke run |

**Remaining:** about 755 tool calls (repairs 130, M3's remainder and repair about 80, M3b 90, M4 145, M5 160, M6 190). Each repair budget covers round-1 findings of ordinary size; a finding that changes a shared contract goes back to the Architect.

**Order (a DAG):** M1b-r ∥ M2-r ∥ M3 → M3b → M4 → M5 → M6. M6's pure helpers and config validation could start after M3b in parallel with M4 and M5, but the engine needs the vessel PC. Commit each milestone separately with explicit paths (never `git add -A`). Never stage `config/system.yaml`. Run `git diff --cached --stat` before each commit. One PR for S0.

**Review plan (candidates; the GPT-6.1 Sol Diff Reviewer, delegated by the orchestrator):**

| Candidate | Content | Kind |
|---|---|---|
| C1 | M1b-r and M2-r | Delta re-review of round 1. D20 changes a shared contract (`order_note_events`, which every engine calls), so the review covers that function, `_joins` and their consumers (the double, the fixtures), not the whole milestones. |
| C2 | M3 | Round 1, then deltas |
| C3 | M3b | A delta with section 11's Section 3b properties |
| C4 | M4 | Round 1 |
| C5 | M5 | Round 1 (consumers: `_run_reserved`, `RecordsStore.write_entry`, shutdown ordering) |
| C6 | M6 | Round 1. **High risk** (the GPL boundary, the peak cap, the device path), so the brief includes hearing safety (D5, D23) |

The broad gate runs once for S0, after C6's findings are repaired and the last commit is made.

**Section audit (the Builder ticks each):** section 1 → M1 tests; sections 1b, 7b, D20 → M1b(-r) tests and pasted joins; section 2, D20 → M2(-r) tests; section 3 → M3 tests; section 3b → M3b gate, `rg` output, fixture diff; sections 4a to 4e → M4 tests and the checker output; sections 5a to 5e → M5 tests and the 5c output; section 6, D21 to D23 → M6 tests, the G-B13 numbers and the smoke output.

**Mutation rows (one at a time on the frozen candidate, each restored byte for byte; one campaign of record per candidate):**

| # | Mutant | Must fail |
|---|---|---|
| X1 | Drop the allowlist condition from the 5b block | `test_absent_for_agent_not_on_allowlist` |
| X2 | Drop the invoke-time allowlist re-check | `test_invoke_rechecks_allowlist` |
| X3 | Drop `plan_mode_tool_ids is None` | `test_absent_in_plan_mode` (may survive as the expected defence-in-depth survivor) |
| X4 | Drop `confinement is None` | `test_absent_under_confinement` |
| X5 | Bind verdict messages of any role | `test_verdict_ignores_agent_and_system_roles` |
| X5b | Bind a `role="captain"` row of any `source` (revision 3e) | `test_verdict_skips_captain_role_rows_from_other_sources` |
| X5c | Refuse a `role="captain"` row that has no `source` (revision 3e) | `test_verdict_binds_captain_rows_without_a_source_or_from_a_captain_source` |
| X6 | Leave the count-in out of the duration cap | `test_total_seconds_counts_count_in_and_tail` |
| X7 | Skip `stop` on caller cancellation | `test_cancelled_caller_sends_stop_and_reraises` |
| X8 | Report `played` after a crash | `test_crash_mid_play_is_host_failed_and_next_call_restarts`, the e2e crash test |
| X9 | Move a third-party import to the worker's module level | `test_worker_imports_no_probos_and_only_stdlib_at_module_level` |
| X10 | Change one word of `DESCRIPTION` or the framing line | `test_description_pinned_and_honest`, `test_framing_line_and_label` |
| X11 | Set `audio_kept` true, or fill `recording` | `test_no_audio_field_and_audio_kept_false` |
| X12 | Remove the restart budget | `test_restart_budget_refuses_without_spawning` |
| X13 | Let the performer shift a joined note's onset | `test_performer_never_changes_pitch_onset_duration_or_velocity` |
| X14 | Change a `RULES_V1` value without a bump | `test_rules_sha_pinned_to_rules_version`, `test_golden_curves_per_intent` |
| X15 | Skip the initial control values at render start | `test_initial_control_values_sent_at_render_start` |
| X16 | Treat a reply below `SILENT_DBFS` as `played` | `test_silent_render_is_not_played_and_recorded_silent` |
| X17 | Omit `rules_sha256` or the intent from the record | `test_record_carries_intent_rules_and_curves_summary` |
| X18 | **(amended)** Order a **different-pitch** joined pair note-off first | `test_legato_join_orders_note_on_before_note_off` |
| X19 | Drop D20's faculty rule (order a same-pitch joined pair note-on first) | `test_same_pitch_join_orders_note_off_first_without_overlap`, `test_same_pitch_overlap_clamps_note_off_to_next_onset` |
| X20 | Drop the pitch condition from `_joins` | `test_same_pitch_touching_legato_pair_is_not_joined`, `test_golden_curves_per_intent` |
| X21 | Import `probos.skills` from a faculty module | `test_expressive_faculty_imports_no_skill` |
| X22 | Validate the intent before the phrase in `read_take_request` | `test_faculty_problems_reported_before_skill_problems` |
| X23 | Drop CC123 from the render plan's start | `test_render_plan_starts_with_all_notes_off` |
| X24 | Write a parameter off the `PARAM_BLOCK_S` grid | `test_render_plan_param_writes_land_on_block_boundaries` |
| X25 | Record a take whose play answered `busy` or `host_unavailable` | `test_unplayed_statuses_after_open_take_write_nothing` |
| X26 | Allow a caller's keys but list only the faculty's | `test_caller_keys_are_allowed_listed_and_never_read`, `test_unknown_keys_are_refused_naming_every_key_a_request_may_carry` |
| X27 | Leave a caller's keys out of the allowed set, so they are refused as unknown | `test_caller_keys_are_allowed_listed_and_never_read` |
| X28 | In `read_take_request`, strip `intent` and `marks` and call `validate_phrase` without caller keys (the revision 3c rule) | `test_unknown_keys_are_refused_naming_every_key_a_request_may_carry` |

*Addendum slot (the round-1 outcomes of M1b and M2):* pending.

## 14. Review brief (paste to the Diff Reviewer; trim to the candidate)

> **Change:** AD-1378 S0 (#1935). Ezri plays a phrase on a synthesizer voice through the general expressive-output faculty (`probos.audio.expressive`) and an operator-installed music host (`scripts/musichost_worker.py`, run from `tools/musichost/venv`), shaped by the `violin_by_ear` skill (`probos.skills.violin`: intent, performer rules, practice record), via the tool `play_synth_phrase`, off by default and enabled per crew member. Each take is recorded through `CreativeOutputWriter` with the Captain's next chat messages as his verdict. No UI change.
> **Properties to verify:**
> 1. No module under `src/probos` imports `pedalboard`, `dawdreamer`, `juce`, `sounddevice`, `mido` or `rtmidi`. The worker imports only the stdlib at module level and nothing from `probos`.
> 2. The tool is absent when `music.enabled` is false, when the agent is not allowlisted, in plan mode, under confinement and in child runs; with the feature off, every offer is unchanged.
> 3. `play_synth_phrase` is in none of `PLAN_MODE_TOOL_IDS`, `ROUTINE_TOOL_IDS`, `ELEVATED_TOOL_IDS` or `PARALLEL_SAFE_TOOL_IDS`.
> 4. A crash, hang or missing instrument leaves the vessel running, answers `not_played` with a plain sentence and never reports `played`; the restart budget stops reload loops.
> 5. No audio bytes or audio paths are written; `audio_kept` is false and `recording` is null.
> 6. Verdict text comes only from `role == "captain"` messages in the take's window whose `metadata.source` is absent or in `CAPTAIN_SOURCES`, verbatim (revision 3e).
> 7. Every string the agent or the Captain sees says "synthesizer voice"; none says she plays the violin or heard the phrase.
> 8. Blocking pipe I/O never runs on the event loop or the voice executor; `close()` is idempotent and called at shutdown.
> 9. The decoder checks exact types and the version; one bad line cannot crash the client.
> 10. The facade counts match; `music.enabled` has a profiles row.
> 11. The performer never changes a note; identical inputs give byte-identical curves; `RULES_V1` is read-only and hash-pinned; **no same-pitch pair is joined**.
> 12. Curves cross the boundary only as seconds, names and unit floats; every curve's first value is sent at render start, after CC123. **No note-on of a pitch is sent before that pitch's previous note-off** (D20).
> 13. A render below `SILENT_DBFS` is never `played`; the record carries the intent, `rules_sha256`, the control map and the setup hash, and no curve points or audio.
> 14. The agent cannot supply raw controls or curves.
> 15. **The faculty imports nothing from `probos.skills`; no `probos.music` reference remains** (after M3b).
> 16. **(M6) The engine performs exactly one `reset=True` render, at start; `describe()` touches no plug-in object; no stream opens without a play; the peak cap applies before output; there is no silent fallback to shared mode.**
> **Consumers that must accept it:** `WorkItemAgenticExecutor._run_reserved`; `RecordsStore.write_entry`; the `config_models` re-export and facade checkers; `check_config_profiles.py`; `startup/shutdown.py`'s ordering; M6's engine (which calls `order_note_events` and `expand_curves`).
> **Tests that must not change:** `test_ad1229_message_receipts.py`, `test_ad1156_plan_execute_mode.py`, `test_ad1356_s2_tool_effect_table.py`, `test_ad738g_*.py`.
> **Out of bounds:** the live vessel, `D:\ProbOS`, `config/system.yaml`, any audio device.

## 15. The Captain's live check (after the merge, the installer and `host.json`)

**Before it:** his **A2 go**. He sits at the desk with headphones on and the volume low; the first sound is the smoke `--note`, whose peak the cap bounds at `max_peak_dbfs`. He sets the browser's output device to `Analog (3+4)` (his Windows or Chrome setting), so Ezri's voice is in the headphones. `host.json` keeps `"exclusive": false` (shared mode, D23), so SWAM and her voice share the device. Only if he opts into `"exclusive": true` does he also check the Windows setting "Allow applications to take exclusive control of this device" for the output `Analog (3+4) (RME Babyface Pro)`; in that mode her voice cannot play on the device while a phrase plays.

What he runs after the merge:
1. `powershell -ExecutionPolicy Bypass -File scripts\musichost-fetch.ps1`.
2. Copy `tools\musichost\host.example.json` to `host.json`. The instrument path, output device, controls and probe hold are already the measured values. Run `musichost_smoke.py --parameters` and copy into `parameters` the SWAM settings he wants (for example `instrument_body`, `rosin`, `reverb_mix`).
3. Add the YAML from section 8 to `config/system.yaml`.
4. **Restart the vessel.**

Then:
1. `d:\ProbOS\.venv\Scripts\python.exe scripts\musichost_smoke.py --contract`, then `--hello`. The contract passes; it lists his instrument, controls, device, `sample_rate` 44100 and the setup hash; the hello takes about 21 s.
2. `--note`, **before `--controls`**: one click and one A4 in the headphones, not "silent". It is the first time the audio stream opens after `serve` has started, with `MusicHostClient` holding the worker's stdin open (D-H3-1, R32). **If it answers `timeout`, or the smoke prints no reply within the play deadline, stop the check:** paste the smoke's output and the worker's log on #1935. That is the open-pipe stall; the P1 BF of section 20 applies and the rest of the live check waits for its fix (`wire_run` already covered `stop` and the probes with the pipe open, so they are not repeated as stall evidence). Then `--controls`: each of the four controls shows an effect. Then `--twinkle D 80 --intent '{\"articulation\": \"legato\", \"shape\": \"crescendo\", \"shape_amount\": \"slight\"}'` (the second `play`; a `timeout` stops the check as above; the backslashes make the quotes survive Windows PowerShell 5.1 and PowerShell 7, R31): **he judges G-B8 by ear here** (do the joined notes slur, and do the repeated notes D-D, A-A, B-B all sound?). If he wants more slur, he tries `legato_overlap_s` 0.02 and then 0.05 and reports which he keeps.
3. In the 1:1 with Ezri, by voice: "Play Twinkle in D major at 80, with a four-beat count-in, legato, with a slight crescendo and vibrato on the long notes." The first take after a restart waits about 21 s longer (the warm-up). Her take record shows `rules: violin/builtin/1`.
4. He gives his verdict by voice and asks her to play it again. The first record's `verdict.status` is `bound`.
5. `--crash-test` while the vessel runs, then one more phrase: it plays after the restart (about 21 s), and the log shows the crash and restart lines.

## 16. Prior art and blind spots

**Revisions 1 and 2:** unchanged and still decided. pedalboard (H1), DawDreamer (H2), the VST3 SDK under MIT (H4), the ASIO SDK GPLv3 option, Windows MIDI Services (H3), sounddevice WASAPI, JUCE 8 AGPLv3, the KTH rule system (rule quantity `k`), the Audio Modeling KB (expression), the swam-toolkit extraction (cross-check only), and the pedalboard API reference. The sources are linked in revision 2 (commit `39343f0d`) and in M6's reference rows.

**Revision 3, each decided:**
- **Internal.** The seams follow the existing sense layout (`perception/` for vision, `audio/tts` for speech output; `audio/__init__.py:1`). The skill machinery is `skill_framework.py` and `cognitive/qualification.py`, attached in S2, not S0 (section 3b). The faculty page is modelled on `docs/architecture/self-perception-framing.md`. `docs/research/` still has no music study. `reference-projects.md` lists no audio or MIDI project, so none is overdue (date used: 2026-11-29); M6 adds the rows.
- **Same-pitch MIDI overlaps** (D20). The MIDI messages carry only note number and channel, so a second same-pitch Note On before the first Note Off is ambiguous and receivers differ. Editors resolve it by shortening the earlier note to end at the next onset (Logic's "Remove Overlaps", Dorico), and Pro Tools fixed an export bug by always writing the Note Off first at a shared tick. **Absorbed:** the faculty clamps and orders note-off first. **Rejected:** Ardour's "merge the notes", which would change Ezri's note count. Sources: [Ardour manual](https://manual.ardour.org/working-with-midi/handle-overlapping-notes/), [MIDI.org forum](https://midi.org/community/midi-specifications/2-on-events-for-same-piano-note), [Logic Pro, shorten overlaps](https://support.apple.com/guide/logicpro-ipad/lpipb2ca9f41/ipados), [Sweetwater on Pro Tools](https://www.sweetwater.com/sweetcare/articles/pro-tools-changes-note-durations-importing-exporting-standard-midi/), [Steinberg forum](https://forums.steinberg.net/t/note-off-events-firing-after-note-on-events-at-same-tick-during-playback/680026), [JUCE forum](https://forum.juce.com/t/how-do-i-know-which-noteoff-midimessage-is-for-which-noteon-midimessage/48619).
- **pedalboard's `reset`** ([API reference](https://spotify.github.io/pedalboard/reference/pedalboard.html), first half re-read 2026-11-29): "set `reset` to `False`" when calling `process` repeatedly on one stream, and "Passing `reset=True` would discard the buffered audio". **Absorbed** into D21. Latency compensation is not documented in that half, so it is measured (G-B13).
- **No outside search for the package placement:** it is ProbOS-specific.

**Blind spots revision 3 adds:**
- the same-pitch join (D20), and its overlapping form;
- **a `reset=True` render inside a play** would cost 10 s and break the deadline, so it is forbidden after start-up (D21);
- a note or tail left sounding from the previous render (CC123 first);
- a state saved before a warm-up silently holds nothing (D22 avoids depending on saves);
- the input and output endpoints share one name (lookup by direction, D23);
- the device's rate is 44.1 kHz, not the 48 kHz revision 2 assumed (D23);
- an exclusive open hidden by a silent fallback (forbidden, D23);
- the first take after a restart waits about 21 s (section 15; follow-up 3);
- SWAM's 0.5 dB non-determinism (no audio-byte tests; thresholds only);
- the plug-in latency against the click (G-B13);
- `describe()` called from the reader thread while the plug-in renders (D21);
- a qualification that measures her synth's tuning instead of her ear (section 3b);
- **where Ezri's voice plays during a lesson**: answered (revision 3a): in the headphones, the browser's output set to `Analog (3+4)`, shared with SWAM in shared mode (D23);
- two notes of the same pitch with the same onset (considered, deferred: D20 still orders each note-off before any same-pitch note-on at its instant, but the pair sounds as one note; a faculty refusal of exact duplicates is a follow-up, section 20).

**Blind spots revision 3f adds:**
- **provenance by exclusion fails open** (R25): the executor fills in the agent's default DM thread for any thread-less `direct_message`, so every timer, camera or other synthetic producer passes a thread check unless someone remembers to mark it; AD-839 even writes a synthetic `role="captain"` message into that thread, and four non-Captain producers set `params['from'] == 'captain'`. Provenance has to be positive and set where the Captain's words enter;
- a long-lived task created lazily inside a marked send would inherit that one agent's marker (residual; the agent binding bounds it);
- **a grant is not a decision about the block's other conditions** (R26): a persisted `crew_grant_tool` grant supplied the id through `granted_ids` and bypassed every restriction until the id was dropped at construction;
- **a native import or DLL load after `serve` starts stalls on a Windows pipe** (R32), and the first `play`'s stream open is the one step the offline runs do not exercise (R33);
- **Windows PowerShell 5.1 removes the double quotes from a native command's arguments** (R31);
- **a render's last event sits at the end of the buffer**, so the pad is one whole sample (R29);
- a verdict window that closes at the next request can be crossed by a request made during publication (R28).

## 17. What this does NOT change

- `ui/` (no HXI change; the BRIO speech path is untouched).
- The TTS path and `VoiceSynthesisService`.
- `effect_tiers.py`, `agent_mode.py` and `agentic_loop.py`'s sets.
- Memory, decay and dreams (BF-1018 belongs to the main lane).
- AD-1372 duty gating.
- `pyproject.toml`.
- `config/system.yaml`.
- Any input capture or hearing code (S1).
- Recordings, their storage and management, and lessons (S2).
- Skill registration, qualification and proficiency (S2).
- Per-crew rules, the adjustment tool and feature extraction (SP).
- Pitch bend, portamento and timing rules.
- `tests/test_layer_boundaries.py` (the seams guard is its own AST test).
- Any second instrument or skill.

## 18. Tracking

- **`PROGRESS.md`** (top, at merge): `**AD-1378 S0 (2026-12-..), #1935 -- Ezri plays a synthesizer voice from note events: the expressive-output faculty (probos.audio.expressive) and an operator-installed music host, the violin_by_ear skill's intent, performer rules and per-take practice record (probos.skills.violin), and the play_synth_phrase tool (off by default, per crew member), with the Captain's verbatim verdict; #1935 stays open for S1 and S2.**`, then a bullet per milestone.
- **`DECISIONS.md`** (top of Era V, at merge): `### AD-1378 S0 -- faculties and a skill: an expressive-output faculty behind a process boundary, the violin skill on top, a creative tool enabled per crew member, and a per-take record whose verdict is the Captain's words (2026-12-.., #1935)`. It carries D1, D3, D8, D9, D11, **D19 (the seams)**, **D20** and **D21**, in two to four sentences each.
- **No tracker edit in this revision.** The seams decision is recorded on #1935 by the orchestrator (the comment text in the seams answer) and enters `DECISIONS.md` with the S0 merge, as above.
- The ledger pair is regenerated by `scripts/gen_ad_ledger.py`. There is no roadmap row.

## 19. Timeline and risks (target 2026-12-20; restated 2026-11-29 with the spike done)

| Window | Work |
|---|---|
| Nov 29 to 30 | M3 finishes; the round-1 outcomes of M1b and M2; M1b-r and M2-r (D20) |
| Dec 1 | M3 review and repair; M3b (a) and (b), and its delta review |
| Dec 2 to 3 | M4, then M5 (with the 5c re-check) |
| Dec 4 to 5 | M6 on the vessel PC (G-B13 measured offline); C6 review |
| **Dec 6** | Broad gate, PR, **S0 merged about Dec 6** (revision 2: Dec 8); the Captain's A2 go and live check |
| Dec 7 to 11 | **S1, hearing** (`probos.audio.hearing`): the Captain's A5 go; input `Analog (3+4)` channel 1; pitch, onsets and dynamics features; the three Captain-named speech-path tests; `docs/architecture/hearing.md` |
| Dec 12 to 18 | **S2, the lesson loop.** S2 ships with the BF-1018 test (#1927, OPEN) marked as waiting if BF-1018 has not merged; S2 never works around the decay (revision 3b). S2 covers the four-beat loop; recordings under the vessel's data directory; HXI list, play and delete (the Captain only, with confirmation); "removed by the Captain on <date>"; retention guards under BF-1018's clock; then the skill registration and qualification |
| Dec 19 | Buffer (about one day), then the first lesson on Dec 20 |

**Verdict: the 2026-12-20 target holds for S0 and S1, with about two more days of slack than revision 2.** The spike finished five days before its Dec 4 deadline, and its results remove the H2/H3 risk. **S2 is now the critical part.** It grew: recordings, an HXI management view, the retention guards and the skill machinery. It no longer needs BF-1018 merged: S2 ships with the BF-1018 test marked as waiting if BF-1018 has not merged, and never works around the decay (revision 3b). **Sequencing inside S2 (in the envelope):** the lesson loop, recordings and list/play/delete land first. If time runs short, the skill registration and `QualificationTest` follow as a second S2 slice after the first lesson. The record already carries the measurements they need, so no lesson data is lost. If BF-1018 has not merged, S2's lesson record flags a stasis between lessons instead of adjusting anything (revision 3b). SP is not part of the Dec 20 target.

**Risks not closed:**
- A3 (revision 3a): answered for where her voice plays (the headphones) and for the mode (shared by default). What remains is confirming at the live check that her voice and a phrase play together on `Analog (3+4)` in shared mode.
- G-B8: legato may need a non-zero overlap, or may not be reachable by overlap at all; the expression curve still shapes the phrase.
- ~~G-B13: latency alignment~~ measured offline in M6b: the reported latency is not an added delay (R30 (9)).
- **The first `play`'s stream open after `serve` starts** is the one step the offline runs do not exercise (R32, R33): his smoke is the test, and a `timeout` on `--note` is the P1 BF of section 20.
- The 21-s cold start on the first take (a follow-up BF cuts it to about 5 s after offline acceptance: R34).
- The untuned rule values.
- A review cycle of 3 rounds can take 2 days per candidate.

**The ladder:** S0 → S1 (hearing) → S2 (lessons, recordings, the skill attached) → SP (solo practice on recordings that still exist) → S3 (crew-wide; other instruments as new profiles) → S4 (real time).

**What S1 and SP can rely on from S0:**
- a stable phrase model;
- curves as seconds and unit floats;
- a deterministic `perform` with a hashed, versioned table, `k` bounds and `overrides`;
- record keys `measured`, `round`, `session`, `practice` and `recording` as `null`;
- reply fields ignored when unknown, and the reserved ops `render` and `analyse`;
- the control map and setup hash in every record;
- a warm engine that renders a phrase at `reset=False` in about 0.1 s per second.

**Questions for the Captain (none blocks S0 to S2):**
1. Should a qualified `violin_by_ear` be nature across a reset?
2. Are a previous Ezri's lesson records culture for her successor (labelled, never presented as her own), or hidden from her? My default: labelled.
3. May hearing listen outside a session he starts? My default is no, with an HXI indicator whenever it listens.

## 20. Follow-ups (the orchestrator files one consolidated issue after a duplicate search)

1. S1: the hearing faculty's input on `Analog (3+4)` channel 1, and the three speech-path tests. The speech mic is the BRIO, a separate device, so the earlier stereo-pair channel-selection problem does not arise.
2. A music settings section in the HXI. Not needed for S0.
3. **Instrument prewarm** (start the worker at `_wire_music` when enabled, as `tts.kokoro.prewarm` does). It is now measured: the hello costs about 21 s, and each restart costs that again.
4. ~~An audio-retention opt-in~~: answered (D11). Recordings are S2.
5. AD-1372 gating once it exists.
6. H2/H3 engines only if a SWAM update breaks headless load.
7. S2: explicit verdict binding at round end, and binding after a restart.
8. SP: the per-crew rule store, the one-`k` adjustment tool, the `render` and `analyse` ops, the round log; only recordings that still exist.
9. NRPN mapping; portamento and pitch-bend intents.
10. A faculty refusal of two notes with the same pitch and the same onset (D20's deferred edge).
11. `--save-state` (D22), only if a SWAM setting turns out to have no parameter.
12. **Port S1's `stdin_reader` (H3b) to `musichost_worker.py`**, with a test pinning the helper's text as identical in both workers (R32, R33). **P1** if the Captain's first `--note` or `--twinkle` times out: it blocks S1 H4 and S2 and is fixed first. Otherwise **Medium**, after Dec 6.
13. **`PLUGIN_INIT_TIMEOUT_S = 2.0`** after the offline cold-run acceptance of R34 (a constant passed to `load_plugin`; a unit test and a mutation row). **Medium**; every vessel restart and worker crash waits about 21 s for the first take, about 4 to 5 s after.
14. **From M5's repair (the Architect, 2026-11-30).** (F2, Low, ordinary, no known harm) A census plus a fitness test: `granted_ids` drops only `_GATED_TOOL_IDS` and MCP ids, so a raw grant bypasses the config and provenance gate of every block-registered tool once it is registered; each id should be block-only or declared grant-widenable (as `browser` is), and an inert `play_synth_phrase` grant still shows as granted in the crew UI. (F3, Low unverified; Medium if the AD-1246 check gives agents more authority on synthetic turns) Other "direct Captain turn" checks still read thread state or `params["from"]`: the AD-1246 long-run grant check (`cognitive_agent.py:2991-3000`), agent modes, and `from == "hxi_profile"` at `:7708` (log-only, but `perception/observer.py:199` sets the same value for a camera turn); audit each against `CAPTAIN_CONVERSATION_AGENT`; four non-Captain producers also set `from="captain"`. (F4, Low; needs a promoted turn parked for approval) Carry both markers through `PromotedTurnContinuations` hold and resume and through recovery, so a resumed Captain pass keeps the offer and every reader of the work-item marker keeps its veto. (F5, Low, a feature) Whether the Captain's words relayed through Yeoman or an authenticated external channel should count: it needs channel identity first. (The earlier F1, a recovered promoted turn losing the work-item marker, is retired: such a turn fails closed.)
15. **From M4b's review (P3, injected-only).** An unsafe callsign is read as a path segment when the record's path is built.
16. **From round 3 of M5's review (the Architect's brake, R35).** (GH, P3, injected-only) The census test collapses occurrences to unique file/function pairs (`test_ad1378_s0_turn_provenance.py:270,284`), so a second marked send inside an already-listed function stays green (the reviewer's mutant M19): keep a list, not a set, assert no duplicates, and add the within-function duplicate case. (GI, Low, ordinary) D9 in the main chat binds the Captain's next words in a shared room, which may be addressed to another agent: narrow it to messages that address the agent before any slice learns from verdicts (no S0 consumer does).

## 21. PR text rules (the orchestrator applies them)

The subject has no `AD-` or `BF-` token and none of the words close, fix or resolve; for example "Ezri plays a synthesizer voice from note events through an expressive-output faculty and an operator-installed music host". The body ends `Refs #1935.` It says exactly what the Captain runs (section 15) and that **a restart is needed**. It carries the review rounds and `Size findings: <n>`. **Revision 3f (R26, R33):** it says that merging needs no sound, and tells him: "After the merge, when you are ready to hear it: run the installer and set up `host.json` as in section 15, restart the vessel, then run `--contract`, `--note` and `--twinkle`. If `--note` reports `timeout`, stop there and tell me: that is a known Windows pipe stall with a ready fix, and nothing else is affected." It also says that an existing `crew_grant_tool` grant for `play_synth_phrase` has no effect, by design, **and where music plays: from the HXI chats (the 1:1 profile chat and the main chat), an inline `@mention`, the first round of a group room, a held turn when it is replayed, and the shell. It does not play from the call-open greeting (a held greeting included), in the sanity-gate retry, in agent-to-agent cascade rounds, in a turn resumed after he approves a continue-ask, in timer follow-ups, or from camera turns (R25, R35). The PR also says: "The call-open greeting never plays music; the main chat does. In the main chat, a take's verdict is the Captain's next words in that room, which may be addressed to another agent."**

## 22. Acceptance criteria

- [ ] Every milestone gate is green (M1, M1b-r, M2-r, M3, M3b, M4, M5, M6). The 4c checkers print the expected counts. The broad gate receipt `logs/gates/ad-1378-s0.receipt.json` is green.
- [ ] With `music.enabled` false (the default), every agent's offered tool list is unchanged (test).
- [ ] The mutation rows X1 to X28 each fail their named test (X3 may survive, as recorded).
- [ ] No module under `src/probos` imports a GPL or audio package; the faculty imports nothing from `probos.skills`; `rg "probos\.music"` over `src tests scripts` is empty (tests and command output).
- [ ] The G-B13 numbers are on #1935. **Before the merge** the PR records the M6b `wire_run` evidence: the real worker with its stdin held open through `hello`, `health`, every probe, `stop` and `shutdown`, all completing (R33). **After the merge**, once the Captain gives his A2 go, his smoke's `--contract`, `--note` and `--twinkle` pass against the real worker, reported on #1935; a `timeout` on `--note` or `--twinkle` files the P1 BF from section 20.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 23. Verified Against Codebase

### Revision 1 (2026-11-28, tree `38e5de63`) and revision 2 (2026-11-29, tree `9ae5c29a`)

The full grep logs and the absence checks of revisions 1 and 2 stand as committed in `39343f0d` (this file's revision 2): `agentic_dispatch.py:3308,3310,3641,3657-3662,4056-4062,526,122-137`; `agent_mode.py:68-83`; `effect_tiers.py:31-55`; `agentic_loop.py:157`; `registry.py:158`; `message_receipts_tool.py:34,317,361`; `output_writer.py:33,67`; `finalize.py:227-249,4242`; `shutdown.py:109-121,1668`; `records_store.py:727,811-825`; `routers/agents.py:2991,3050-3056`; `threads/__init__.py:189-196,1560-1567`; `cognitive_agent.py:980,4884-4913`; `experience.py:636,639,692-706,829`; `config.py:42-58,4028`; `config_models/__init__.py:44,292`; `test_ad1270e1_config_facade.py:1531-1534,1584`; `config-profiles.yaml:504-514`; `piper_backend.py:62,70`; `resident.py:47,420`; `fake_kokoro_worker.py:36,54`; `kokoro-fetch.ps1:103-107`; `.gitignore:3`; `counselor.yaml:2`. Not run then (denied): `scripts/check_config_facade.py --check`. The Builder confirms the counts (4c stop rule).

### Revision 3 (2026-11-29; this worktree HEAD `9ae5c29a`, `origin/main` `3ac56582`, the build worktree `speech-ad1378`)

```
wc -c -l prompts/ad-1378-s0-music-host-and-note-events.md            -> 643 lines, 117123 bytes (before this revision)
git show 39343f0d:prompts/ad-1378-s0-music-host-and-note-events.md | wc -c -l -> 643, 117123 (same; git hash-object was denied)
git rev-parse HEAD                                                    -> 9ae5c29a779952cdf964b635ef0f0bf3176b00a4
git log --oneline -3 origin/main                                      -> 3ac56582 (BF-1008 batch E merge)
git diff --stat 9ae5c29a 3ac56582 -- src/probos tests/test_ad1270e1_config_facade.py docs/development/config-profiles.yaml THIRD_PARTY_LICENSES.md scripts .gitignore pyproject.toml
  -> THIRD_PARTY_LICENSES.md +9 (transformers.js entry at :34), pyproject.toml 1 line; no src/probos change
git show 3ac56582:THIRD_PARTY_LICENSES.md | grep -n -i -E "kokoro|arm's length" -> :77 (arm's-length), :178 (Kokoro entry)
git log --oneline -4 feat/ad-1378-s0-music-host-20261129             -> ea71ff67 (M1), 39343f0d (prompt rev 2), 9ae5c29a
Glob speech-ad1378 src/probos/music/*.py                              -> __init__, phrase, protocol, performer, host_client
Glob speech-ad1378 tests/test_ad1378_s0_*.py                          -> phrase, performer, worker, host_client
rg "RULES_ID|def _joins" speech-ad1378/src/probos/music/performer.py  -> :28 RULES_ID = "builtin/1"; :185-191 _joins (touching, legato, no accent; no pitch test)
rg "def order_note_events" speech-ad1378/scripts/musichost_worker.py -> :252-269 (joined note-off key 2, delayed by legato_overlap_s; no pitch test)
rg "class PerformanceLike" speech-ad1378/src/probos/music/protocol.py -> :83
rg "class Intent|class Note|class Phrase" speech-ad1378/src/probos/music/phrase.py -> :61, :78, :94
rg '"joins"' speech-ad1378/tests/fixtures/ad1378_performer_golden   -> captains_example.json:36 (13 true, 1 false); the other 7 all false
Read captains_example.json:9-24 -> D4 D4 A4 A4 B4 B4 A4(2) G4 G4 F#4 F#4 E4 E4 D4(2)
rg -c "probos\.music|probos/music" speech-ad1378/{src,tests,scripts}/**/*.py -> 8 files: worker (3), protocol, performer, host_client, 4 tests
rg '^"""' src/probos/audio/__init__.py                                -> :1 "AD-738 — Server-side audio pipeline (TTS, future: STT)."
rg "tags=" src/probos/creative/output_writer.py                       -> :114 tags=["creative", medium, skill_id]
rg "class SkillDefinition|decay_rate_days: int|acquisition_source: str|ACQUIRED" src/probos/skill_framework.py -> :613, :621, :641, :593
rg "^class QualificationTest|def register_mapping" src/probos/cognitive -> qualification.py:39, qual_skill_bridge.py:59
rg "skills\.db" src/probos/__main__.py                                -> :2759 (reset deletion list)
Glob docs/architecture/self-perception-framing.md                     -> exists; mkdocs.yml:79 nav entry
gh issue view 1904 -> OPEN (BF-1015);  gh issue view 1927 -> OPEN (BF-1018)
spike logs (session files): b10-resetcost:1-16 (reset=True 10.18-10.35 s, one 0.43 s; reset=False 0.08-0.09 s);
  b4-b11:1-11 (warm-up 10.2 s; 30 s/12028 events 2.23 s; idle 0.3 %; CC123 releases a held note; tail -50.4 dBFS);
  b12-chunks:10-24 (bow_pressure static and ramped; 3000 chunks 0.58 s); a1-devices:56,64,65 (Analog (3+4) out and in at 44100, BRIO 48000);
  b0:1-4 (pedalboard 0.9.26, mido 1.3.3, sounddevice 0.5.6, numpy 2.5.5); b3f-save-warm:1-6 and b3f-restore-warm:1-4 (named parameters set before warm-up survive it and restore)
WebFetch pedalboard reference (first 100,000 chars)                  -> reset: "set reset to False" for one stream; nothing on latency compensation
```

### Absence Verified (2026-11-29, revision 3)

```
CLAIM: no src/probos/skills package exists yet
RUN:   Glob src/probos/skills* (this worktree)
FOUND: no files
HOLDS: yes

CLAIM: no layer rule in tests/test_layer_boundaries.py names audio, music, skills or perception
RUN:   rg '"(audio|music|skills|perception)' tests/test_layer_boundaries.py
FOUND: no matches
HOLDS: yes (the seams guard is the only enforcement)

CLAIM: the built worker names no skill control
RUN:   rg "expression" speech-ad1378/scripts/musichost_worker.py (inside a wider pattern)
FOUND: no line containing "expression"
HOLDS: yes (probe_hold keeps it that way in M6)

CLAIM: nothing outside the module's own files, its tests and the worker imports probos.music (no shim needed)
RUN:   rg -c "probos\.music|probos/music" over speech-ad1378 src, tests, scripts (*.py)
FOUND: 8 files, all inside music/, the four ad1378 tests and the worker
HOLDS: yes at the time of reading (M3 still being written)
```

**Not verified (state what this revision rests on instead):**
- `git hash-object` of the revision-2 file was denied; the line and byte counts match the committed blob exactly.
- `git -C D:/ProbOS-worktrees/speech-ad1378 status` was denied; the build state comes from the orchestrator's request, the branch log and Globs of the build worktree.
- M3's `host_client.py` was not read, because it is being written; section 3 reflects `brief-m3.md`'s decisions.
- The round-1 reviews of M1b and M2 are still running (addendum slots in sections 6, 11 and 13).
- Whether pedalboard compensates plug-in latency at `reset=False`: undocumented in the half read; measured in M6 (G-B13).
- Whether SWAM's standalone app state equals VST3 `raw_state`: not tested; D22 avoids it.
- Whether any existing decay, pruning or archive path can delete Ship's Records `creative/` entries: not enumerated here. S2 must enumerate it and add the retention guard test (section 4a).
- `scripts/check_config_facade.py --check` was not run (the 4c stop rule).
- `scripts/ad_ceiling.py` was not run, because this revision allocates no number.

### Revision 3f (2026-11-30; the orchestrator, from the review rounds; the S0 branch at `18b4dce5` (M6b committed) and M5 as committed in `156cff46` (tree `478f3ee5`, the round-4 candidate `refs/review/ad1378-m5-r4`). Every grep below was re-run at `156cff46`, because round 3's repair (R35) moved the lines)

```
CLAIM: the work-item marker exists once, is set before the dispatch, reset in a finally, and is now a veto read by the offer and by invoke
RUN:   git grep -n "DISPATCHED_WORK_ITEM_RUN" 156cff46 -- src
FOUND: command_escalation.py:100 (the ContextVar, a bool); cognitive_agent.py:2358-2381 (set at :2360, reset at :2381);
       agentic_dispatch.py:3328 and :3340 (the offer's veto); synth_phrase_tool.py:242 and :246 (invoke's veto)
HOLDS: yes

CLAIM: the Captain-conversation marker (R25) exists once, is set in one place, and is read by the offer and by invoke
RUN:   git grep -n "CAPTAIN_CONVERSATION_AGENT" 156cff46 -- src
FOUND: turn_provenance.py:32 (the ContextVar, a str or None), :43 (the only `.set(`) and :47 (the reset in a finally);
       agentic_dispatch.py:3329 (import) and :3343 (`== agent_id`, after the work-item veto at :3340);
       synth_phrase_tool.py:243 (import) and :248 (`!= agent_id`; invoke's order is the withheld keys and the veto at :246,
       the marker at :248, then the thread check at :251)
HOLDS: yes

CLAIM: exactly six entry points call captain_conversation(, each around its intent_bus.send( alone
RUN:   git grep -n "captain_conversation(" 156cff46 -- src
FOUND: experience/commands/session.py:140 (handle_message, the shell); routers/agents.py:3715 (_agent_chat_impl, the send that
       agent_chat reaches; `agent_id if _captain_utterance else None`, R35); routers/chat.py:274 (the main-chat _send_one) and :626
       (the inline-callsign send); routers/thread_fanout.py:799 (_dispatch_intent, `agent_id if captain_turn else None`; round 0 passes
       `captain_turn=opener_id is None` at :1676 and the AD-935 cascade passes nothing); startup/finalize.py:3163
       (_wire_deferred_turns._dispatch, the AD-1230 replay; `agent_id if params.get(CAPTAIN_UTTERANCE_PARAM) is True else None`, R35)
HOLDS: yes (six sites and the definition at turn_provenance.py:38; each `with` body is the one awaited send)

CLAIM: absence: no other production code marks a turn; the ten other literal direct_message producers fail closed
RUN:   git grep -n 'intent="direct_message"' 156cff46 -- src
FOUND: 16 producers; the six above build theirs at session.py:113, agents.py:3645, chat.py:262 and :615, thread_fanout.py:779
       and finalize.py:3165; the ten that never set the marker are after_action.py:420, channels/base.py:453,
       cognitive_agent.py:2335 (the AD-839 fallback), pacing_scheduler.py:200, reply_pipeline.py:682 (the sanity-gate retry),
       qualification_tests.py:53, yeoman.py:486, federation/bridge.py:2029, perception/observer.py:196, stand_down.py:479.
       `.set(` on the marker occurs only at turn_provenance.py:43.
HOLDS: yes

CLAIM: a Captain turn promoted to the background keeps the offer on its first background pass, and a pass resumed after an
       approval is not offered (the documented cost); a fallback work-item run is never offered
RUN:   the reviewer's promotion probe with the Captain turn created inside `captain_conversation` (`runs\m5-r2a-probes\promotion_marked.py`, a
       scratch export of refs/review/ad1378-m5-r2a, the real capability-request approval and promotion machinery, the stand-in worker)
FOUND: CAPTAIN_FIRST_OFFER=['play_synth_phrase', 'work_item_status'] (one simulated play); CAPTAIN_RESUMED_OFFER=['work_item_status'] (0 plays);
       FALLBACK_FIRST_OFFER and FALLBACK_RESUMED_OFFER=['work_item_status'] (0 plays; the resumed pass's work-item marker was
       [True, False], so it was the Captain marker that withheld it); PROMOTION_MARKED_OK
HOLDS: yes (this is the `create_task` context-copy reading the Architect reasoned and the round-2 reviewer was asked to run; from r2b on the route tests `test_t2a_*` and `test_t2b_*` in `tests/test_ad1378_s0_route_provenance.py` pin it, and they pass at `156cff46`)

CLAIM: the practice record's constants
RUN:   git show HEAD:src/probos/skills/violin/practice_record.py | rg "MAX_PENDING_PER_THREAD|MAX_TIED_ROWS|RESTORE_TIMEOUT_S|CAPTAIN_SOURCES"
FOUND: :39 MAX_PENDING_PER_THREAD = 20, :40 MAX_TIED_ROWS = 2_000, :41 RESTORE_TIMEOUT_S = 5.0, :49 CAPTAIN_SOURCES
HOLDS: yes

CLAIM: a grant never offers the tool
RUN:   git grep -n "_BLOCK_ONLY_TOOL_IDS" 156cff46 -- src tests
FOUND: agentic_dispatch.py:159 (the frozenset) and :3138 (the grant drop at granted_ids' construction);
       test_ad1378_s0_synth_tool.py:34 (the import) and :642 (the pin)
HOLDS: yes

CLAIM: R35: the replay param is written by one place and read by one place, and the tool and the offer never read it
RUN:   git grep -n "CAPTAIN_UTTERANCE_PARAM" 156cff46 -- src
FOUND: turn_provenance.py:24 (`__all__`) and :30 (the constant, "captain_utterance"); routers/agents.py:48 (import) and :3695
       (the only writer: `_params[CAPTAIN_UTTERANCE_PARAM] = True`, under `if _captain_utterance`, and `_captain_utterance =
       req.system_trigger is not True` at :3597); startup/finalize.py:3147 (import) and :3163 (the only reader, `is True`)
HOLDS: yes (the route already classifies `req.system_trigger is True` as origin "system" for the AD-1346 shadow seam at
       agents.py:2980; the model field is `system_trigger: bool = False`, api_models.py:200)

CLAIM: R35: one function decides thread inclusion, at the offer and at the invoke
RUN:   git grep -n -E "in_conversation_thread|thread_includes_agent" 156cff46 -- src
FOUND: threads/__init__.py:124 (the pure rule: a non-empty str agent id, and the id in a list or tuple `participants` or the thread id
       is MAIN_CHAT_THREAD_ID (:118)); synth_phrase_tool.py:104 (the async reader, fail-closed: no store, a bad id, a read error or None
       are all false) with its invoke use at :251; agentic_dispatch.py:3335 (import) and :3345 (the offer, the last condition)
HOLDS: yes (one `get_thread` read per eligible offer and none for a refusal that comes before it: measured by the round-4 reviewer
       and by the orchestrator's probes)

CLAIM: absence: nothing else calls the removed `_in_conversation` method
RUN:   git grep -n -E "\b_in_conversation\b" 156cff46 -- src tests
FOUND: no matches (exit 1)
HOLDS: yes

CLAIM: R35 class sweep: nothing besides the call-open greeting sends text through a marked entry point that the Captain did not choose
RUN:   git grep -n -E "system_trigger" 156cff46 -- ui/src src; and each UI caller of the six endpoints, read (`m5-r3-class-sweep.md`)
FOUND: the greeting is the one synthetic sender (`ProfileChatTab.tsx` call-open, `system_trigger: true`); `/feedback good|bad` is a slash
       command that reaches no agent turn; `appendMessage` posts `role: system` only; the AD-970 kickoff (`proactive.py:4769`) passes an
       opener id. The round-4 reviewer added one caller: A2UI choice, multi-select and form responses reach `sendText` at
       `ProfileChatTab.tsx:2560` (`(opt) => sendText(opt)`), and each needs an explicit Captain click or submit, so it is the Captain's
       act (the offered text came from an agent's card; the choice is his)
HOLDS: yes

CLAIM: RenderChunk is a NamedTuple and render_seconds adds one sample
RUN:   git grep -n -E "class RenderChunk\(NamedTuple\)|def render_seconds" HEAD -- scripts/musichost_worker.py
FOUND: :351 and :820, as stated in R29
HOLDS: yes

CLAIM: the loader exercises numpy.fft before serving (R32), and a fresh-process test proves no native module loads later
RUN:   git grep -n -E "np\.fft" HEAD -- scripts/musichost_worker.py; git grep -n "test_no_native_module_is_first_imported_after_the_loader_returns" HEAD -- tests
FOUND: musichost_worker.py:1316 (`np.fft.rfft(np.zeros(8))`, in load_pedalboard_engine at :1303) and :1317 (`np.fft.rfftfreq(8)`, which a
       round-2 reviewer found redundant: size finding R2-SIZE1, recorded as a follow-up); the probe's own uses at :865 and :867;
       tests/test_ad1378_s0_worker.py:2800 (a `-I` child process that snapshots the native modules after the loader and after a full offline job cycle)
HOLDS: yes

CLAIM: the smoke reads the escaped-quote form
RUN:   git show HEAD:scripts/musichost_smoke.py (def read_intent at :300; INTENT_EXAMPLE at :95)
FOUND: strict JSON first, then a uniformly escaped text; the example uses backslash-escaped quotes
HOLDS: yes

CLAIM: absence: the music host worker has no initialization_timeout and no stdin reader of S1's kind
RUN:   git grep -n "initialization_timeout" HEAD -- src scripts tests;
       git grep -n -E "stdin_reader|PeekNamedPipe" HEAD -- scripts/musichost_worker.py
FOUND: no matches (exit 1) for both
HOLDS: yes (R34 and follow-up 12 therefore add them later)
```

**Not verified here:** the M6b real-plug-in numbers (the hello about 21 s; the latency of 882 samples at 44.1 kHz and 960 at 48 kHz), which are the M6b Builder's and the reviewers', not this revision's; every statement about a real stream open (the Captain's smoke is that test); the route-level proof that the marker reaches the model's offer through the real routes, which is the route tests (r2b, r2c and R35's greeting, replay and main-chat cases) and the round-3 and round-4 reviews.
