# AD-1378 S1 — hearing: the crew's faculty for non-speech sound, first used to hear the Captain's violin

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29, revision 2 (the Captain's answers of 2026-11-29 ~12:05 MST, #1935 comment 7261028188: hearing listens by default and he mutes it; Ezri is told the state; A5 approved; her voice through `Analog (3+4)` in shared mode)
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29, revision 2a (decisions after the H1 and H2 builds, before their review K1: the gate on the wire, R11's mute latch, rulings on H1's and H2's readings)
**Amended by:** the HXI-lane orchestrator, 2026-11-29 ~15:40 MST, **revision 2b**: the four amendment requests of the Architect's HXI build prompt (`prompts/ad-1378-hxi-hearing-and-lessons-ui.md` section 12, S1-A1 to S1-A4), applied as written. Changes R17 to R20 below.
**Amended by:** the HXI-lane orchestrator, 2026-11-29 ~17:00 MST, **revision 2c**: the Architect's decision at the round-three brake of K1 (`arch-k1-brake-answer.txt`, `claude-architect` session `b33663ef-9176-4af6-85a2-5988a48ee567`), applied as decided. Change R21 below.
**Amended by:** the HXI-lane orchestrator, 2026-11-29 ~18:35 MST, **revision 2d**: the Architect's decision at the brake after K1's fourth round (`arch-k1-brake6-answer.txt`, `claude-architect` session `18fe3e4f-9cca-4a50-a459-59d77bb96a65`), applied as decided. Change R22 below.
**Amended by:** the HXI-lane orchestrator, 2026-11-29 ~20:30 MST, **revision 2e**: the Architect's decision at the brake after K1's fifth round (`arch-k1-brake7-answer.txt`, `claude-architect` session `cf5d82b0-e6fa-479c-8bd0-c3bf6c1adf5c`), applied as decided. Change R23 below.
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29, revision 2f (its own decisions D-H3-1 to D-H3-6 after the H3 build, `arch-h3-answer.txt`, `claude-architect` session `d685386f-a18b-4ddd-8808-38df9faf8b3b`: a Windows-safe stdin reader, onset-timed note starts and a split confirmed by an RMS rise, `ANALYSIS_MARGIN_S = 30.0`, and milestone H3b). Changes R24 to R40 below.
**Amended by:** the HXI-lane orchestrator, 2026-11-30 ~07:10 MST, **revision 2g**: the Architect's triage of the H3b stop (`arch-h3b-answer.txt`, `claude-architect` session `0449b3cb-e7a6-4d73-aac4-d5b768cee6f1`, `Design: holds`), applied as decided. Changes R41 to R46 below; the wording of the split, start and short-note rules, the constant's rationale and the section 11 corrections is the Architect's.
**Amended by:** the HXI-lane orchestrator, 2026-11-30 ~09:15 MST, **revision 2h**: the Architect's triage of the H3b-2 stop (`arch-h3b2-answer.txt`, `claude-architect` session `67c1de71-aca0-49db-9811-178d4841f771`, `Design: holds`) and his decision on the follow-up that the onset times' rounding decides the windows (`arch-h3b2-followup-answer.txt`, same session, `Design: holds`), applied as decided. Changes R47 and R48 below; the wording of the survival test, the slack, the tests, the mutation rows Y50 to Y57 and FS19 is the Architect's.
**Amended by:** the HXI-lane orchestrator, 2026-11-30 ~09:55 MST, **revision 2i**: the Architect's cite check of H4 to H6 against the merged S0 (`arch-h4cites-answer.txt`, `claude-architect` session `ed783128-e718-4031-9e94-21788b3b3c64`, `Design: holds`), applied as decided. Changes R49 to R55 below; the corrected cites, the count pins H4 did not list, the H5 offer-gate hardening (D-H5-1, D-H5-2), D-H4-1 and the mutation rows Y58 and Y59 are the Architect's.

**One line:** A crew member the Captain has enabled for hearing can listen, whenever she chooses to and the Captain has not muted it, to the instrument input he set up. She receives no audio. She receives numbers measured from it: each note's pitch (nearest note and cents), its onset and duration, its level, and the phrases they form. She is always told whether hearing is on or muted. The general **hearing faculty** (`probos.audio.hearing`) does the measuring through a one-shot operator-installed worker (`scripts/hearing_worker.py`, librosa pYIN, run from `tools/hearing/venv`). The tool `listen_to_sound` is Ezri's handle on it. The violin never reaches the speech path, and the speech path never reaches the hearing faculty.

**Status:** draft, **revision 2f**. **Owning issue:** #1935, which stays open for S2, solo practice and the live checks. Commits say `Refs #1935.` and never use a closing keyword.
**Dependencies:** H1 to H3 (section 11) depend on nothing and may be built now, on their own branch from `origin/main`. Revision 2 changed nothing in H1 or H2. **Revision 2a amends both, in one Builder milestone H12-a before the review K1** (section 13): the gate on the wire (R12) and the H2 rulings (R14). **Revision 2f adds milestone H3b** (section 11, Section 3b) after H3, on the same branch; H3b needs H3 committed and the vessel PC, nothing of S0. H4 needs H3b. H4 to H6 need **S0 merged** (contract `prompts/ad-1378-s0-music-host-and-note-events.md`, revision 3 at `de095170` plus revision 3a, including M3b's `probos.audio.expressive` and `probos.skills.violin`). No BF-1018 dependency: S1 stores no lesson memory.
**Verified at:** revision 1 at this worktree's HEAD `9ae5c29a` (`origin/main` `a787a618`), with S0's code in flight read at `D:\ProbOS-worktrees\speech-ad1378`. Revision 2's new claims were verified at the same HEAD `9ae5c29a` (section 23).
**AD number:** AD-1378 (#1935). S1 allocates no AD or BF. The ceiling is AD-1378, next AD-1379 (`scripts/ad_ceiling.py`, three sources agree, revision 1).
**Estimated tests:** about 130 new tests in 9 files, plus 2 fixtures (a fake worker and a frame-track fixture), and one new row in `tests/test_bf892_spawn_env_guard.py`; the UI cases belong to the HXI lane (section 14). Revision 2f: H3 built 114; H3b adds about 18 (7 reader tests, 11 segmentation fixtures) and two self-test cases.

Markers: `CAPTAIN-ANSWER` marks a question on #1935 (section 21); the contract uses the stated default until he answers. `MEASURE` marks a number H3 measures on the vessel PC; the contract gives the starting value and the stop rule.

### Changes in revision 2 (2026-11-29)

| # | Change | Where | Source |
|---|---|---|---|
| R1 | **Sessions are gone. Hearing is on by default for an enabled, allowlisted crew member, and the Captain mutes it.** `HearingSessions` (`sessions.py`) becomes `HearingControl` (`control.py`). The mute is per crew member and persists across restarts and resets in her `PerceptionProfile` (`crew_profiles.db`), beside the camera binding. No expiry, no minutes, no session routes; the config loses `session_default_minutes` and `session_max_minutes`. | D10, D11, Section 0, sections 2, 8, 10, 11 (4a to 4f, 5b to 5d), 12, 13 | Captain, comment 7261028188, seams answer 3 |
| R2 | **Ezri is told the state** (the trial-disclosure rule, #1123): a service-written sentence on the offered tool each run, a `hearing` and an `input_read` field in every result, and a `muted` refusal that never looks like silence. | D17, section 8 | the same |
| R3 | **New events and their declarations:** `hearing_mute_changed` replaces `hearing_session_changed`; both events are declared DURABLE in `event_persistence.DECLARATIONS` (revision 1 missed it: `probos.events` refuses to import an undeclared member). | Section 0 | `event_persistence.py:47`, `:483-497` |
| R4 | **The listener delivers its callbacks on the event loop**, so the HXI's coroutine listener is not lost. | 4b | `runtime.py:2062-2077` (AD-1274) |
| R5 | **The spawn-environment inventory row** for `HearingListener`'s launch. No other S1 file under `src/` launches a process. | 4b, sections 10, 12, 22 | S0 M3's finding; `tests/test_bf892_spawn_env_guard.py:82-105`, `:480`, `:499-502` |
| R6 | **S1-H** becomes the mute control, the always-visible on/muted state, the listening indicator and the speech-mic guard. | section 14 | Captain |
| R7 | Q1 (when hearing may listen), Q4 (A5) and Q5 (A3, where her voice plays) are answered. The live check gains the mute and restart steps (G-H9). | sections 15, 21 | Captain |
| R8 | **H3's `--listen` flag moves to H4.** It runs through `HearingListener`, which H4 builds (a revision-1 ordering defect). | sections 11 (3, 4) | revision 1's own section 11 |
| R9 | Budgets and timeline restated. | sections 13, 19 | |
| R10 | **S2's amendments (text only; no S1 code or test changes):** the pause lock lives in S2's `probos.audio.floor.AudioFloor`, which both tools hold and the lesson service drives; the speech-playback signal is S2's route; S1 keeps no audio, and S2 adds `record_to` for lessons only; H2 keeps `parse_request`'s field handling table-driven; S2 no longer waits on BF-1018. | D9, D13, sections 11 (H2), 14 (item 4), 19, 22 | S2 contract revision 2, sections 8, 9 and 23 |

### Changes in revision 2a (2026-11-29, after the H1 and H2 builds)

| # | Change | Where | Source |
|---|---|---|---|
| R11 | **A mute that lands after `captured` and before the result is built discards the numbers.** The listen's ticket now lives from `begin_listen` until the tool's new `control.finish_listen(listen_id) -> bool`, not until `end_listen`: the killer stays registered through the analysis, and a mute at any point sets a latch on the ticket that an unmute does not clear. The tool asks `finish_listen` once, with no await between it and the return; `True` gives `muted_while_listening` for every outcome but `cancelled`. Before this, `end_listen` ran at `captured`, so a mute during the analysis (1 to 3 s) or after the reply left the numbers in her result. | D10, table 5b, sections 8 (steps 6 and 7, the status table), 11 (4c), 12, 13 (Y34 to Y36), 15 (G-H9 e) | S2 revision's recommendation; this revision's reading of 4c and step 6 |
| R12 | **The gate is on the wire: `window.gate_dbfs`**, the `gate.sound_dbfs` the worker applied to this capture (rounded to 0.1 dB), bounded by the decoder to the profile's range (-90 to -10). The tool passes it to `features.segment`, and the `heard` result's `window` shows it. Ranked: (a) this; (b) the ProbOS side reads the profile itself, rejected: two processes read one file the Captain edits between listens (D15), so the gate segmenting the frames could differ from the gate that ended the window, and nothing would show it; (c) a margin over `noise_floor_dbfs`, rejected: a new semantic for a measured number, and it changes H1's tested rule; (d) a constant, rejected: it ignores the A5 calibration. | sections 6, 8, 9, 11 (H1, H2, H3), 12, 13 (Y31 to Y33) | H1's decision 2 (`features.py:257-281`; `protocol.py:74-82`, `:287-296`) |
| R13 | **H1's decisions 1 and 3 become contract text:** the faculty's hop is the exact `hop_length / sample_rate` (the wire's rounded `hop_s` is only cross-checked); an energy start may fall up to one hop before the detected onset. | sections 6, 9 | `protocol.py:89-90`, `:299-303`; `features.py:24`, `:152` |
| R14 | **Rulings on H2's twenty readings** (table 6a): sixteen accepted as written, as contract text or as implementation detail; four amended in H12-a: **#13** a find-spec preflight for the analysis packages before the input opens; **#8** an invalid sample rate or format at open is `unsupported`, not `device_busy`; **#20** `select_channel` is removed (no production caller) and Y7 and Y8 are rerun against the production callback; **#10** the live check's clip path is profile-relative. Section 4's `clipped` threshold is corrected to the built 0.999 of full scale (#2). | sections 4, 6, 6a, 8, 11, 12, 13, 15 | `h12-handback.md`; `hearing_worker.py` lines cited in table 6a |
| R15 | **Pinned messages for `analysis_failed` and `timeout`** (section 8 mapped both statuses but pinned no text), and the listener's exit-2 rule: exit 2 before `listening` is `host_unavailable`; any end without a reply after `listening` is `failed`. | sections 8, 11 (4b) | #13's ruling |
| R16 | **Milestone H12-a** (about 60 tool calls) before K1, and K1 reviews H1 + H2 + H12-a as one candidate. Total about 845 tool calls. | section 13 | |

### Changes in revision 2b (2026-11-29, from the HXI build prompt's amendment requests; text only, no S1 code or test of H1 to H3 changes)

| # | Change | Where | Source |
|---|---|---|---|
| R17 | **The error body (S1-A1).** Every route refusal answers `{"detail": "<code>"}`, or `{"detail": {"code": "<code>", ...}}` when it carries fields (`mute_not_durable`: `{"detail": {"code": "mute_not_durable", "applied_until_restart": true}}`); S1-H reads `detail` or `detail.code`. Section 4d's earlier `503 {"code": "mute_not_durable", ...}` is replaced by that form. | 4d | HXI prompt S1-A1 (FastAPI's `HTTPException` answers `{"detail": ...}`) |
| R18 | **The id (S1-A2).** `agent_id` in `GET /state`, the mute routes and both events is the runtime agent id (the key the HXI's agent map uses), never a certificate UUID or DID. | 4d, section 0 | HXI prompt S1-A2 |
| R19 | **The stereo rule (S1-A3).** S-4 and section 14 item 3 read "`channelCount` is 2 or more", not "2". (Chrome reportedly gives 1 with echo cancellation on, so the device-name check is the guard that fires; the stereo half stays as the stated fallback.) | section 7 S-4, section 14 item 3 | HXI prompt S1-A3 |
| R20 | **A route-shape test (S1-A4).** H4 adds `test_state_shape_matches_the_hxi_fixture`: the key sets of a real `GET /state` answer, of an agent entry and of `input` equal those of `ui/src/__tests__/fixtures/ad1378/hearing-state.json`, and the keys of the mute 200 answer equal those of `hearing-mute-200.json`. The fixtures are built on the HXI branch (`feat/ad-1378-hxi-ui-20261129`, UH1); **the orchestrator briefs H4 after UH1 has merged, so the fixtures are in the tree.** If the merge order differs, the orchestrator decides how the test finds them; **the test never reads outside the repository and never skips silently.** | 4d, section 12 | HXI prompt S1-A4 |

### Changes in revision 2c (2026-11-29, after K1's third round; text only)

| # | Change | Where | Source |
|---|---|---|---|
| R21 | **What a tie is.** Section 9 says "Ties go to the earlier index"; two costs are a tie when they differ by **no more than the float-error bound of that computation** (`compare.py`: a tolerance worked out on each call from the number of notes, the largest time and the window, not a fixed constant). Below that bound floats cannot tell a tie from a real difference. The window stays "a positive finite number" (no bound): the tolerance scales with 1/window. It clarifies the rule and widens nothing. | section 9 (D5, the alignment bullet) | the Architect, K1 round-three brake |

### Changes in revision 2d (2026-11-29, after K1's fourth round; text only)

| # | Change | Where | Source |
|---|---|---|---|
| R22 | **The tie allowance applies at each step of the alignment, so the alignment returned may cost up to `(n + m)` times that bound more than the least cost (about 10 ns of onset for 200 notes over 60 s); no alignment cheaper by more than that is passed over.** K1's fourth round built ten near-ties at 44.1 kHz whose per-step allowances added up to about eight times the bound. The rule of section 9 is unchanged; this states the guarantee the code gives. The bound's arithmetic is evaluated so that no intermediate overflows: `_tie_eps` is `inf` only when `t_max / window` itself exceeds the float range (a window too small for the times: every cost is then a tie, broken by the earlier index); start times whose magnitudes overflow are outside the domain. A whole-alignment budget is **follow-up FS10** (its open problem is keeping the earlier-index order between a miss and an extra under a budget that depends on the path taken). | section 9 (D5, the alignment bullet) | the Architect, K1 fourth-round brake (option A of two) |

### Changes in revision 2e (2026-11-29, after K1's fifth round; text only)

| # | Change | Where | Source |
|---|---|---|---|
| R23 | **The window test is evaluated in floats on the computed gap, so a pair whose gap lies within that gap's rounding error of `onset_window_s` (about `8 * t_max * 2**-53` s; 5e-14 s for a `t_max` of 60 s) may be admitted or refused; the bound of R22 holds over the pairs as admitted.** K1's fifth round found a pair whose true gap is exactly the window (model onsets at frames 7 and 32 at 512 / 44,100 Hz, attempt onsets 0.2 and 0.740249433106576, window 0.25) computed as 0.25000000000000006 and refused, so its second note was reported missed and extra instead of 250 ms late. No code changes: this states the admission rule the code already has; the measurement's own resolution is one hop (11.6 ms at 44.1 kHz). A tolerant edge is **follow-up FS11**. | section 9 (D5, the alignment bullet) | the Architect, K1 fifth-round brake (rescope) |

### Changes in revision 2f (2026-11-29 ~23:56 MST, after the H3 build; decisions D-H3-1 to D-H3-6)

**What H3 found** (`h3-builder-report.md`; the orchestrator's re-runs `runs\orch-h3-selftest.txt`, `runs\orch-h3-twinkle.txt`, `runs\orch_h3_stdin_probe.py`; frame dumps in `runs\h3-scratch\`): (1) on Windows a thread blocked reading an inherited pipe stalls the next native import for good, so the worker hangs whenever its stdin stays open, as H4's listener holds it; (2) at -55 dBFS noise `onset_detect` fires inside steady tones and every onset split a note (G-H2 FAIL: 6 to 13 notes per held tone); (3) on SWAM, voicing-started notes lag their attack by +59 to +108 ms and a slur by +103 ms (G-H4 onset FAIL; pitch and counts pass).

**The decisions** (the Architect's own, applied here as decided):
- **D-H3-1, the stdin reader.** A new `stdin_reader(fd)` polls a Windows pipe with `PeekNamedPipe` (`STDIN_POLL_S = 0.05`) instead of blocking in `os.read`; anything else keeps the blocking read. The rule, in section 6: on Windows no thread may block in a read of an inherited pipe while anything else in the process can run. An open-pipe regression test in a real child process. Rejected: importing everything first (a DLL can load later, at a device open); a second stop channel (changes H4's design). **The music host's half is S0's prompt:** the S0 worker pins the same rule now, and the port of this reader to it is a follow-up after S0 merges (section 20).
- **D-H3-2, starts and splits** (`features.py`). Four new constants (`START_REACH_S`, `REATTACK_RISE_DB`, `REATTACK_BEFORE_S`, `REATTACK_AFTER_S`); an onset splits a note only when the RMS rises at least `REATTACK_RISE_DB` (0.8 dB, revision 2g) across it; a note starts at the earliest unused onset up to 0.15 s before its first stable frame; ends never overlap; a new `HeardNote.timed_by` field. `onset_detect` is kept as the timing source and never splits alone. **Revision 2g (D-H3b-1 to D-H3b-3):** a split never forms a short note, lead-in onsets must reach the gate, and onset-timed starts sit at the onset.
- **D-H3-3, the slur lag.** Accepted with a stated limit: a slur with a detected onset is timed by it (about -13 ms on the SWAM pair); without one it lags up to about 110 ms (measured +103), and `timed_by` says which.
- **D-H3-4, `ANALYSIS_MARGIN_S = 30.0`** (the cold-numba-cache 25 s plus 5 s for the unmeasured device open), with a retake rule in H4.
- **D-H3-5, the order.** H3 is committed as built, its gate table recording G-H2 and G-H4 as measured FAIL; `test_onsets_selftest_within_25_ms` (`test_ad1378_s1_worker.py:2515`) is neither `xfail` nor weakened (it fails in the hearing venv, skips in the ProbOS venv). Then **H3b** (Dec 1-3, one Builder, its own diff review), then H4 after H3b and S0's merge.
- **D-H3-6, the amendments** below.

| # | Change | Where | Source |
|---|---|---|---|
| R24 | The CLI list: `--selftest [--profile]`; `--level --seconds N` with its line shapes, a required profile, a clip profile refused; `--seconds` only with `--capture-clip` or `--level`. | section 6 (CLI) | Builder request 1 |
| R25 | The installer's self-test proves the stack runs (exit 0, at least one case, every reply `ok`); PASS/FAIL is `hearing_smoke.py --selftest`'s. | section 11 (Section 3), section 15 step 1 | Builder request 2 |
| R26 | "Import time" is import plus touching `pyin`, `yin`, `feature.rms` and `onset.onset_detect` (librosa loads lazily). `ANALYSIS_MARGIN_S = 30.0`, with the 10/20/25 s basis and the retake rule. | D8, Section 3 (G-H3), Section 4 | Builder request 3; D-H3-4 |
| R27 | The venv has 27 packages; the licence list adds certifi MPL-2.0 (unmodified) and the others H3 read from `METADATA`. | section 3 | Builder request 4 |
| R28 | The Windows pipe rule, `stdin_reader`, `STDIN_POLL_S` and the open-pipe regression test. | section 6, 6a #19, Section 2, Section 3b | Builder request 5; D-H3-1 |
| R29 | The start rule, the RMS-confirmed split rule, the end rule, the four constants and `timed_by`. | section 9 | D-H3-2 |
| R30 | `start_s`'s error figure: ±25 ms synthetic; on SWAM's bowed attacks typically within 25 ms, up to 60 ms; a slur as D-H3-3. A `timed_by` row; `onset` means what started the note. | section 4 | D-H3-2, D-H3-3 |
| R31 | `onset_detect` is the start-timing source and a split candidate confirmed by an RMS rise; it never splits alone. | section 6 (analysis) | D-H3-2 |
| R32 | G-H2 and G-H4's new wording, including the -70 dBFS cases and the vibrato clip; H3 records its FAILs as measured. | Section 3 | D-H3-2, D-H3-5; Builder request 6 |
| R33 | **New Section 3b, milestone H3b** (about 90 calls). | section 11, sections 10, 12, 13 | D-H3-5 |
| R34 | The slur limit is settled; new risks: his vibrato or a fast crescendo splitting a note. | sections 16, 19 | D-H3-3 |
| R35 | The live check: one long vibrato note gives one note; one re-bowed repeated pair gives two. | section 15 step 6 | D-H3-2 |
| R36 | H3b on Dec 1-3 in the timeline. | section 19 | D-H3-5 |
| R37 | The tool result's notes carry `timed_by`. | section 8, Section 5 | D-H3-2 |
| R38 | `hearing.md` quotes the new constants by name. | Section 6 (H6) | D-H3-2 |
| R39 | Prior art: the pYIN notes plug-in's RMS-rise rule, a GPL design reference only. | section 16 | D-H3-2 |
| R40 | Follow-ups: the music-host reader port, the Kokoro worker check, a slur back-fill, median alignment (S2). | section 20 | D-H3-1, D-H3-3 |
| R41 | **Revision 2g.** The split rule: a confirming onset (unused, within reach of `k`, inside the start window, with the rise) and a survival test, so no split forms a short note; an onset that does not split is not marked used. | section 9 | D-H3b-1 |
| R42 | The short-note rule is applied as each note is closed: merged into the kept note before it when joined, else dropped; **a dropped note releases the onsets its start used**; `prev` is always a kept note. | section 9 | D-H3b-1 |
| R43 | The start rule, all three kinds: an onset qualifies by being unused, in the window and reaching `gate_dbfs` within `REATTACK_AFTER_S` (a lead-in noise onset does not); with a `t*` the start is the onset and `timed_by` is `onset`, else the first stable frame and `frame`; an energy start is therefore always `onset`. | section 9 | D-H3b-2 |
| R44 | `REATTACK_RISE_DB = 0.8` (was 2.0), with the measured margins; an adaptive threshold is follow-up FS18 (the Architect's text said FS12, which the follow-up list already used); the live check's vibrato step matters more. | sections 9, 15, 19, 20 | D-H3b-3 |
| R45 | Section 3b and 11 corrections: the regression test's `stopped` bound is 10 s; the smoke test's oracle and count edits; "default vibrato" means `vibrato_depth` 0.00, so the clip is rendered at 0.8; new tests 12 to 18; mutation rows Y44 to Y49 (and Y40's killers corrected). | Section 3b, section 13 | D-H3b-4 |
| R46 | **The order and the acceptance.** H3b is split: **H3b-1 (Part 1, the stdin reader) is reviewed and committed alone** (`1233fc74`), then **H3b-2 (Part 2) under revision 2g**; nothing is relaxed (G-H2 10 of 10, Twinkle 14 notes with every start within ±60 ms and at least 10 of 13 within ±25 ms, G-H1 unmoved, held notes and the vibrato A4 one note each), with a new stop rule: the 10 s render at least 11 of 12 and the 60 s render at least 67 of 70. S2's use of `timed_by` is unchanged (every energy start is now `onset`). | Section 3b, section 13 | D-H3b-5, D-H3b-6 |
| R47 | **Revision 2h.** The survival test follows the gap rule, the pitch rule (running median, pending frames, flush at a dropout, shared `_extend`) and the end of the track; a later energy split is not followed and its residue is disclosed. | section 9 | D-H3b-1 |
| R48 | **Revision 2h.** `ONSET_TIME_SLACK_S = 2e-4` at every start-window and reach comparison (the worker's 1e-4 s time resolution); all window edges inclusive (the low edge was exclusive); `_EPS` stays where both sides are computed from frames, hop and constants. | section 9 | D-H3b-2 |
| R49 | **Revision 2i.** H4's config (4a): `HearingConfig` copies `MusicConfig`'s validator rules (`python_path` without `.exe`, `max_listen_seconds` with `Field(ge, le, allow_inf_nan=False)`); the facade, baseline and config-profiles census numbers measured at `60051d99` and after H4 (names 313, owned 300, models 231, fields 1900, baseline models 232, reachable 449, default_false 228, never_armed 143). | section 4 (4a) | D-H4-1 |
| R50 | **Revision 2i.** H4's spawn row and the two AD-1346 censuses (effect census System 21 to 22, total 41 to 42; file-write census files 74 to 75, System 69 to 70): the listener is a launch and its stderr file a file-write site, as S0's M4a had; srp-size stays 92. | section 4 (4b) | the Architect |
| R51 | **Revision 2i.** H4's events (4f): both are routed DURABLE members; the counts in the three `test_ad1195_*` files (390 to 392, routed 30 to 32, DURABLE 38 to 40, declared 42 to 44) and two `_PRODUCER_FILES` rows; `emit` with the member literal. | section 4 (4f) | the Architect |
| R52 | **Revision 2i.** H5's offer gate in S0's shape: outer condition (enabled, no plan mode, no confinement, a registry, both runtime halves), the positive Captain-conversation provenance, the thread check at offer and the permission check; `listen_to_sound` is block-only (`_BLOCK_ONLY_TOOL_IDS`), so a `crew_grant_tool` grant never adds it. | section 5 (5b) | D-H5-2 |
| R53 | **Revision 2i.** `in_conversation_thread` moves into `probos/tools/conversation_scope.py` (S0's module re-exports it); the hearing tool and the 5b block import it from there and import no S0 module; invoke step 3 re-checks provenance and the thread exactly as S0's `_play` does. | sections 5 (5b), 8 | D-H5-1 |
| R54 | **Revision 2i.** H5's smaller cites and rules: `_append_offer_note(definition, note, *, warning)`, the `keep_full` condition, `_wire_hearing` after `_wire_music(runtime=runtime, config=config)`, `music_host` read with `getattr` (absent when music is off), `MusicHostClient` 24 to 25 methods (about 472 lines), the H5 exit list. | sections 5, 8 | the Architect |
| R55 | **Revision 2i.** H6: the licence entry in the shape of S0's "Music host" entry, and three reference rows in the file's own columns; the list of tests that change in H4 and H5 widens (section 12). | sections 6, 12 | the Architect |

**Revision 2g (2026-11-30 ~07:10 MST; the Architect's triage of the H3b stop, `arch-h3b-answer.txt`, session `0449b3cb-e7a6-4d73-aac4-d5b768cee6f1`; applied by the HXI-lane orchestrator; the wording of the split, start and short-note rules, the constant's rationale and the section 11 corrections is the Architect's; the labels D-H3b-1 to D-H3b-6 and rows R41 to R46 are the orchestrator's).** `Design: holds`: the defects were in revision 2f's section 9 text and one calibration constant, not in D-H3-2's design or the Builder's work. A split on a note's dying last frame left a one-frame stub whose start window used up the onset and pushed the next note's `lo` past it (six late Twinkle starts, +63 to +102 ms, and the slur at +103 ms); a lead-in noise onset timed a start at -149 ms; an energy start timed by the frame could sit a hop before its confirming onset (-32 ms); the second F#4 re-bow rises 0.9 dB, under 2.0 dB (Twinkle gave 13 notes). **One premise of the Builder's was wrong:** the 0.7 dB onset it counted as spurious is the real legato G4 to F#4 attack; the highest spurious rise verified is 0.4 dB (a steady SWAM tone, H3), so one threshold separates the measured material, between 0.4 and 0.9 dB. The combination is **predicted, not measured**; H3b-2 measures it. Evidence: `h3b-variants.txt` (VA: the survival fix alone removes all six late starts; VD and VE: the onset rules pass G-H2 10 of 10), `h3b-twinkle-diagnosis.txt`, `h3b-seq-diagnosis.txt`.

**Revision 2h (2026-11-30 ~09:15 MST; the Architect's triage of the H3b-2 stop, `arch-h3b2-answer.txt`, and his decision on the follow-up, `arch-h3b2-followup-answer.txt`, `claude-architect` session `67c1de71-aca0-49db-9811-178d4841f771`, `Design: holds` twice; applied by the HXI-lane orchestrator; the wording of the survival test, the slack, the tests, the mutation rows and FS19 is the Architect's).** The H3b-2 Builder built revision 2g and stopped on the Twinkle's stop rule: the 7th note, the legato B4 to A4 change, started +62.7 ms late and frame-timed; every other stop rule held on the cached replies. **Two defects, both in the text, neither in the Builder's work.** (1) **D-H3b-1, revision 2h:** 2g's survival test followed only the gap rule. On the SWAM Twinkle, note 7 (legato B4 to A4 with a two-frame dropout) split at frame 410 on the A4's onset (a 2.1 dB rise as the level returned), and the pitch rule closed the new note at frame 411: a two-frame stub that merged into the B4 with its onset still used, so the A4 was timed by its first stable frame, +62.7 ms. The survival test now follows the pitch rule through the scan's own step (`_extend`, the same running median). Merged stubs still keep their onsets (a release-on-merge rule was rejected: it widens the merge semantics for no measured gain). A later energy split is not followed (it would be circular) and its residue is disclosed in section 9. (2) **D-H3b-2, revision 2h:** the worker rounds each onset, a frame time, to 1e-4 s (`TIME_DIGITS = 4`, `scripts/hearing_worker.py:83`), and the start window's `hi`, its `(prev_last - ONSET_REACH_HOPS) * hop` term and `confirming`'s reach are whole hops from a frame, so an onset sits on them by construction; with a 1e-9 slack their membership was decided by the 5th decimal's rounding direction. Note 7's onset (frame 410 = 4.760090703 s, reported 4.7601; `lo` = (411 - 1) * hop) was inside only because it rounded up. **The orchestrator's replay of every cached reply under four renderings of the same onsets (as reported, exact, floor and ceil to 4 decimals; `runs\h3b2_orch_robust.py`, `h3b2_orch_slack.py`) found 6 of 19 replies change; under the exact times the Twinkle failed its stop rule (worst 92.9 ms, 9 of 13 within 25 ms) and the 60 s render matched 54.** Every window and reach comparison now uses `ONSET_TIME_SLACK_S` with inclusive edges, and the replay gives identical results under all four renderings that pass (Twinkle worst 16.3 ms, 13 of 13 within 25 ms; the 60 s render matches 63). The low edge was the one exclusive edge; `ONSET_REACH_HOPS` means "within one hop" at every use. **Where the slack applies:** a comparison needs `ONSET_TIME_SLACK_S` exactly when one side is a reported time (an onset, or a `start_s` taken from one) and the result is discrete (a membership or a branch); `_EPS` stays wherever both sides come from frames, `hop` and constants. So: the window's `lo` terms, `hi` and its bisects, and `confirming`'s reach take the slack; the `round(t / hop)` windows (`_after`, `_rise_db`), the `ceil(X / hop - _EPS)` window lengths, the rise test (dB), the short-note rule, the phrase gap and `_end_s`'s `min` do not. The Builder greps `bisect`, `_EPS`, `* hop`, `/ hop`, `start_s` and every `<` or `>` involving `self._times`. **The 1e-9 slack in the `hi` bullet of the start rule is superseded by `ONSET_TIME_SLACK_S`** (the orchestrator's one consistency edit). **FS19 (follow-up, revised):** the start window's `(prev_last - ONSET_REACH_HOPS) * hop` term meets a legato change's attack. On the SWAM Twinkle, note 7's onset is at the old note's second-to-last stable frame, exactly on the (now inclusive) edge; one frame earlier would fall outside and the new note would be frame-timed. Measure where real legato attacks fall against the old note's last stable frame in the Captain's live check before changing the term. The rounding artefact is fixed by `ONSET_TIME_SLACK_S` (D-H3b-2) and is not part of this follow-up. **The stop rules and the Twinkle bound are unchanged; nothing is relaxed.** Evidence: `runs\h3b2-twinkle7.txt`, `h3b2-orch-var-*.txt`, `h3b2-orch-boundary.txt`, `h3b2-orch-robust-*.txt`, `h3b2-orch-slack.txt`.

**Revision 2i (2026-11-30 ~09:55 MST; the Architect's cite check of H4 to H6 against the merged S0, `arch-h4cites-request.md` and `arch-h4cites-answer.txt`, `claude-architect` session `ed783128-e718-4031-9e94-21788b3b3c64`, `Design: holds`; applied by the HXI-lane orchestrator; the replacement text is the Architect's).** S0 merged (`46b1b1eb`) and this tree is merged with it (`60051d99`). S0's merged code takes H4 to H6 with additive changes only (`runtime.music_host` and `_job_lock` at `host_client.py:435`; `in_conversation_thread` public at `synth_phrase_tool.py:104-118`; the offer block at `agentic_dispatch.py:3314-3369` is a template H5 can copy; none of the D-decisions is contradicted). The defects were in the contract text, of three kinds: **stale cites** (corrected in place); **count pins H4 did not list** (it named two; the merged tree has about nine more: the two AD-1346 censuses, the three `test_ad1195_*` event-count files, the config-profiles census, the config reference and the facade baseline); and **gaps in the H5 offer gate** (S0 hardened its gate with `_BLOCK_ONLY_TOOL_IDS`, the positive Captain-conversation marker and an invoke-time provenance check; H5's text had none of them). **Decisions (all in the envelope):** **D-H5-1** move `in_conversation_thread` into `tools/conversation_scope.py` with S0's module re-exporting it, so the hearing tool stays free of S0's modules (the rejected alternative couples the two faculties; the draft's `agent_in_chat_thread` name is now S0's own `in_conversation_thread`); **D-H5-2** the hearing tool is block-only and re-checks provenance when invoked, the same gate S0 shipped; **D-H4-1** `HearingConfig` copies `MusicConfig`'s validator rules and drops `.exe` from `python_path`. **The numbers the Builders' stop rules compare against (measured at `60051d99`; after H4 or H5):** facade names / owned / incidental / own_models / fields 312 / 299 / 13 / 230 / 1894 to 313 / 300 / 13 / 231 / 1900; facade baseline names / models and canonical leaves 312 / 231 and 1897 to 313 / 232 and about 1901; AD-1185 reachable / default_false / never_armed 448 / 227 / 142 to 449 / 228 / 143; `len(EventType)`, routed, DURABLE, declared 390, 30, 38, 42 to 392, 32, 40, 44; effect census System / total 21 / 41 to 22 / 42; file-write census files / System 74 / 69 to 75 / 70; srp-size 92 to 92 (no new row; `MusicHostClient` 25 methods, about 472 lines). `_KNOWN_LAUNCH_FLOOR = 39` is only a floor; nothing in `scripts/` is scanned (`test_bf892_spawn_env_guard.py:481`); H5's tool and H4's control write no files. **The H4 census gap (item 3 of the request):** H4's text named no census update; the launch has three pins (the BF-892 row, the effect-census fixture and its counts) and the stderr file one more (the file-write fixture and its counts); section 4 (4b) now says so with the exact rows.

**Settled after revision 2f was drafted** (the drafting found it; the decisions did not name it): the pinned `bandwidth` sentence (section 8) said "onsets to about 25 ms", and its stop rule ("If G-H1, G-H2 or G-H4 measures worse than the figures it states") would have fired on a 40-ms bowed start that G-H4 now passes. **The orchestrator adopted the Architect's recommended wording on 2026-11-30 (00:03 MST): "onsets to about 25 ms on a struck or re-bowed note and up to about 60 ms on a bowed one"**; H5 pins that sentence, so the stop rule and G-H4's figure agree.

**S2 and HXI:** S2's prompt is amended separately (its rhythm figures use `timed_by`: frame-timed notes are left out of the onset error or given a 110-ms window; its onset tolerance allows 60 ms on a bowed attack). The HXI prompts do not change.

---

## 1. Problem (premises, each verified in section 23)

| # | Premise | Evidence |
|---|---|---|
| P1 | Nothing in ProbOS hears sound other than speech, and nothing imports a pitch tracker. | Absence: `rg -i "librosa\|pyin\|aubio\|\bhearing\b" src/probos` finds only prose uses of "hearing" (section 23). |
| P2 | **The speech path is entirely browser-side.** `voiceActivity.ts` opens the browser's **default** microphone (`getUserMedia` with echo cancellation, noise suppression and AGC, **no `deviceId`**), resamples to 16 kHz, runs Silero VAD, and the in-browser Whisper worker transcribes. The runtime does no transcription. | `ui/src/audio/voiceActivity.ts:251-257`, `:268`; `ui/src/audio/transformersWorker.ts:56-75`; `src/probos/voice/_substrate.py:54-74` ("The runtime side does no transcription"). Absence: `def transcribe` exists only in `_substrate.py:35,72`. |
| P3 | **So ProbOS's server cannot choose or check which device the speech path opens.** The Captain's browser or Windows setting chooses it. | P2. |
| P4 | The speech capture worklet forwards **channel 0 only** of what the browser gives it. | `ui/src/audio/pcmCaptureWorklet.js:28-32` (`inputs[0][0]`). |
| P5 | Whisper's special-token markers (`[MUSIC]`, `(silence)`) and symbol-only output are already dropped. Fluent hallucinations (for example "Thank you.") are not. | `transformersWorker.ts:56-75` (BF-309, BF-315: a transcript must contain a letter or digit, and a lone bracketed tag is dropped). |
| P6 | **No server-side signal says when the browser is playing TTS.** | Absence: `rg -i "tts_playback\|is_speaking\|playback_started\|speech_playing" src/probos` finds nothing. The browser knows (`ui/src/audio/voice.ts:980`, `stopSpeaking`). |
| P7 | **The Captain's input routing.** Violin: interface input 3, which is **device channel 1 of 2** of the WASAPI input endpoint `Analog (3+4) (RME Babyface Pro)`, at 44.1 kHz by default. Speech: `Microphone (Logitech BRIO)`, a separate USB device at 48 kHz. Monitoring: headphones on outputs 3/4, which also carry Ezri's spoken voice (the browser's output set to `Analog (3+4)`, shared mode). **A5 is approved:** read input 3 for 10 s while he plays, numbers only, nothing recorded. | #1935 comments 7259393058, 7259399557, 7261028188; `spike-a1-devices.txt:64` (WASAPI `Analog (3+4)` in=2, 44100 Hz), `:65` (WASAPI BRIO in=2, 48000 Hz); the spike report. |
| P8 | **S0's music host cannot carry hearing without changing the expressive faculty.** `decode_reply` keeps only the fields it knows, `encode_request` refuses any op outside `OPS`, and `run_contract` requires the reserved ops `render` and `analyse` to answer `unknown_op`. The worker runs one job at a time and its hello waits for SWAM's 21-s warm-up. | `speech-ad1378:src/probos/music/protocol.py:21`, `:57-64`, `:313-337`, `:401-408`; `scripts/musichost_worker.py:688-692`, `:739-747`; S0 contract D21. |
| P9 | **`MusicHostClient` has no public way to say a phrase is playing.** Its job lock is private. | `speech-ad1378:src/probos/music/host_client.py:435` (`self._job_lock`); the public surface is `closed`, `describe`, `play`, `probe`, `health`, `exchange`, `close` (`:437-536`). |
| P10 | The Captain-order route pattern exists, and so does the sensory-route pattern. Agent tools cannot reach loopback. | `routers/agent_stop.py:52-59` (Captain order: 503, then 403 without a token); `routers/perception.py:692` (camera binding under `require_crew_scope` only); `agent_stop.py:11-12` (`security/url_guard.py` refuses loopback to agent tools). |
| P11 | The operator-tool pattern and its helpers exist. | `audio/tts/piper_backend.py:62` (`anchor_install_path`), `:70` (`resolve_executable_path`); `execution/command_env.py:134` (`trusted_command_env`); `THIRD_PARTY_LICENSES.md:178-183` (Kokoro entry) at `a787a618`. |
| P12 | **The licence policy.** Permissive and weak-copyleft (unmodified) dependencies are allowed; GPL only in a separate operator-installed process; AGPL case by case; paid licences rejected. | `THIRD_PARTY_LICENSES.md:62-73` at `a787a618`. |
| P13 | numpy is a ProbOS core dependency; scipy, numba and librosa are not. | `pyproject.toml:86` (`numpy>=2.0`). |
| P14 | **librosa's pYIN snaps its output to a pitch-bin grid** (10 bins per semitone by default, so ±5 cents), refines candidates by parabolic interpolation only before binning, and requires `sr / fmin < frame_length - 1`. Its Viterbi decoding grows with the square of the bin count. | librosa `core/pitch.py` (`f0 = freqs[states % n_pitch_bins]`, `n_bins_per_semitone = ceil(1/resolution)`, `__check_yin_params`); Torbi benchmark (librosa Viterbi, 1,440 states: 208 timesteps/s on 1 CPU). Section 16. |
| P15 | **A per-agent sensory setting the Captain sets from the HXI already persists in the crew profile.** `PerceptionProfile` holds `camera_device_id` (AD-742c) and `bound_sources` (AD-746) for each agent; the routes write it under `require_crew_scope`; `crew_profiles.db` is loaded whole when the runtime is built and is in no `probos reset` tier. | `crew_profile.py:329-389`, `:438`, `:521`, `:558-559`, `:570-600`, `:624-628`, `:642-652`; `routers/perception.py:692-732`, `:805-807`; `runtime.py:793-795`; `__main__.py:2737-2773`. |
| P16 | **A new `EventType` member must be declared** in `event_persistence.DECLARATIONS`, or `probos.events` refuses to import. | `event_persistence.py:1-13`, `:47`, `:483-497`. |
| P17 | **An event emitted from a worker thread loses its coroutine listeners**, including the HXI's live refresh. | `runtime.py:2062-2077` (AD-1274). |
| P18 | **The offered tool definition can carry a per-run, service-written state sentence.** AD-1163 appends one to the browser's description and keeps it out of manifest deferral. | `cognitive/agentic_dispatch.py:755-806`, `:3766-3774`, `:3779-3783`. |

## 2. Overview

**The faculty: hearing non-speech sound, `probos.audio.hearing`** (beside `audio/tts` and `audio/expressive`). It turns one listening window of one input channel into **numbers**: a frame track (pitch, voicing, level), onsets, and from them notes and phrases. It knows no instrument. The instrument input is the operator's **hearing profile** (`tools/hearing/hearing.json`).

1. **The worker, one-shot.** `scripts/hearing_worker.py` runs once per listen, from the operator venv `tools/hearing/venv` (librosa, sounddevice, numpy; it cannot import `probos`). It reads one request line, opens the profile's input, keeps device channel 1 only, ends the window when the phrase ends or `max_s` passes, **closes the device**, analyses in memory (pYIN for voicing and the pitch track, YIN to refine each frame below the bin grid, onset detection, frame RMS), prints one reply line of numbers, and exits. Its memory is the only place the audio ever exists.
2. **`HearingListener`** (`listener.py`) runs the worker: spawn, request, the `listening` and `captured` lines, the reply, a deadline, kill on cancel, mute or shutdown.
3. **`HearingControl`** (`control.py`) owns the hearing state of each crew member: the Captain's mute (read from and written to her `PerceptionProfile`) and the listen in flight. It emits every hearing event. It is the single owner of that state.
4. **Pure, stdlib-only analysis on the ProbOS side:** `features.py` segments the frame track into notes and phrases; `compare.py` lines a heard phrase up with note events and measures the errors (S2's input; built now, used by S2).
5. **The tool `listen_to_sound`** (`tools/hearing_tool.py`), offered only to an agent type on `hearing.crew_allowlist` (empty by default) and only on a root conversational run. It is offered whether or not hearing is muted, so she is always told the state; while muted it reads nothing and says so.
6. **The Captain's routes** (`routers/hearing.py`) report the state and mute or unmute one crew member. **The HXI's mute control, state and indicator are the HXI lane's slice, S1-H** (section 14), which this contract specifies as an interface.

**Two switches, two owners.** `hearing.enabled` and `hearing.crew_allowlist` in `config/system.yaml` stay the **admin switch, off by default**: nothing changes for any agent until the Captain enables hearing for one (Ezri first), as he does for S0's note-event tool. For an enabled, allowlisted crew member there is no opening step: hearing is **on** until he mutes it, and a mute holds until he unmutes it. "On" means she may listen when she calls the tool; **the input is opened only during a `listen_to_sound` call** (D3), never between calls.

**Rejected heavier designs (one line each):**
- *Hearing inside the music host worker* (option a): it would change S0's codec, `OPS` and contract checks (P8), so the expressive faculty would carry hearing. Listening would also wait for SWAM's 21-s warm-up, and a hearing fault would restart the instrument.
- *In-process analysis* (option c): it would add numba, llvmlite, scipy, scikit-learn and soxr to `pyproject.toml` and an audio callback to the vessel process (P13). No precedent: Kokoro and the music host sit outside.
- *A persistent supervised hearing worker:* it would duplicate about 500 lines of `MusicHostClient`'s supervision, or refactor S0's client, and it would keep a capture device open between listens. A one-shot process costs about 1 to 3 s per listen (`MEASURE`) and closes the device by construction.
- *Push into perception* (hearing as an always-on sense): the Captain allows listening by default, but a lesson needs one listen per phrase, not a stream. Push would keep the input open between phrases and need event-driven activation.
- *A new store for the mute* (the AD-1343 pattern, `agent_stops.db`): a store declaration, a `ConnectionFactory` opener and a startup step for one boolean per agent, when the crew profile already holds per-agent perception settings (D10).
- *A general audio event bus, feature registry or second consumer:* the scope guard (#1935 comment 7259502461).
- *Timbre, vibrato-rate or chord features:* not needed for S1 or S2. The page says they are not heard.
- *Storing audio in S1:* recordings and their management are S2 (D9).

## 3. Licences and the tracker choice (checked 2026-11-29)

| Rank | Pitch tracker | Licence (evidence) | Decision |
|---|---|---|---|
| **1 (chosen)** | **librosa 1.0.1** `librosa.pyin` for voicing and the pitch track, `librosa.yin` for sub-bin refinement, `librosa.onset.onset_detect` | **ISC** (PyPI metadata, released 2026-11-12, `requires_python >= 3.12`) | Mature, documented, permissive. Its dependencies (below) are permissive or LGPL-unmodified. It runs operator-side anyway, so the policy is met twice over. |
| 2 (fallback, not built) | libf0 (groupmm) pYIN | MIT per the package listing; the GitHub metadata says "other", and its LICENSE file was not readable (404) | Considered, deferred. Use only if librosa fails G-H1 to G-H4, after the licence file is read. |
| rejected | aubio | GPL-3.0 | Has YIN but no pYIN, and its Windows wheels are uncertain. GPL would be allowed out of process, but it is not needed. |
| rejected | Essentia `PitchYinProbabilistic` | AGPL-3.0 | AGPL is the Captain's case-by-case call, and nothing needs it. |
| rejected | The original pYIN Vamp plug-in (Mauch) | GPL-2.0-or-later | Needs a Vamp host process. |
| rejected | CREPE, torchcrepe, PENN | MIT | Neural, PyTorch-sized, no pYIN. Considered for later timbre work; deferred. |

**The venv** (`tools/hearing/venv`, Python 3.12, installed by `scripts/hearing-fetch.ps1`, pinned): `librosa==1.0.1` and what it requires (`numba` 0.68.1, which needs `numpy < 2.6`; `llvmlite`; `scipy`; `scikit-learn`; `joblib`; `decorator`; `soundfile`; `soxr`; `pooch`; `lazy_loader`; `msgpack`), `sounddevice==0.5.6`, `numpy==2.5.5`. The installer resolves once and **writes the resolved pins to `tools/hearing/pins.txt`** for the hand-back; H3 pastes them, and the `THIRD_PARTY_LICENSES.md` entry lists them. **Measured by H3 (revision 2f, R27): 27 pinned packages**, a venv of 335.2 MB in 6,158 files.

**License posture** (the entry H6 writes, in the Kokoro entry's shape at `:178-183`):
- librosa ISC; numba BSD-2-Clause; llvmlite BSD-2-Clause (bundles LLVM, Apache-2.0 with LLVM exception); scipy, scikit-learn, joblib, pooch, lazy_loader BSD-3-Clause; decorator BSD-2-Clause; msgpack Apache-2.0; sounddevice MIT with PortAudio MIT-style; numpy BSD-3-Clause with its listed parts.
- **soundfile** BSD-3-Clause, bundling **libsndfile (LGPL-2.1-or-later)**; **soxr (python-soxr) LGPL-2.1-or-later**, bundling a patched libsoxr (LGPL-2.1-or-later) and PFFFT (BSD-like). Both are installed unmodified, as the policy allows for weak copyleft (`:70`). S1 never calls soxr (no resampling, D6); it is present because librosa requires it.
- **The rest of the 27, read from each package's `METADATA` by H3 (R27):** **certifi MPL-2.0** (weak copyleft, installed unmodified, as the policy allows); requests Apache-2.0; urllib3 MIT; idna BSD-3-Clause; charset-normalizer MIT; packaging Apache-2.0 OR BSD-2-Clause; platformdirs MIT; cffi MIT-0; pycparser BSD-3-Clause; cloudpickle BSD-3-Clause; narwhals MIT; threadpoolctl BSD-3-Clause; typing-extensions PSF-2.0. soundfile's bundled libsndfile is LGPL although its `METADATA` does not name it. **H6 lists every one of them** in the `THIRD_PARTY_LICENSES.md` entry, with `pins.txt`'s versions.
- Used by: `scripts/hearing_worker.py`, a ProbOS-authored worker running in a separate process. Installation: **not** in `pyproject.toml`. The worker imports only the standard library at module level; librosa, numpy, sounddevice and soundfile are imported only inside its loaders. No module under `src/probos` imports any of them (a test enforces this). The boundary carries one request line in and numbers out.

## 4. What the faculty perceives (honest bandwidth; `docs/architecture/hearing.md`, H6)

| Number | Meaning | Error (how known) |
|---|---|---|
| `pitch_hz`, `note`, `midi`, `cents` | The note's fundamental: the median of its refined frame pitches, excluding the first 50 ms and the last 30 ms. Named against **equal temperament with A4 = 440 Hz**. `cents` is how far it lies from the nearest named note (sharp is positive). | **±2 cents** on a steady harmonic tone (G-H1, synthetic); **±5 cents** on SWAM's bowed tone (G-H4). Reported to the nearest cent. If he tunes to A = 442 Hz, every A reads about +8 cents; that is a fact about the tuning, not an error. |
| `pitch_spread_cents` | The interquartile range of the note's refined frame pitches: how steady the pitch was. | It is not a vibrato rate or width, and the faculty does not claim one. |
| `start_s`, `dur_s` | When the note starts and how long it sounds, in seconds from the start of capture. | One hop is 11.6 ms at 44.1 kHz. **±25 ms** for a struck or re-attacked synthetic note (G-H2). **On SWAM's bowed attacks typically within 25 ms, up to 60 ms** (G-H4: at least 10 of 13 within ±25 ms, all within ±60 ms). **A slurred change of note:** with a detected onset it is timed by that onset (about -13 ms on the SWAM legato pair); with none it is timed by its first stable frame and lags by up to about 110 ms (measured +103 ms); `timed_by` says which (revision 2f, D-H3-3). A note ends where the next one starts, or one hop after its last stable frame; notes never overlap. |
| `onset` | What started the note: `energy` (a detected attack, confirmed by an RMS rise), `pitch` (a change of note under one bow) or `voicing` (sound after silence). It does not say what timed the note. | |
| `timed_by` | What the note's `start_s` comes from: `onset` (a detected onset, up to `START_REACH_S` = 0.15 s before its first stable frame) or `frame` (its first stable frame; no onset in reach). Revision 2f. | A `frame`-timed note may lag its real start by up to about 110 ms (SWAM: voicing confirms about 100 ms after the attack). |
| `level_dbfs`, `peak_dbfs`, `noise_floor_dbfs` | Signal level at the interface input in dBFS: the note's median frame RMS, the window's largest absolute sample, and the 10th percentile of the window's frame RMS levels (-200 for an empty window). A full-scale sine has an RMS of -3 dBFS. | About ±0.5 dB. It depends on his gain knob, so it compares notes within one listening sitting only. It is not loudness, bow pressure or a dynamic marking. |
| `gate_dbfs` | The gate the worker applied to this capture (the profile's `gate.sound_dbfs`), which also decides which frames count as stable (section 9). | Exact, to 0.1 dB. |
| phrases | Groups of notes separated by at least `phrase_gap_s` (1.5 s) without a stable frame. | |
| `clipped`, `overflows` | Whether any sample reached 0.999 of full scale or more (about -0.01 dBFS: at full scale, not near it), and how many capture blocks overflowed. | Counted, not estimated. |
| `refined_fraction` (in `measured_with` and the reply's `analysis`) | The share of voiced frames whose pitch took YIN's estimate (D2); 0.0 when no frame is voiced. | Counted. |

**It does not perceive:** timbre or tone quality, bow noise, rosin, vibrato rate or width, chords and double stops (it tracks one pitch; a double stop gives one of them or noise), any channel but device channel 1 of the profile's input, room sound, and anything on the speech microphone. **It hears whatever reaches that channel:** if his voice or her instrument leaked into the pickup, they would appear as notes. G-H7 measures that this does not happen in his setup.

**What it keeps:** nothing (D9). **Credit:** the measuring is the faculty's; what she makes of it is hers.

## 5. Decisions

| # | Decision | Reason |
|---|---|---|
| D1 | **Capture and analysis run in a second operator worker, one-shot per listen** (`scripts/hearing_worker.py`, `tools/hearing/venv`). Ranked: (b) this; (a) the music host, rejected; (c) in-process, rejected (section 2). | P8 rules out (a) without changing the expressive faculty; P13 rules out (c). A one-shot process opens the input only while listening and needs no supervisor. |
| D2 | **librosa 1.0.1 pYIN, refined by YIN** (section 3). Per frame: if pYIN says voiced and the YIN estimate lies within **±50 cents** of pYIN's, the frame's pitch is YIN's; otherwise it is pYIN's bin value. The reply counts the refined fraction. `resolution` stays 0.1. | P14: pYIN alone gives ±5 cents of quantisation, and a finer `resolution` costs O(bins²) in Viterbi. YIN's parabolic estimate is sub-cent on a steady tone, and pYIN guards it against octave errors. |
| D3 | **Ezri pulls:** the tool `listen_to_sound`, effect tier `critical` by omission (serial), per-crew allowlist, root conversational runs only, withheld from plan mode, confinement and child runs (the S0 block's conditions). It refuses `muted` while the Captain has muted her hearing. | Auditable (each listen is a traced tool call), private (the input opens only when she asks, and never while muted), and phrase-by-phrase lessons need nothing more. Push is rejected (section 2). |
| D4 | **Module layout:** general and in-process: `audio/hearing/{__init__,protocol,features,compare,listener,control}.py`. Operator-side: `scripts/hearing_worker.py` (capture and pYIN), `scripts/hearing-fetch.ps1`, `scripts/hearing_smoke.py`. Glue: `tools/hearing_tool.py`, `routers/hearing.py`, `HearingConfig`, wiring. **`probos.audio.hearing` imports nothing from `probos.audio.expressive`, `probos.skills`, `probos.voice`, `probos.routers`, `probos.threads` or `probos.cognitive`** (AST test). `control.py` reaches the crew profile only through an injected store (a `Protocol` with `get` and `update`); it does not import `probos.crew_profile` at run time. | The Captain's two layers (#1935 comment 7259502461); the seams decision named this package. |
| D5 | **Comparison data** (`compare.py`, pure): `compare_attempt(model: HeardPhrase, attempt: Sequence[NoteRef], *, onset_window_s=0.25) -> Comparison`. `NoteRef` is a structural protocol (`pitch: int`, `start_s: float`, `dur_s: float`), which S0's `Note` satisfies without an import. Errors are **attempt minus model**: `cents_error`, `onset_error_ms` (after aligning the first matched onsets), `dur_ratio`. Unmatched model notes are `missed`; unmatched attempt notes are `extra`. `Comparison.as_record() -> dict` is what S2 writes into the take record's `measured` key. **S2 fills `measured`, not S1** (S0 section 9 said S1; S1 has no take to measure). | S2's lesson loop needs exactly this (#1935 decision 2). Built now because it is pure and small; it is the first thing to move to S2 if S1 runs short. |
| D6 | **Devices.** The profile names one capture endpoint by exact name **among devices with input channels** (a WASAPI output endpoint has the same name: S0 D23). The worker opens **every input channel the endpoint has** (2 here), and the callback keeps column `channel - 1` only; it never mixes and never asks the driver for fewer channels (shared-mode WASAPI may downmix). Shared mode by default (`exclusive: false`): capture latency does not matter offline, and shared mode coexists with the browser and TotalMix; `exclusive: true` is allowed on WASAPI only (on any other host API it is `unsupported`; a non-WASAPI shared open passes no extra settings), with **no silent fallback** (S0 D23's rule). `host_api` matches case-insensitively as a substring of the host API's name (`wasapi` matches `Windows WASAPI`); **two or more input endpoints that match the name and the host API are refused `device_unavailable`**, so a loose `host_api` such as `windows` can never pick one of several same-name endpoints (revision 2a, H2 readings #4 and #6). The rate is the device's default unless the profile names one (44.1 kHz here); **analysis runs at the capture rate, with no resampling**: `frame_length` 4096 above 32 kHz, otherwise 2048, and `hop = frame_length // 8` (11.6 ms at 44.1 kHz). | P7. pYIN's check needs `sr / fmin < frame_length - 1`: at 44.1 kHz and 4096 that is any `fmin` above 10.8 Hz. |
| D7 | **Busy, absent and lost devices degrade:** not found, ambiguous, or without the profile's `channel` → `device_unavailable` naming it; open refused → `device_busy`, **except PortAudio's invalid sample rate (-9997) or unsupported sample format (-9994), which are `unsupported` naming the rate** (a shared-mode WASAPI input runs only at the mix rate: telling her "another program is holding it" would be false; revision 2a, #8); a clip file missing → `device_unavailable`, unreadable → `unsupported`; stream error mid-capture → `device_lost` and **the partial capture is discarded**; worker missing or unstartable → `host_unavailable`. Each is a plain sentence to the agent and a WARNING log; the vessel keeps running. | Log-and-degrade, as S0. |
| D8 | **Latency budget** (call and response, not real time): spawn to `listening` ≤ 1.5 s; the phrase; `phrase_gap_s` 1.5 s; analysis ≤ 3 s plus 0.25 s per captured second, including librosa's import (`MEASURE`, G-H3). Deadline = `max_s + ANALYSIS_MARGIN_S`, with **`ANALYSIS_MARGIN_S = 30.0`** (revision 2f, D-H3-4; was 45.0 to start). **Basis** (H3's G-H3; formula 60 × per-second cost + import time + spawn, × 1.5, rounded up to 5 s): quiet 10 s, loaded 20 s, a cold numba cache 25 s; plus 5 s for the device open, which no one has measured yet. **"Import time" means `import librosa` plus touching `pyin`, `yin`, `feature.rms` and `onset.onset_detect`** (librosa loads lazily: the bare import is 0.02 s). **Retake (H4):** G-H3 on the real WASAPI endpoint, spawn to `listening` with the device open and a 60-s capture, one run each quiet, loaded and with a cold cache; the new value is the larger of the formula on the loaded figures and the cold-cache total plus the device open, rounded up to 5 s and never below 20. **A result above 45 s is stop-and-report.** If G-H3 measures worse than 0.5 s per second, stop and report. | BF-932's 19-41 s turn latency dwarfs it. |
| D9 | **Retention: S1 keeps no audio.** The capture buffer is the worker's own memory, bounded at `max_s × rate` float32 samples of one channel (60 s at 48 kHz is 11.5 MB) and freed when the process exits. The wire carries no samples (the decoder keeps only the known numeric fields, and the line is capped at 1 MiB). No take record, no file, no episode of audio. The only audio file S1 can write is `hearing_smoke.py --capture-clip`, run by the Captain himself, to `tools/hearing/clips/` (gitignored), never read by the vessel (`CAPTAIN-ANSWER` Q2). Storage under the vessel's data directory, list, play and delete are **S2**, which adds an optional `record_to` to the listen request **for lessons only** (S2 D6; R10). | The Captain's retention answer (#1935 comment 7259414669) applies from the first recording, which is S2. |
| D10 | **Privacy: on by default, the Captain's mute** (replaces revision 1's sessions; table 5a). For an enabled, allowlisted crew member hearing is on until he mutes it. The mute is **per crew member**, stored as `PerceptionProfile.hearing_muted` and `hearing_mute_changed_at` in `crew_profiles.db`, so it holds across a restart and a reset until he unmutes it. A mute **kills a listen in flight and discards what it captured**, at any point from `begin_listen` until the result is built: during the capture, during the analysis after `captured`, or after the reply arrived (R11). An unmute before the result does not bring the numbers back. The routes sit under `require_crew_scope`, as the camera binding does (P10, P15). | The Captain's answer 3 (comment 7261028188). Table 5a gives the reasons. |
| D11 | **The indicator.** `HearingControl` emits `hearing_mute_changed` and `hearing_listening_changed` (Section 0). `listening: true` is emitted when the **worker** prints its `listening` line (the stream is open), and `listening: false` when it prints `captured` (the device is closed, before analysis), or when the process ends or is killed without it. `GET /api/hearing/state` returns the same fields (snapshot and live parity). **The HXI's always-visible on/muted state, its mute control and its listening indicator are S1-H** (the HXI lane, section 14); the live check needs them. Until then the indicators are the tool result and, if Windows shows it for a line input, its microphone-in-use icon (checked at A5). | The single emission owner is the service, never the route or the tool. |
| D12 | **The speech-path guarantee, stated as what is enforced and what is not** (section 7). ProbOS enforces its own half: hearing opens only the profile's endpoint and channel; nothing hearing produces enters the thread store, the transcript path or STT; no audio leaves the worker. **It cannot enforce which device the browser's speech path opens** (P2, P3). S1-H adds the HXI's half: refuse to arm speech capture on the hearing input device. The supported setup is the Captain's: separate devices. | Do not claim an enforcement that does not exist. |
| D13 | **Feedback and "pause while she speaks".** Her instrument: the tool refuses `busy` while `runtime.music_host.playing` (a new public property, H5); her own play cannot start during her own listen, since tools in one run are serial. Her TTS: no server-side signal exists (P6). In S1 the capture window lies inside her tool call, so her reply to that turn is spoken after it; an earlier utterance may still be playing in the browser, and headphones plus a direct pickup keep it out (G-H7 measures, now with her voice on the same headphones, P7). **The S2 lesson service owns the pause:** one lock over both her phrases and captures, and the HXI's TTS playback start and end (S1-H publishes them), so a capture pauses while a reply plays. **S2 puts the lock in `probos.audio.floor.AudioFloor`, which both tools hold, lesson or not, and the lesson service drives (S2 D10; R10).** | The fixed constraints of #1935 decision 3; P6. A residual race (the Captain starting her phrase in a second thread during a listen) has no supported actor but him; S2's single owner closes it. |
| D14 | **Tolerance for the first test: ±5 cents against an independent tuner**, plus the right note name. Why 5: about the smallest step a trained listener hears in this register; an open string drifts a few cents under the bow; the tracker's own error is ±2 cents (G-H1); a chromatic tuner is about ±1 cent. Synthetic clips: ±2 cents. SWAM clips: ±5 cents (its tuning and attack, not his signal path). | #1935 "Done when" S1. |
| D15 | **The recorded-clip step uses the real chain.** The profile's `input` is either a device or `{"clip": "<path>"}`. With a clip, the worker reads the WAV as its input (same gate, same analysis), so Ezri reports a clip's pitch through the whole tool path before anything listens live. The profile is read on every listen, so switching it needs no restart. | The "Done when" asks for a recorded clip first, then live. |
| D16 | **Clips.** (a) Synthetic: `hearing_worker.py --selftest` synthesises them in memory (CI-like ground truth). (b) SWAM: rendered once by the Builder from the spike's scratch pedalboard venv, **outside the repo**, into `tools/hearing/clips/` (G-H4). This tests the tracker on a bowed-string waveform, **not his real signal path**. (c) His: `--capture-clip`, recorded by him after A5 (Q2). | The issue's proposal, made honest. |
| D17 | **Ezri is told the state** (the trial-disclosure rule; table 5b). (1) Each run, the offered `listen_to_sound` definition carries a service-written sentence saying whether hearing is on or muted (AD-1163's mechanism, P18). (2) **Every** result carries `"hearing": "on" \| "muted"` (the state when the result is built) and `"input_read": bool` (whether the worker opened the input during this call). (3) A muted refusal is its own status and message, never `nothing_heard`. | #1123 rule 1: "The crew's own situation is never hidden from them", by a "service-written notice". A mute that looked like silence would tell her the Captain had not played. |

### 5a. The mute: shape, home, persistence, authority, scope (D10)

**What exists for comparable operator toggles** (enumerated, section 23):

| Mechanism | Persists across a restart? | Fit |
|---|---|---|
| `AgentStopService` (AD-1343): per-agent Captain orders in `agent_stops.db`, its own store declaration, async start, 403 without a crew-scope token | yes; no reset tier deletes it | Rejected as the home: a new store, declaration and startup step for one boolean (`agent_stop.py:328-367`; `storage_declarations.py:235-257`). Its rules on failure are reused (below). |
| `PerceptionProfile.camera_device_id` (AD-742c) and `bound_sources` (AD-746): per-agent perception settings set from the HXI | yes (`crew_profiles.db`; no reset tier) | **Chosen.** The same category (what one crew member perceives); an existing store, loaded before anything runs; an existing route precedent (`perception.py:692-732`, `:805-807`). |
| `BridgeAlertService._muted` | no (memory) | Rejected: a restart would unmute silently (`bridge_alerts.py:99`, `:170-177`). |
| `DecisionQueue.paused`, `DegradableSubsystem._paused` | no (memory) | Rejected for the same reason (`governance/decision_queue.py:81-90`; `degradation/subsystem.py:64-86`). |
| A config field | yes | Rejected: `config/system.yaml` is the Captain's file and the admin switch, not a runtime control. |

| # | Question | Decision | Reason |
|---|---|---|---|
| 5a-1 | **Shape** | Two fields added to `PerceptionProfile` (`crew_profile.py:350-356`, after `bound_sources`): `hearing_muted: bool = False` and `hearing_mute_changed_at: float = 0.0` (epoch seconds; 0.0 = never changed). `from_dict` **fails closed**: a missing key reads as on (a legacy profile; his default); exactly `True` reads as muted; any other present value reads as muted and logs a WARNING naming the agent. `to_dict` stays `asdict`. | Additive in the existing JSON blob (`crew_profile.py:521`, `:558-559`), so older profiles load unchanged. A hand-edited or corrupt value must never unmute a privacy control. |
| 5a-2 | **Home and persistence** | `crew_profiles.db` through `ProfileStore.update` (`crew_profile.py:624-628`). `ProfileStore` loads every row when the runtime is built (`runtime.py:793-795` → `crew_profile.py:580`, `:591-600`), so **the persisted mute is in memory before `_wire_hearing` runs and before any run is offered the tool**. `HearingControl` keeps no copy: it reads the profile on every call. | P15. No new store, no store declaration, no startup ordering to get right. |
| 5a-3 | **Across a reset** | The mute survives every `probos reset` tier, because `crew_profiles.db` is in none (`__main__.py:2737-2773`). A new crew member commissioned into Ezri's slot inherits the slot's mute. | "A mute holds until he unmutes; it doesn't reset silently." The same rule as a stop (`storage_declarations.py:247`: "a reset never lifts a stop"). Open point for the Captain (section 21). |
| 5a-4 | **Who may change it** | The Captain, through `POST /api/hearing/{agent_id}/mute` and `/unmute` under `require_crew_scope` (`routers/auth.py:31`), as the camera binding is. **No token-or-403 rule** (unlike `_captain_stops`, `agent_stop.py:52-59`). No agent tool reaches loopback (`agent_stop.py:11-12`), and no agent code writes `PerceptionProfile` (absence, section 23). | Reframing check: the 403 rule stops a Captain *order* passing through an open gate. Here the less private state, on, is the default and needs no order. Gating the unmute behind a token would protect nothing the default does not already allow, and a mute must never be refused. No control is weakened; this is a new control. |
| 5a-5 | **Per crew member or global** | Per crew member. | The allowlist is per agent type, the profile is per agent, and the HXI shows the state per crew member. With one enabled crew member, a per-member mute and a global mute are the same. A "mute all" button is a UI loop over the members, deferred until a second crew member gets hearing. |
| 5a-6 | **A failed write** (AD-1343's rules, `agent_stop.py:112-122`, `:141-143`) | **Mute:** applied in memory first (fail closed), the listen in flight killed, then written. If the write fails: ERROR log, the agent stays muted until restart, the event carries `durable: false`, and the route answers 503 `{"code": "mute_not_durable", "applied_until_restart": true}`. **Unmute:** written first; if the write fails, the flag is set back to muted before any await (so no tool can observe the interim), ERROR log, no event, 503 `mute_store_write_failed`. | Fail closed in both directions. `ProfileStore.update` is synchronous, so the set, the write and the restore all happen inside one event-loop step. |
| 5a-7 | **A missing profile** | `HearingControl.muted(agent_id)` reads True (fail closed) and logs one WARNING; the state reports `problem: "profile_missing"`. Unmute answers 404 `profile_not_found`; mute answers 200 with `changed: false`. | A privacy control with no record defaults to closed. |

### 5b. Telling Ezri (D17): the rule and what she is told

**The rule.** The Captain's trial rules (#1123 comment, 2026-10-20), encoded in `tests/trials/catalog.py:100-101` (`"disclosure_at_entry": "required"`, `"awareness": "never_penalised"`), and the Westworld principle (`docs/development/design-principles.md:146-175`). Rule 1: a crew agent receives "an explicit, service-written notice"; "The crew's own situation is never hidden from them." Rule 2: awareness is never a failure condition. For hearing this requires: she is told truthfully, by the service and not by inference, whether her violin input is being given to her; nothing scores her on it.

| Situation | Offer sentence (appended to `DESCRIPTION` on that run) | Result |
|---|---|---|
| On | `HEARING_ON_NOTE`: " Hearing is on: the Captain has not muted it. When you call this tool, his instrument input is read for one phrase; it is read at no other time." | `heard` or `nothing_heard`, `"hearing": "on"`, `"input_read": true` |
| Muted | `HEARING_MUTED_NOTE`: " Hearing is muted: the Captain muted it, and it stays muted until he unmutes it. While it is muted, calling this tool reads nothing and tells you so." | `not_listened` / `muted`, `"hearing": "muted"`, `"input_read": false`, the pinned `muted` message |
| Muted during her listen (capture, analysis, or before the result; R11) | (the sentence of that run said on) | `not_listened` / `muted_while_listening`, `"hearing"`: the state when the result is built (`"muted"`, or `"on"` if he has already unmuted), `"input_read": true`, the pinned message: what was captured was discarded |
| On, input unavailable | " Hearing is on…" | `not_listened` / `device_unavailable`, `device_busy`, `device_lost` or `host_unavailable`, `"hearing": "on"`, `input_read` true only for `device_lost` |

The result is authoritative: a mute after the offer shows in the next result. **Implemented** in `tools/hearing_tool.py` (the notes, `hearing_state_note(muted) -> str`, the fields, the messages) and `cognitive/agentic_dispatch.py` (appending the note at offer, 5b). **Tested** in `test_ad1378_s1_hearing_tool.py` (section 12), including a check of every note and message against `_CAPABILITY_GAP_RE` (`cognitive/decomposer.py:52-59`), as AD-1163 does: wording that reads as a capability gap would push her to report one.

### Section 0: Event Types

Insert after `CREATIVE_SKILL_AFFINITY_QUERIED` (`src/probos/events.py:486`), as a new block:
```python
    # ── Hearing (AD-1378 S1) ───────────────────────────────────────
    HEARING_MUTE_CHANGED = "hearing_mute_changed"  # AD-1378 S1
    HEARING_LISTENING_CHANGED = "hearing_listening_changed"  # AD-1378 S1
```
**Declare both** in `src/probos/event_persistence.py` `DECLARATIONS` (`:47-97`), after `"CONFIG_CHANGED": _DURABLE,` under "Durable state", with the comment `# AD-1378 S1: when the Captain muted hearing, and each time his instrument input was opened`:
```python
    "HEARING_MUTE_CHANGED": _DURABLE,
    "HEARING_LISTENING_CHANGED": _DURABLE,
```
DURABLE because "when was my input read, and when did I mute it?" is a privacy question whose answer should survive a restart; the payloads hold labels and times, never audio. Without the declaration `probos.events` raises `EventPersistenceContractError` at import (P16).
- `hearing_mute_changed`: `{"agent_id", "muted": bool, "changed_at", "durable": bool}`. Emitted only on a real change; a repeated mute emits nothing.
- `hearing_listening_changed`: `{"agent_id", "listen_id", "listening": bool, "input_label", "channel", "started_at", "ended_by": null | "phrase_end" | "max_seconds" | "stop" | "muted" | "shutdown" | "failed"}`. A listen killed before the worker opened the input emits neither event.
Times are ISO-8601 Z. Only `HearingControl` emits them, through `runtime.emit_event` (`runtime.py:2051`), always on the event-loop thread (P17).

## 6. The worker boundary (hearing wire v1)

**Process.** `HearingListener` starts `<hearing.python_path> -I scripts/hearing_worker.py --profile <hearing.profile_path>` per listen, with `env=trusted_command_env()`, stdin and stdout as pipes and stderr to `<tempdir>/stderr.log` (BF-918). Paths are anchored as Kokoro's are (P11). `Popen` and every pipe read run on the listener's own `ThreadPoolExecutor(max_workers=2, thread_name_prefix="probos-hearing")` (BF-280), never the event loop or the voice executor.

**Lines.** One ASCII JSON object per line, at most 1 MiB.
- **Request** (exactly one): `{"v": 1, "id": <32 hex>, "op": "listen", "max_s": 1.0-60.0, "until": "phrase_end" | "window_end", "fmin_hz": number | null, "fmax_hz": number | null}`. `null` means the profile's value; a given value must lie inside the profile's range. All seven keys are required (`null` is allowed only on `fmin_hz` and `fmax_hz`); unknown fields, ops or types are `bad_request`; a blank line is exit 3.
- **Events:** `{"v": 1, "id", "event": "listening", "input_label", "channel", "channels_open", "sample_rate", "exclusive", "source": "device" | "clip", "started_ns"}` once the stream is open (for a clip, once the file is read; `started_ns` is `time.time_ns()`, wall-clock epoch nanoseconds); then `{"v": 1, "id", "event": "captured", "captured_s", "ended_by"}` once the device is closed. **A stream error mid-capture sends `listening`, then the `device_lost` refusal, and no `captured`.**
- **Reply** (last line): `{"v": 1, "id", "ok": true, "engine": "librosa", "engine_version", "analysis": {"method": "pyin+yin", "frame_length", "hop_length", "sample_rate", "fmin_hz", "fmax_hz", "refined_fraction"}, "window": {"captured_s", "ended_by", "waited_s", "noise_floor_dbfs", "peak_dbfs", "clipped", "overflows", "gate_dbfs"}, "frames": {"hop_s", "f0_hz": [number | null], "voiced_p": [number], "rms_dbfs": [number]}, "onsets_s": [number]}`, or `{"v": 1, "id", "ok": false, "error": <code>, "detail": <≤ 300 chars>}`. **`window.gate_dbfs` (R12)** is the `gate.sound_dbfs` this worker run applied to the capture, read from the same profile load as the gate itself; the decoder requires it and refuses a value outside -90 to -10. The window fields are defined in section 4.
- Rounding: `f0_hz` 0.01 Hz, `voiced_p` 0.001, `rms_dbfs` and `gate_dbfs` 0.1 dB (floor -200.0), times 0.0001 s. Arrays are equal in length and at most 8,000 frames (60 s at 48 kHz is 5,625); **more frames is an `unsupported` refusal naming the cap, never a truncation** (reachable only above about 68 kHz with a 60-s window). The decoder requires `|frames.hop_s - hop_length / sample_rate| <= 0.00005` and the faculty uses the **exact** `hop_length / sample_rate` (R13: the rounded `hop_s` would drift by up to 0.19 s over 60 s).
- **Error codes:** `bad_request`, `device_unavailable`, `device_busy`, `device_lost`, `analysis_failed`, `unsupported`.
- **End of stdin during capture** ends the capture (`ended_by: "stop"`) and the worker still analyses and replies (the smoke uses it). **A kill discards everything.** The listener kills, never stops, for a mute, a shutdown, a cancellation or a deadline.
- **The Windows pipe rule (revision 2f, D-H3-1).** *On Windows no thread may block in a read of an inherited pipe while anything else in the process can run. The only blocking read is the request line, read on the main thread before any other thread starts and before any native import.* (Measured by H3 and re-run by the orchestrator: a thread blocked in `os.read(0)` or a raw `ReadFile` on an open pipe stalls the next native import, numpy or scipy, for good; the main thread blocked in `readline` stalls a job thread's import the same way; a thread polling `PeekNamedPipe` does not.) So the watcher that turns end of stdin into `stop` reads through **`stdin_reader(fd) -> Callable[[], bytes]`**, called in `serve` in place of the bare `os.read` (`hearing_worker.py:1456-1457`):
  - **A Windows pipe** (`sys.platform == "win32"` and `GetFileType(get_osfhandle(fd)) == FILE_TYPE_PIPE`): each call loops on `PeekNamedPipe(h, None, 0, None, &avail, None)`. `avail == 0`: sleep **`STDIN_POLL_S = 0.05`** and peek again. `avail > 0`: return `os.read(fd, min(avail, 4096))`, which cannot block. Error 109 (`ERROR_BROKEN_PIPE`): return `b""`, end of input. Any other error: one WARNING with the code, and return `b""`, so the capture ends early (log and degrade).
  - **Anything else** (a file, the console, POSIX): the blocking `os.read(fd, 4096)`, unchanged.
  - `ctypes` and `msvcrt` are standard library. They are imported, and `GetFileType` is called, **after the request line is read and before the watcher starts**, when no read is pending. `peek`, `read` and `sleep` are injected so the helper is tested without a pipe.
  - **The music host** (S0's `musichost_worker.py`) pins the same rule in S0's prompt; porting this reader to it is a follow-up after S0 merges (section 20). The two workers cannot share the helper: each runs with `-I` in a venv without `probos`.
- **Exit codes:** 0 after a reply (a refusal included) or at end of stdin before a request; 2 cannot start (`hearing.json: <key>: <problem>`, or a failed import); 3 an unreadable line; 4 `v != 1`.
- **The analysis preflight (revision 2a, #13).** After the request is parsed and before the input is opened, the worker checks `importlib.util.find_spec(name)` for each of `ANALYSIS_PACKAGES = ("librosa", "numba")`; a missing one is exit 2 (`cannot start: <name> is not installed`) with no `listening` line, so **a missing analysis package never costs the Captain a phrase**. The import itself stays after `captured` (it is slow, and the device is closed first); a package that is present but broken still fails there, which H3's installer self-test catches once. **What the listener does with an exit without a reply** (4b): before `listening` (exit 2 at preflight, at a bad profile or at a capture-package import) → `host_unavailable`, `input_read: false`; after `listening` → `failed` (the tool's `analysis_failed`), `input_read: true`.

**Capture** (inside `load_capture(profile)`; numpy and sounddevice imported there): `sd.InputStream(device=<index>, channels=<the endpoint's max_input_channels>, samplerate=<rate>, dtype="float32", blocksize=1024, extra_settings=sd.WasapiSettings(exclusive=...), callback=...)`. The callback copies column `channel - 1` into a preallocated buffer, computes the block's RMS for the gate, counts `status.input_overflow`, and sets an event when the buffer is full or the gate ends the phrase. The main thread waits for that event, end of stdin, or `max_s`, then closes the stream **before** printing `captured`.

**The gate** (a pure helper, `PhraseGate`, stdlib only, tested): sound begins when block RMS ≥ `gate.sound_dbfs` for `gate.min_sound_s` (0.2 s); with `until: "phrase_end"`, the phrase ends once block RMS stays below `gate.sound_dbfs` for `gate.phrase_gap_s` (1.5 s) after sound began. No sound within `max_s` ends with `ended_by: "max_seconds"`. `waited_s` is where the first unbroken sound run that met `min_sound_s` began (with no sound it equals `captured_s`); a sound run must be unbroken, and the threshold is inclusive (`>=`), as is `segment`'s stable-frame test against the same number.

**Analysis** (inside `load_analysis()`; librosa imported there, after the device is closed): `y` is the captured channel; `f0, voiced, p = librosa.pyin(y, fmin=, fmax=, sr=, frame_length=, hop_length=, center=True, fill_na=np.nan)`; `f0_yin = librosa.yin(y, fmin=, fmax=, sr=, frame_length=, hop_length=, center=True)`; refine per D2 (a pure numpy helper, `refine_pitch`, tested in CI because numpy is a core dependency); `rms = librosa.feature.rms(y=y, frame_length=, hop_length=, center=True)[0]`; `onsets_s = librosa.onset.onset_detect(y=y, sr=, hop_length=, backtrack=True, units="time")` (default parameters otherwise). Frame k is at `k * hop / sr` for all three. Fewer samples than one frame gives empty arrays. **What the onsets are for (revision 2f, D-H3-2):** they time note starts (within about ±11 ms on SWAM's attacks, and they find a slur's change of note) and they are split candidates that only an RMS rise confirms (section 9). **An onset never splits a note on its own:** under -55 dBFS noise `onset_detect` fires inside steady tones (H3: 6 to 13 per held tone).

**CLI flags besides the protocol** (operator use only; the vessel never passes them): `--clip WAV` (analyse a file and print the reply; no events), `--selftest [--profile P]` (section 11, H3: one `{"case", "truth", "reply"}` line per synthetic case; with `--profile` the replies carry its gate, otherwise `DEFAULT_SOUND_DBFS`; opens nothing), `--level --seconds N` (H3, after A5: reads the profile's input for N seconds; `{"line": "level", "t_s", "block_rms_dbfs": [one per channel]}` twice a second, the loudest 1,024-sample block per channel, then one `{"line": "summary", ...}` line with the profile channel's noise floor (10th percentile of block levels), the loudest block and a suggested gate (floor + 15 dB, clamped to -90..-10); **the profile is required, and a clip-form profile is refused**), `--capture-clip OUT --seconds N` (record the profile's `channel` to a mono 24-bit WAV; refuses a path outside `tools/hearing/clips/` and a clip-form profile; the destination directory must exist; exit 2 on any failure; prints nothing else; Q2), `--devices` (one JSON line per capture endpoint: `index`, `host_api`, `name`, `input_channels`, `default_rate`, `selected`; opens nothing). `--profile` is required in every mode but `--devices` and `--selftest`. **`--seconds` goes only with `--capture-clip` or `--level`** (1 to 60), and each of those needs it (revision 2f, R24; `hearing_worker.py:1653-1688`).

**`tools/hearing/hearing.json` v1** (read only by the worker, on every run; unknown keys refused at every level; exit 2 naming the first bad key):
```json
{"v": 1,
 "input": {"device": "Analog (3+4) (RME Babyface Pro)", "host_api": "wasapi", "channel": 1,
           "exclusive": false, "sample_rate": null},
 "label": "the Captain's electric violin",
 "pitch": {"fmin_hz": 175.0, "fmax_hz": 1760.0},
 "gate": {"sound_dbfs": -45.0, "min_sound_s": 0.2, "phrase_gap_s": 1.5}}
```
- Required: `v`, `input` (`device`, `host_api`, `channel` in the device form), `label`, `pitch`. Optional with defaults: `exclusive` false, `sample_rate` null, `gate` 0.2 s / 1.5 s / -45 dBFS. Bounds besides those below: `channel` 1 to 64, `sample_rate` 8,000 to 192,000, gate seconds 0.01 to 60.
- `input` is either the device form above or `{"clip": "<path to a WAV>"}`; `channel` counts from 1 within the Windows device. **A relative clip path resolves against the profile's own directory** (`"clips/open-a.wav"` beside `tools/hearing/hearing.json`); a clip is read on its first channel at its own rate, and a clip that runs out before `max_s` ends with `max_seconds`.
- `label` (≤ 60 chars) is what the result calls the input. It is operator data, not faculty code.
- `pitch`: `fmin_hz` 20 to 2000 and below `fmax_hz`, `fmax_hz` up to 4200. 175 Hz is about F3, below the violin's G3 (196 Hz); 1760 Hz is A6. A narrower range is faster (P14).
- `gate.sound_dbfs` is -90 to -10; the default is replaced by the value `--level` measures at A5 (noise floor plus 15 dB).

### 6a. Rulings on H2's readings (revision 2a; `h12-handback.md`, numbered as there; lines in `scripts/hearing_worker.py` on the S1 branch)

| # | Reading | Ruling | Where it lives |
|---|---|---|---|
| 1 | More than 8,000 frames is `unsupported`, not a truncation (`:560-565`) | Accept | Contract (section 6, rounding line). Refusing before the device opens is considered, deferred: unreachable at the Captain's 44.1 kHz |
| 2 | `noise_floor_dbfs`, `peak_dbfs`, `clipped`, `refined_fraction` definitions (`:661-670`, `:622-638`) | Accept; section 4 corrected to them (its -0.1 dBFS clip threshold disagreed with the built 0.999) | Contract (section 4) |
| 3 | Required and optional profile keys, defaults | Accept | Contract (section 6, profile) |
| 4 | Two same-name input endpoints on one host API refused (`:335-336`) | Accept | Contract (D6) |
| 5 | Bounds on `channel`, `sample_rate`, gate seconds | Accept | Contract (section 6, profile) |
| 6 | `host_api` case-insensitive substring | Accept: with #4 a loose value fails closed | Contract (D6) |
| 7 | `exclusive` on a non-WASAPI host API is `unsupported` (`:766-767`) | Accept | Contract (D6) |
| 8 | Any open failure is `device_busy` (`:783-789`); a channel beyond the endpoint is `device_unavailable` (`:758-764`) | **Amend (H12-a):** PortAudio's invalid sample rate (-9997) or sample format (-9994), read from `PortAudioError.args[1]` (sounddevice's error code), is `unsupported` naming the rate; every other open failure stays `device_busy`. H3 confirms the code shape on the vessel PC (G-H5, a `sample_rate` other than the mix rate). The channel rule: accept | Contract (D7) |
| 9 | Clip missing `device_unavailable`, unreadable `unsupported` | Accept | Contract (D7) |
| 10 | Relative clip path against the profile's directory; first channel; own rate; a short clip ends `max_seconds` | Accept; **section 15 step 5's path is corrected** to `clips/open-a.wav` (the old text would have resolved to `tools/hearing/tools/hearing/...`) | Contract (section 6, profile; section 15) |
| 11 | Gate semantics (`waited_s`, unbroken run, inclusive) | Accept | Contract (section 6, the gate) |
| 12 | `device_lost`: `listening`, then the refusal, no `captured` | Accept | Contract (section 6, events) |
| 13 | librosa imported after `captured` (`:1067-1079`); a missing librosa wastes one capture | **Amend (H12-a):** the find-spec preflight of section 6, before `capture_loader` (`:1047`). Rejected: importing librosa before the device opens (seconds of numba import before `listening`, against D8's 1.5 s); importing it on a thread during the capture (GIL contention in the audio callback risks overflows); relying on H3's self-test alone (a venv deleted or half-upgraded after install is the common failure, and costs him a phrase) | Contract (section 6, preflight; 4b) |
| 14 | All seven request keys required; blank line exit 3 | Accept | Contract (section 6, request) |
| 15 | `started_ns` is `time.time_ns()` | Accept | Contract (section 6, events) |
| 16 | `--capture-clip` details | Accept | Contract (section 6, CLI) |
| 17 | `--devices` line shape | Accept | Contract (section 6, CLI) |
| 18 | `--profile` required except `--devices` | Accept | Contract (section 6, CLI) |
| 19 | stdin watcher reads the raw descriptor with `os.read` on a daemon thread (`:1124-1127`) | Accept. **Superseded by revision 2f (D-H3-1):** on a Windows pipe the watcher reads through `stdin_reader`, which polls; the blocking `os.read` stays for anything else (section 6, the Windows pipe rule; H3b) | Contract (section 6) |
| 20 | `select_channel` (`:347`) has no production caller; the callback slices `indata[:take, column]` (`:724`) | **Amend (H12-a):** remove `select_channel` and its assertions; `test_channel_one_only_never_a_mix` drives `_Recorder.on_block` with numpy blocks (two and three columns, channels 1, 2 and 3) and keeps the `channel_index` checks. Rerun Y7 and Y8 **against `channel_index` (`:340`) and `on_block` (`:724`)**: H2's kills of record (`runs/h2-mutation.txt:7-8`, "1 failed") were in the helper nobody calls, so they prove nothing about the shipped column pick. (The production pick is already pinned by `test_stream_opens_every_endpoint_channel`'s assertion at test line 603; the rerun makes the named killer true.) | Contract (section 11, H2; section 13) |

## 7. The speech path: what is enforced, what is tested, what is only documented

| # | Guarantee | Enforced by | CI form | Live form (Captain, section 15) |
|---|---|---|---|---|
| S-1 | **The Captain's speech reaches Ezri as speech while he plays.** `test_captains_speech_reaches_ezri_as_speech_while_he_plays` | Hearing never touches the speech path or the DM route; the listen runs on the tool's own executor. | e2e (H5): while a listen is in flight (the fake worker holds the window open), a Captain message posted through the thread store is stored verbatim with `role="captain"`, and the listen still returns its result. | G-H8a: he talks to Ezri while playing; she answers what he said. |
| S-2 | **The violin never appears in the transcript.** `test_violin_never_appears_in_the_transcript` | Server: nothing from `probos.audio.hearing` writes the thread store or imports `probos.voice` or `probos.routers` (AST); the tool writes no message. Browser: S1-H refuses to arm speech capture on the hearing input device. | AST boundary test; e2e asserts the thread holds only the Captain's message after a listen. UI (S1-H): the transcript filter drops `[Music]`, `(music)`, `♪♪`, `[MUSIC PLAYING]`, `(violin playing)`. | G-H8b: with the voice loop armed, he plays for 60 s without speaking; the transcript count stays at zero. |
| S-3 | **The quiet acoustic sound of an electric violin reaching the BRIO is not transcribed.** `test_quiet_acoustic_sound_of_an_electric_violin_reaching_the_brio_is_not_transcribed` | Only the browser's chain: echo cancellation, noise suppression, Silero VAD, Whisper, the filter. **ProbOS cannot enforce it**, and CI cannot run Silero or Whisper (jsdom). Whisper may write fluent words for music (P5, section 16). | Honest CI form: the filter cases of S-2 only. That pins the markers; it does not prove music is never transcribed. | G-H8c: as G-H8b with the BRIO about 1 m from the violin, at his normal playing strength. A transcript is a defect for the HXI lane (a BF with the text and VAD scores), not for hearing. |
| S-4 | **An interface showing mic and violin as one stereo device: speech takes the mic channel alone.** (A fixed constraint; his setup does not need it.) | Not enforceable today: Chrome's echo cancellation appears to downmix a stereo capture to mono before the worklet sees it (section 16). The worklet takes channel 0 only (P4). | UI (S1-H): `pcmCaptureWorklet` forwards channel 0 of a two-channel input unchanged (pins P4); S1-H refuses to arm speech capture when the opened track reports `channelCount` 2 or more (R19) or the hearing input's name, while hearing is enabled. | Not run: his devices are separate. `hearing.md` says such an interface must route the mic to its own Windows device. |
| S-5 | **Hearing never opens the speech mic.** | The worker opens only the profile's named endpoint, by exact name among input devices; the device lookup is a tested pure helper. | `test_device_lookup_exact_name_among_inputs_only`. | `--devices` shows which endpoint the profile resolves to. |
| S-6 | **No audio leaves the worker.** | The decoder keeps only the known numeric fields; the reply has no sample array; the line cap is 1 MiB. | `test_unknown_reply_fields_never_reach_the_result`; `test_reply_carries_no_samples`. | — |
| S-7 | **While muted, the instrument input is never opened.** (New: the mute is the privacy control.) | `HearingControl.begin_listen` refuses while muted, before the listener is called; a mute kills a listen in flight. | `test_refuses_while_muted_and_reads_nothing` (the fake worker's `--record` file is never written: no process started); `test_mute_kills_listen_in_flight_and_ends_it_once`. | G-H9 (section 15): muted, she listens to nothing and the indicator never lights; after a restart it is still muted. |

The speech-mic guarantees do not depend on the mute: the speech path is the browser's whether hearing is on or muted, and the guard of S-2 and S-4 applies whenever hearing is enabled.

## 8. The tool `listen_to_sound` (`src/probos/tools/hearing_tool.py`)

- `tool_id` `"listen_to_sound"`, `name` `"Listen to sound"`, `ToolType.UTILITY_AGENT`, following S0's `SynthPhraseTool` shape (AD-423a protocol). `invoke` never raises except `CancelledError`.
- **Imports:** `probos.audio.hearing.listener` (`HearingListener`, `ListenOutcome`), `probos.audio.hearing.features` (`segment`, `HearingResult`), `probos.audio.hearing.control` (`HearingControl`). It reads `getattr(runtime, "music_host", None)` and, when that is not None, its `playing`; nothing else of S0 (revision 2i). `music_host` exists only when music is enabled and wired (`finalize.py:259-281`); if it is absent, nothing is playing.
- **Description (pinned verbatim as `DESCRIPTION`):**
  > Listen to the instrument input the Captain set up, for one phrase. You do not receive sound. You receive numbers measured from it: each note's pitch (the nearest note name and how many cents sharp or flat, against A4 = 440 Hz), when it starts and how long it lasts, and its level at the input. You do not receive tone, bow noise, vibrato detail, chords, or anything from his speech microphone, so say that you measured the pitch and timing, not that you heard the tone. The input is read only while this tool runs. The Captain can mute hearing; while it is muted this tool reads nothing and says so. Every result states whether hearing is on or muted. Listening ends when the phrase ends, or after max_seconds. If the result says nothing was heard, that hearing is muted, or that you could not listen, tell the Captain plainly.
- **Offer notes (pinned, D17, table 5b):** `HEARING_ON_NOTE`, `HEARING_MUTED_NOTE`, and `hearing_state_note(muted: bool) -> str`.
- **Schema:** `max_seconds` (number, 1 to `hearing.max_listen_seconds`, default 15), `until` (`"phrase_end"` default, or `"window_end"`). Nothing else: the agent cannot choose the device, the channel, the range or the gate, and cannot change the mute.
- **Invoke order:**
  1. `refuse_undeclared_params`.
  2. Allowlist re-check (BF-965) → `not_enabled`.
  3. Provenance, then the thread, exactly as `SynthPhraseTool._play` checks them (`synth_phrase_tool.py:245-252`), because a grant or a child run can still reach a registered tool (revision 2i, D-H5-1, D-H5-2). If `HEARING_WITHHELD_CONTEXT_KEYS` meets the context, or `DISPATCHED_WORK_ITEM_RUN.get() is True`, or `CAPTAIN_CONVERSATION_AGENT.get() != agent_id`, or `not await in_conversation_thread(runtime, agent_id, context.get("thread_id"))`, answer `not_in_conversation`. **Reuse S0's check; do not copy it:** move `in_conversation_thread` (`synth_phrase_tool.py:104-118`; same name, signature and body) into a new `probos/tools/conversation_scope.py`, and have `synth_phrase_tool` import it from there. S0's tests import it from `synth_phrase_tool` (`test_ad1378_s0_synth_tool.py:59`) and pass unchanged. The hearing tool and the 5b block import it from `conversation_scope`, so the tool imports no S0 module.
  4. `control.muted(agent_id)` → `not_listened` / `muted`. The listener is never called.
  5. `music_host is not None and music_host.playing` (the host read as in the imports bullet) → `busy` ("your instrument is playing"); a listen anywhere in flight → `busy`.
  6. `ticket = control.begin_listen(agent_id, killer=listener.kill)`: it re-checks the mute and the listen in flight in the same synchronous step and answers `"muted"`, `"busy"` or a `ListenTicket(listen_id)`. Then `listener.listen(max_s, until, on_listening=…, on_captured=…)`; the two callbacks call `control.mark_listening(listen_id, …)` and `control.end_listen(listen_id, ended_by)`. `end_listen` also runs in a `finally`, with `"failed"` when the process ended without `captured`; it is idempotent. **`end_listen` ends the listening state (the indicator), not the ticket:** the ticket, its killer and its mute latch live until `control.finish_listen(listen_id)` (R11), which the `finally` also calls (idempotent; a second call returns False).
  7. **After `listener.listen` returns, call `muted_during = control.finish_listen(listen_id)` before anything else, and build and return the result with no `await` between that call and the `return`** (so no mute can land unseen). If `muted_during` is True, the result is `not_listened` / `muted_while_listening` whatever the outcome (except `cancelled`, which re-raises), and no number of the reply reaches it. Otherwise map the `ListenOutcome`; on `ok`, run `features.segment(reply.frames, reply.onsets_s, gate_dbfs=reply.window.gate_dbfs)` (R12: the gate the worker applied; `phrase_gap_s` keeps its default, section 9) and build the result. Every result, of every status, carries `hearing` (from `control.muted(agent_id)` when the result is built) and `input_read` (true once the `listening` callback ran).
- **Statuses → result:**

| `ListenOutcome.status` (or step) | Tool `status` / `reason` | `ToolResult.error` |
|---|---|---|
| step 4 or 6: muted | `not_listened` / `muted` | `None` |
| `ok`, at least one note | `heard` | `None` |
| `ok`, no note | `nothing_heard` / `no_sound` | `None` |
| `muted` (the Captain muted mid-listen), or `finish_listen` returned True with any other outcome but `cancelled` (R11) | `not_listened` / `muted_while_listening` | `None` |
| `shutdown` (the vessel is stopping) | `not_listened` / `shutdown` | `"shutdown"` |
| `cancelled` (the caller) | re-raise after the kill | — |
| `timeout` | `not_listened` / `timeout` | `"timeout"` |
| `host_unavailable` | `not_listened` / `host_unavailable` | `"host_unavailable"` |
| `device_unavailable`, `device_busy`, `device_lost` | `not_listened` / the same code | the same code |
| `analysis_failed`, `failed` (crash, protocol violation) | `not_listened` / `analysis_failed` | `"analysis_failed"` |

- **The `heard` result** (at most 8 phrases and 256 notes; beyond that `truncated: true`):
  ```json
  {"status": "heard", "hearing": "on", "input_read": true, "listen_id": "…", "input": "the Captain's electric violin",
   "window": {"captured_s": 5.2, "ended_by": "phrase_end", "waited_s": 1.1, "noise_floor_dbfs": -71.3,
              "peak_dbfs": -9.8, "clipped": false, "overflows": 0, "gate_dbfs": -45.0, "sample_rate": 44100},
   "phrases": [{"start_s": 1.10, "end_s": 4.05,
                "notes": [{"note": "A4", "midi": 69, "cents": -3, "pitch_hz": 439.24, "pitch_spread_cents": 4,
                           "start_s": 1.10, "dur_s": 2.95, "level_dbfs": -19.2, "onset": "energy", "timed_by": "onset"}]}],
   "measured_with": {"engine": "librosa", "engine_version": "1.0.1", "method": "pyin+yin", "a4_hz": 440.0, "hop_s": 0.0116},
   "bandwidth": "Measured numbers only: pitch to about 2 cents on a steady note, onsets to about 25 ms on a struck or re-bowed note and up to about 60 ms on a bowed one, level at the input in dBFS. No tone, bow noise, vibrato detail, chords or speech.",
   "truncated": false}
  ```
  The `bandwidth` sentence is pinned. If G-H1, G-H2 or G-H4 measures worse than the figures it states, the Builder stops and reports. (Revision 2f: each note carries `timed_by`, R37. The sentence's onset figure is the Architect's recommended wording, adopted by the orchestrator on 2026-11-30: about 25 ms on a struck or re-bowed note and up to about 60 ms on a bowed one, which is G-H4's own figure; see the revision 2f block.)
- `not_listened` and `nothing_heard` carry `{"status", "reason", "message", "hearing", "input_read"}` with pinned messages:
  - `muted`: "The Captain has muted hearing for you, so the instrument input was not read. It stays muted until he unmutes it in the HXI."
  - `muted_while_listening`: "The Captain muted hearing while you were listening. What was captured was discarded, and nothing was measured."
  - `busy`: "Your instrument is playing or another listen is running, so nothing was listened to."
  - `host_unavailable`: "The hearing worker is not installed or did not start, so nothing was listened to. The Captain can run scripts/hearing_smoke.py --devices to check it."
  - `device_unavailable`: "Hearing is on, but the instrument input was not found, so nothing was measured."
  - `device_busy`: "Hearing is on, but another program is holding the instrument input, so nothing was measured."
  - `device_lost`: "Hearing is on, but the instrument input stopped during the listen. What was captured was discarded, and nothing was measured."
  - `shutdown`: "The vessel is shutting down, so the listen was stopped and nothing was measured."
  - `analysis_failed` (R15): "Hearing is on, but the hearing worker failed during the listen, so nothing was measured." (True before and after `listening`; `input_read` says which.)
  - `timeout` (R15): "Hearing is on, but the listen took longer than its limit and was stopped, so nothing was measured."
  - `no_sound`: "Nothing sounded on the input above its gate during the window."
- **The tool writes nothing:** no thread message, no Ship's Records entry, no file. The tool trace keeps the call and its numbers (AD-1203).
- **Enabling it:** `hearing: {enabled: true, crew_allowlist: [counselor]}` in `config/system.yaml`, with `dm_agentic.enabled` true. Hearing is then on for Ezri; the Captain mutes and unmutes it in the HXI (S1-H).

## 9. Segmentation and comparison (pure, stdlib only)

**`features.py`:**
- Types (frozen dataclasses): `FrameTrack(hop_s, f0_hz: tuple[float | None, ...], voiced_p, rms_dbfs)`, `HeardNote(note, midi, cents, pitch_hz, pitch_spread_cents, start_s, dur_s, level_dbfs, onset, timed_by)` (`timed_by: "onset" | "frame"`, after `onset`; revision 2f), `HeardPhrase(start_s, end_s, notes)`, `HearingResult(window, phrases, measured_with, truncated)`.
- `A4_HZ = 440.0`; `note_name(midi) -> str` (sharps, C4 = 60, the same names S0's `pitch_number` reads); `cents_from(hz) -> tuple[int, float]` (nearest MIDI, cents; sharp positive).
- `FrameTrack.hop_s` is the exact `hop_length / sample_rate` from the reply's `analysis`, never the wire's rounded `hop_s` (R13).
- `segment(track, onsets_s, *, gate_dbfs, phrase_gap_s=1.5) -> tuple[HeardPhrase, ...]`:
  - **`gate_dbfs` is always the reply's `window.gate_dbfs`** (R12): the number that ended her window is the number that decides which frames are stable. No caller reads the profile or a constant for it (the tool in H5, the smoke's `--selftest` in H3);
  - a **stable frame** is voiced (`f0` not null, `voiced_p ≥ 0.5`) with `rms_dbfs ≥ gate_dbfs`;
  - **what starts a note** (its `onset` kind): a stable frame after at least 3 non-stable frames (`voicing`); a stable frame at a **confirmed re-attack** (`energy`, the split rule below); or the first of at least 3 consecutive stable frames more than 50 cents from the running median of the current note (`pitch`). Where two could start a note on one frame, the first of voicing, energy, pitch wins;
  - **the split rule (revision 2g, D-H3b-1; replaces revision 2f's, which replaced H1's "any unspent onset splits", `features.py:172-176`).** Inside a note, at a stable frame `k`, a **confirming onset** is an onset `t` that meets all of these:
    - no note has used it;
    - it lies within `ONSET_REACH_HOPS` (1.0) hops of `k` on either side, inclusive, compared at the worker's time resolution (`ONSET_TIME_SLACK_S`, 2e-4 s);
    - it lies inside the start window a note starting at `k` would have (the start rule's `lo` and `hi`, with `prev` the current note);
    - the level rises across it by at least `REATTACK_RISE_DB`. With `o = round(t / hop)`, `trough = min(rms[o - ceil(REATTACK_BEFORE_S / hop) .. o])` and `peak = max(rms[o + 1 .. o + ceil(REATTACK_AFTER_S / hop)])`, each window cut to the track, `peak - trough >= REATTACK_RISE_DB` (inclusive, slack 1e-9).

    **Split at `k` only if there is a confirming onset and the note it opens would survive the short-note rule (revision 2h, D-H3b-1).** With `n = ceil(MIN_NOTE_S / hop)` (slack 1e-9), follow a note opened at `k` frame by frame, as the scan applies its rules and with the scan's own code (`_extend`). It ends at the `NOTE_GAP_FRAMES`-th consecutive non-stable frame (pending frames are flushed into it at each non-stable frame). It also ends at the `PITCH_CHANGE_FRAMES`-th consecutive stable frame more than `PITCH_CHANGE_CENTS` from its running median (its last frame is the one before the first of them), or at the end of the track. It survives when its last frame is at least `k + n - 1`. A later energy split inside it is not followed. That split can close it after 4 or 5 stable frames, because the start window measures `MIN_NOTE_S` in onset time and the short-note rule measures it in stable frames. The stub merges into the note before; the later note is timed by its own onset; and no onset is stranded (two re-attacks 60-70 ms apart are heard as one note). An onset at a note's dying end, or within a hop of a legato pitch change, belongs to the next sound. When no split happens the onset is not marked used. The rule applies whatever the pitch; the pitch rule stays independent;
  - **the start rule (revision 2g, D-H3b-2; all three kinds).**
    - A note's **start window** is `lo <= t <= hi`, compared at the worker's time resolution: `t >= lo - ONSET_TIME_SLACK_S` and `t <= hi + ONSET_TIME_SLACK_S` (revision 2h, D-H3b-2). The worker reports times to 0.1 ms, and an onset is a frame time so rounded. An onset one hop from a frame therefore sits on an edge by construction, and on an edge is inside; `ONSET_REACH_HOPS` means "within one hop" at every use. Where:
      - `hi = (first_stable + ONSET_REACH_HOPS) * hop`;
      - `lo = max(first_stable * hop - START_REACH_S, (prev_last_stable - ONSET_REACH_HOPS) * hop, prev.start_s + MIN_NOTE_S)`;
      - `prev` is the **kept** note before it, if any (see the short-note rule);
      - for a `pitch` start, `first_stable` is the first of the 3 pending frames.
    - An onset **qualifies** when all of these hold:
      - it is unused;
      - it is in the window;
      - the loudest frame in the `REATTACK_AFTER_S` after it (`max(rms[o + 1 .. o + ceil(REATTACK_AFTER_S / hop)])`, cut to the track) is at or above `gate_dbfs`. A noise onset before the sound does not reach the gate.
    - `t*` is the earliest confirming onset of the split for an `energy` start, and the earliest qualifying onset for `voicing` and `pitch` starts.
    - **With a `t*`: `start_s = t*` and `timed_by` is `onset`. Without one: `start_s = first_stable * hop` and `timed_by` is `frame`.**
    - Every onset in the window is marked used, whether it qualifies or not. An energy start is therefore always `timed_by: onset`;
  - **the end rule:** a note joined to the next (closed by the next note's start, with no gap of 3 non-stable frames between them) ends at the next note's `start_s`; otherwise it ends at `(last_stable + 1) * hop`. **Notes never overlap**, and `dur_s = end_s - start_s`;
  - **new constants (revision 2f):** `START_REACH_S = 0.15` (an onset up to this far before a note's first stable frame times the note: SWAM confirms voicing about 100 ms after an attack, first note onset 0.244 s, first stable frame 0.348 s); `REATTACK_RISE_DB = 0.8` (revision 2g, D-H3b-3; was 2.0: the RMS rise that confirms a re-attack); `REATTACK_BEFORE_S = 0.05` (the trough's window, at and before the onset); `REATTACK_AFTER_S = 0.10` (the peak's window, after the onset; about one 4096-sample RMS frame); `ONSET_TIME_SLACK_S = 2e-4` (revision 2h, D-H3b-2: the worker reports times to 1e-4 s and an onset is a frame time so rounded, so a reported time within this of a window edge is on it, and on it is inside; it is over the worst 4-decimal rounding error and under a tenth of the smallest hop, 2.67 ms at 192 kHz; added after `MIN_NOTE_S`). Every other constant is unchanged, `ONSET_REACH_HOPS = 1.0` included. **Why 0.8 dB (revision 2g, D-H3b-3; revision 2f's 2.0 was calibrated from one re-bow, 3.7 dB):** re-attack rises measured on SWAM range from 0.9 dB (Twinkle's second F#4, 8.510 s) to 6.4 dB, and the synthetic re-strike rises about 9 dB; spurious rises in steady tones are at most 0.4 dB (SWAM, H3), and -55 dBFS noise ripples 0.3 dB peak to peak. At 0.8 dB (`h3b-variants.txt`, VC and VE) every held SWAM note, the vibrato A4 and every synthetic tone stay one note at both noise levels, Twinkle gives 14 notes, and the 10 s and 60 s renders give 11 of 12 and 67 of 70 (at 2.0: 9 of 12 and 61 of 70). The RMS is sent in 0.1 dB steps; the margin is 0.1 dB below the weakest re-bow and 0.4 dB above the highest spurious rise. An adaptive threshold relative to the note's own level ripple is follow-up **FS18**. **The live check retakes it** (section 15 step 6);
  - **unchanged by revision 2f:** pitch from the stable frames, with the attack exclusion counted from the first stable frame (so G-H1 does not move); `MIN_NOTE_S` measured on the stable span; phrase boundaries from the stable frames; `onset` keeps its meaning (what started the note);
  - **the short-note rule (revision 2g, D-H3b-1), applied as each note is closed, not after the scan.**
    - A note whose stable span (first to last stable frame) is shorter than `MIN_NOTE_S = 0.06` is merged into the kept note before it when that note was closed by its start (joined). Otherwise it is dropped.
    - **A dropped note releases the onsets its start marked used**, so a later note may take them. A merged note's onsets stay used.
    - `prev` (start rule and split window) is always a kept note, and a merged note's frames count toward its last stable frame;
  - the note's pitch is the median of its frames excluding the first 50 ms and the last 30 ms (all frames if fewer than 5 remain); `pitch_spread_cents` is their interquartile range in cents; `level_dbfs` is the median RMS;
  - a gap of at least `phrase_gap_s` without a stable frame starts a new phrase.
- Every threshold is a module constant, named in `hearing.md`.

**`compare.py`:**
- `compare_attempt(model, attempt, *, onset_window_s=0.25) -> Comparison`.
- Alignment: shift the attempt so that its first note's onset sits on the model's first note's onset (`offset_s` is recorded), then a Needleman-Wunsch alignment in order, with gap cost 1.0 and match cost `min(1.0, |Δt| / onset_window_s) + (0.5 if attempt.pitch != model.midi else 0.0)`. A pair with `|Δt| > onset_window_s` cannot match. Ties go to the earlier index. **Two costs are a tie when they differ by no more than the float-error bound of that computation (`compare.py`; revision 2c, R21).** **The tie allowance applies at each step of the alignment, so the alignment returned may cost up to `(n + m)` times that bound more than the least cost (about 10 ns of onset for 200 notes over 60 s); no alignment cheaper by more than that is passed over (revision 2d, R22; a whole-alignment budget is follow-up FS10).** **The window test is evaluated in floats on the computed gap, so a pair whose gap lies within that gap's rounding error of `onset_window_s` (about `8 * t_max * 2**-53` s; 5e-14 s for a `t_max` of 60 s) may be admitted or refused; the bound of R22 holds over the pairs as admitted (revision 2e, R23; a tolerant edge is follow-up FS11).** Deterministic.
- `Comparison(offset_s, matched: tuple[Match, ...], missed: tuple[int, ...], extra: tuple[int, ...], summary)`, with `Match(model_index, attempt_index, cents_error, onset_error_ms, dur_ratio)`. `cents_error = 100 * (attempt.pitch - (model.midi + model.cents / 100))`; `onset_error_ms = 1000 * (attempt.start_s + offset_s - model.start_s)`; `dur_ratio = attempt.dur_s / model.dur_s`. `summary`: `n_model`, `n_attempt`, `n_matched`, `median_abs_cents`, `median_abs_onset_ms`, `max_abs_onset_ms`.
- No tempo warping: a different tempo shows as growing onset errors, which is the honest reading. `as_record()` returns plain JSON types.

## 10. Files and placement

| File | New or changed | Milestone | Collides with S0? |
|---|---|---|---|
| `src/probos/audio/hearing/__init__.py` (docstring pointing to `docs/architecture/hearing.md`), `protocol.py`, `features.py`, `compare.py`; `tests/test_ad1378_s1_protocol.py`, `tests/test_ad1378_s1_features.py`, `tests/test_ad1378_s1_compare.py`, `tests/fixtures/ad1378_hearing_tracks.json` | new | H1 | no (S0 never touches `audio/hearing/`; M3b only edits `audio/__init__.py`'s docstring) |
| `scripts/hearing_worker.py`, `tests/fixtures/fake_hearing_worker.py`, `tests/test_ad1378_s1_worker.py` | new | H2 | no |
| `scripts/hearing-fetch.ps1` (modelled on `kokoro-fetch.ps1`), `scripts/hearing_smoke.py` (without `--listen`) | new | H3 | no |
| `src/probos/audio/hearing/features.py`, `tests/test_ad1378_s1_features.py`; `scripts/hearing_worker.py` (`stdin_reader`, two self-test cases), `tests/test_ad1378_s1_worker.py`, `tests/test_ad1378_s1_smoke.py` (the case-list pins) | changed | H3b (revision 2f) | no |
| `src/probos/audio/hearing/listener.py`, `control.py`; `src/probos/routers/hearing.py`; `src/probos/api.py` (two lines, after `agent_stop`, `:302` and `:348`); `src/probos/events.py` (Section 0); `src/probos/event_persistence.py` (two declarations, Section 0); `src/probos/crew_profile.py` (two `PerceptionProfile` fields, 5a-1); `config_models/experience.py` (`HearingConfig` after S0's `MusicConfig`), `config_models/__init__.py`, `config.py` (`SystemConfig.hearing` after `music`), `docs/development/config-profiles.yaml`, the regenerated baselines; `scripts/hearing_smoke.py` (`--listen`); `tests/test_bf892_spawn_env_guard.py` (one `TRUSTED_ENV_SITES` row, 4b); `tests/test_ad1378_s1_listener.py`, `tests/test_ad1378_s1_control.py` | new or changed | H4 | **yes, after S0**: the config files (S0 M4); `events.py` and `event_persistence.py` if S0 adds events; S0's own `TRUSTED_ENV_SITES` row |
| `src/probos/tools/hearing_tool.py`; `src/probos/tools/conversation_scope.py` (only if step 3 of section 8 needs it); `cognitive/agentic_dispatch.py` (own block after S0's synth block, `*hearing_ids,` after `*synth_ids,`, and the offer note, 5b); `startup/finalize.py` (`_wire_hearing` after `_wire_music`); `startup/shutdown.py` (`_close_hearing` after `_close_music_host`); `src/probos/audio/expressive/host_client.py` (the `playing` property); `tests/test_ad1378_s1_hearing_tool.py`, `tests/test_ad1378_s1_e2e.py`, `tests/test_ad1378_s1_boundaries.py` | new or changed | H5 | **yes, after S0** |
| `THIRD_PARTY_LICENSES.md` (entry, section 3), `docs/architecture/hearing.md`, `mkdocs.yml` (nav line after S0's Expressive Output line), `docs/research/reference-projects.md` (rows), `PROGRESS.md`, `DECISIONS.md` | changed or new | H6 | **yes, after S0** (S0 M6 edits the same files) |

**Process launches under `src/`:** only `HearingListener` (4b). `scripts/hearing_worker.py` launches nothing; `scripts/hearing_smoke.py` and `scripts/hearing-fetch.ps1` launch the worker but lie outside `src/`, which the spawn-environment scan does not read (`tests/test_bf892_spawn_env_guard.py:480`).

Files that may hold unrelated Captain work: `config/system.yaml` (never staged), anything under `tools/` (gitignored). Stage explicit paths only, never `git add -A`, and run `git diff --cached --stat` before each commit.

## 11. Implementation sections

**Revision 2 and the milestones in build.** H1 and H2 need no rework: neither knows sessions, mutes or events. The wire's `ended_by` values (`phrase_end`, `max_seconds`, `stop`) are unchanged; `muted` and `shutdown` exist only in the H4 event payload and `ListenOutcome`. H3 loses `--listen`, which moves to H4.

**Revision 2a: milestone H12-a (about 60 tool calls, on the S1 branch, before K1).** R11 touches neither H1 nor H2 except the double's new flag; R12 and R14 change both. Exactly:
- **H1** (`protocol.py`, `test_ad1378_s1_protocol.py`): `GATE_DBFS_RANGE = (-90.0, -10.0)`; `ReplyWindow.gate_dbfs: float` (appended last; no defaults in the class, so field order holds); `_window` picks it with `_real, low=-90.0, high=-10.0`; every reply the tests build gains it. New tests `test_reply_window_carries_the_gate`, `test_decode_refuses_a_missing_or_out_of_range_gate` (missing, -95, -5, a bool, NaN). About 12 calls.
- **H2** (`hearing_worker.py`, `fake_hearing_worker.py`, `test_ad1378_s1_worker.py`): `listen()` adds `"gate_dbfs": profile["gate"]["sound_dbfs"]` to the window it builds; `build_reply` emits it as `_db(...)` and documents it. `check_analysis_installed(find_spec=importlib.util.find_spec) -> str | None` (the first missing name of `ANALYSIS_PACKAGES`), a **required** keyword `analysis_check` on `listen` and `serve`, called after `resolve_pitch` and before `capture_loader`; `main` gains `analysis_check=check_analysis_installed`; the existing test call sites pass `analysis_check=lambda: None`. The open-failure mapping of #8. Remove `select_channel` and rewrite `test_channel_one_only_never_a_mix` per #20. The double: `"gate_dbfs": -45.0` in its default reply's `window`, and **`--reply-delay S`** (sleep S seconds after `captured` and before the reply, still killable), which H5's e2e needs for R11. New tests: `test_reply_echoes_the_profile_gate` (a profile gate of -52.0 gives `window.gate_dbfs == -52.0` through `main`), `test_missing_analysis_package_exits_2_before_the_input_opens` (through `main`, `find_spec` stubbed to miss `numba`: exit 2, no stdout line, the capture loader never called), `test_invalid_rate_at_open_is_unsupported_other_failures_busy` (a fake `PortAudioError` with codes -9997, -9994 and -9985), `test_fake_worker_reply_delay_is_killable`. Then H1's `decode_line` over the worker's and the double's replies again (the cross-check of the hand-back). About 45 calls.
- Mutation rows Y7 and Y8 (rerun as #20 says), Y31, Y32 and Y37, Y38 (section 13): about 6 runs. **One campaign of record for the frozen K1 candidate** (the H1 campaign's 97 and H2's 76 stand for the unchanged code; the files H12-a changes are rerun only for the rows above, with each file's sha256 recorded).

### Section 1 (H1, about 130 tool calls; may start now): the pure faculty
- `protocol.py`: `PROTOCOL_VERSION = 1`, `ERROR_CODES` (section 6), `MAX_LINE_BYTES = 1 << 20`, `MAX_FRAMES = 8000`, `encode_listen(*, max_s, until, fmin_hz=None, fmax_hz=None) -> tuple[str, bytes]`, and `decode_line(raw, expected_id) -> ListeningEvent | CapturedEvent | ListenReply | ListenRefusal`. The decoder is a hostile-wire boundary as S0's is: exact types (a bool is not a number; numbers finite; `null` only where section 6 allows it), the version, the id, equal-length frame arrays of at most `MAX_FRAMES`, `onsets_s` sorted and inside the window, and **only the known fields are kept**.
- `features.py` and `compare.py` per section 9.
- The fixture `ad1378_hearing_tracks.json`: hand-made frame tracks (an open A held for 3 s at +3 cents; four re-bowed notes; a slurred pair with no onset; a blip of 40 ms; two phrases with a 2-s gap; silence), each with its expected notes. Generate them with a small script kept in the test file as a helper, not as a checked-in generator.
- Exit: `pytest tests/test_ad1378_s1_protocol.py tests/test_ad1378_s1_features.py tests/test_ad1378_s1_compare.py -q -n 0`.

### Section 2 (H2, about 150 tool calls; may start now): the worker and its double
- `scripts/hearing_worker.py` per section 6. Standard library only at module level; `load_capture` and `load_analysis` hold the third-party imports. **Pure helpers, tested in the ProbOS venv:** `load_profile(path)` with `ProfileError(key, problem)`; `find_input_device(devices, name, host_api) -> int` over a list of plain dicts; `channel_index(channel, n_channels)` (the column the callback keeps; revision 2a removes the unused `select_channel`, #20); `PhraseGate` (block RMS in, `begun`/`ended` out); `frame_params(sample_rate) -> (frame_length, hop)`; `check_analysis_installed()` (revision 2a); `parse_request(raw)` (its known-field check stays table-driven, so S2's L3b adds `record_to` as one row; R10); `build_reply(...)` (rounding, the -200 floor, the caps). **numpy helpers, tested in CI** (numpy is a ProbOS core dependency, P13): `refine_pitch(f0_pyin, voiced, f0_yin, max_cents=50.0)`, `rms_dbfs(...)`. **Revision 2f:** the stdin watcher's blocking read is replaced in H3b by `stdin_reader` (section 6, the Windows pipe rule; Section 3b); H2's code is otherwise unchanged.
- `tests/fixtures/fake_hearing_worker.py`: stdlib only; flags `--frames FILE` (a reply to send), `--fail CODE`, `--crash-after listening|captured`, `--hang`, `--slow-listening S`, `--record FILE` (writes the request it got), `--reply-delay S` (revision 2a). It prints `listening`, waits `--hold S` or until stdin closes, prints `captured`, waits `--reply-delay S`, then the reply.
- Tests that need librosa use `pytest.importorskip("librosa")`; in the ProbOS venv they skip with that reason, and H3's self-test is their evidence of record.
- Exit: `pytest tests/test_ad1378_s1_worker.py -q -n 0`.

### Section 3 (H3, about 115 tool calls; on the vessel PC; G-H5 after A5, which the Captain approved on 2026-11-29): installer, smoke, measurements
- `scripts/hearing-fetch.ps1`: `param([switch]$Force, [string]$DestDir = "tools/hearing")`; a uv venv on Python 3.12; `uv pip install librosa==1.0.1 sounddevice==0.5.6 numpy==2.5.5`; `uv pip freeze` to `pins.txt`; the "cannot import probos" check; write `hearing.example.json` (section 6) if absent; never write `hearing.json`; create `clips/`; **run `--selftest` once**, which also fills numba's cache; print the next steps (section 15). **What the installer's self-test proves (revision 2f, R25):** that the stack runs: exit 0, at least one case, every reply `ok` (`hearing-fetch.ps1:108-115`). It cannot grade the cases, because the hearing venv must not import `probos`, where the segmentation lives; **the PASS/FAIL verdict is `hearing_smoke.py --selftest`'s.**
- `scripts/hearing_smoke.py` (ProbOS venv; `--python` and `--profile` default to `tools/hearing/venv/Scripts/python.exe` and `tools/hearing/hearing.json`). Flags: `--devices`; `--selftest` (runs the worker's `--selftest`, then `features.segment` on each case's frames, and prints a PASS/FAIL table against ground truth: this crosses the worker-to-faculty seam); `--clip WAV`; `--level --seconds N` (per-channel block RMS printed twice a second, then the noise floor and a suggested `gate.sound_dbfs`; **after A5**); `--capture-clip OUT --seconds N` (**after Q2**; A5's approval says nothing is recorded, so it does not cover this). **`--listen` is added in H4**, once `HearingListener` exists. It writes nothing except through `--capture-clip`, and never runs the vessel.
- **The gate in the self-test (R12):** the worker's `--selftest` builds its replies with `build_reply`, so each carries `window.gate_dbfs`: the profile's `gate.sound_dbfs` when `--profile` is given, otherwise `DEFAULT_SOUND_DBFS` (-45). The smoke's `--selftest` passes that reply value to `features.segment`, never a constant of its own. The self-test's tones and noise must sit on the right side of that gate (state their levels in the hand-back).
- **The worker's `--selftest`:** harmonic tones (fundamental plus 8 harmonics at 1/k, a 50-ms attack, 3 s) at MIDI 55, 62, 69 and 76, and at A4 detuned by +7 and -13 cents, with white noise 30 dB down; a four-note re-attacked sequence with known onsets; a 2-s silence. It prints frames and ground truth per case and writes nothing.
- **Gates (measured here; numbers pasted in the hand-back and on #1935).** **Revision 2f (D-H3-5, R32): H3 is committed as built, and its gate table records G-H2 and G-H4 as measured FAIL against revision 2e's wording** (G-H2: 6 to 13 notes per held tone at -55 dBFS noise, 5 notes for the four-note sequence; G-H4: voicing starts +59 to +108 ms late, 6 of 14 outside ±25 ms, a slur +103 ms). `test_onsets_selftest_within_25_ms` stays failing in the hearing venv and skipping in the ProbOS venv; it is **not** marked `xfail` and not weakened, and the commit message says so. **H3b (Section 3b) re-measures G-H2 and G-H4 against the wording below.**
  - **G-H1** pitch, synthetic: every case within ±2 cents, no octave error. (H3: PASS, within 0.6 cents.)
  - **G-H2** onsets, synthetic (revision 2f wording): **every re-attack within ±25 ms of the truth; one note per tone and no extra note, with the noise at -55 dBFS and at -70 dBFS** (the -70 dBFS cases are H3b's `tone-a4-noise70` and `reattack-four-notes-noise70`).
  - **G-H3** timing: spawn to `listening` (expect ≤ 1.5 s); analysis time per captured second (expect ≤ 0.25 s, stop if > 0.5 s); the first and the second run (numba cache cold and warm). Set `ANALYSIS_MARGIN_S` from these: 60 × (measured per-second cost) + measured **import time (import plus touching `pyin`, `yin`, `feature.rms` and `onset.onset_detect`; R26)** + measured spawn, × 1.5, rounded up to 5 s. (H3: 10 s quiet, 20 s loaded, 25 s with a cold numba cache; no device opened. **`ANALYSIS_MARGIN_S = 30.0`** per D8; H4 retakes it with the device open.)
  - **G-H4** SWAM clips: from the spike's scratch pedalboard venv, **outside the repo**, render SWAM Violin 3 with vibrato depth 0: held G3, D4, A4 and E5 (3 s each) and the first Twinkle phrase at D major, 80 bpm, detached. Save them to `tools/hearing/clips/swam-*.wav`. **Pass (revision 2f wording):** each held note within ±5 cents and named right; the Twinkle phrase gives **14 notes** (repeated notes re-bowed); aligned on the first note (as `compare.py` aligns, `test_ad1378_s1_compare.py:96`), **every start within ±60 ms and at least 10 of the 13 within ±25 ms**; **a held A4 rendered at `vibrato_depth` 0.8 gives one note** (SWAM's default is 0.00, no vibrato; 0.8 measured about ±31 cents at 5.8 Hz, `h3b-vibrato-probe.log`; H3b renders this clip, once, and reuses it). Report the slurred pair's lag and its `timed_by` (expected from H3's raw onsets: +7 to +49 ms on the Twinkle starts; about -13 ms on the slur when its onset is found). **Stop and report** if the count is not 14, any start is beyond ±60 ms, or the vibrato note splits. **Plays nothing aloud.**
  - **G-H5** (A5: 10 s of input 3 while he plays, numbers only): `--devices` resolves the profile to the WASAPI input `Analog (3+4) (RME Babyface Pro)` with 2 channels at 44100 Hz; `--level --seconds 10` shows channel 1 moving when he plays and channel 2 still. **Revision 2a, #8 (opens nothing new):** with `sample_rate` in a scratch copy of the profile set to a rate the shared-mode mix does not run at, one request on the worker's stdin answers `unsupported` naming the rate, not `device_busy` (the open is refused, so nothing is read); paste the PortAudio error code it logged. If the code differs from -9997, stop and report.
- Exit: `pytest tests/test_ad1378_s1_worker.py -q -n 0` with librosa importable in a throwaway run (`PYTHONPATH` to `src`, the hearing venv's python, only for the importorskip tests), the gate table pasted, and `pins.txt` pasted.

### Section 3b (H3b, about 90 tool calls; Dec 1-3, on the vessel PC, after H3 is committed; revision 2f): the stdin reader and onset-timed segmentation
**One Builder, two parts, one candidate (K2b), its own diff review. Revision 2g (D-H3b-5) split it into two slices: H3b-1 (Part 1, committed alone as `1233fc74`) and H3b-2 (Part 2), each with its own review.**** Do not fold it into H3: H3's review covers the installer and the smoke. H3b needs nothing of S0, and it must finish before S0's M6 window on the vessel PC (Dec 4-5).

**Part 1, the stdin reader (D-H3-1; section 6, the Windows pipe rule).**
- `scripts/hearing_worker.py`: `STDIN_POLL_S = 0.05`; `stdin_reader(fd, *, peek=..., read=os.read, sleep=time.sleep) -> Callable[[], bytes]` exactly as section 6 states (the Windows pipe branch through `PeekNamedPipe`, error 109 → `b""`, any other error → one WARNING with the code and `b""`; the blocking `os.read(fd, 4096)` for anything else). `serve` calls it in place of the bare `os.read` at `:1456-1457`; `ctypes` and `msvcrt` are imported, and `GetFileType` is called, after the request line is read (`:1464`) and before `watch_stdin` starts (`:1479`). The module stays standard library only at module level (the AST test).
- Tests (`tests/test_ad1378_s1_worker.py`; unit tests with a fake `peek`):
  - `test_stdin_reader_never_reads_an_empty_pipe` (`read` is never called while `avail == 0`; `sleep` gets `STDIN_POLL_S`);
  - `test_stdin_reader_reads_what_is_available_up_to_4096` (`read` gets `min(avail, 4096)`);
  - `test_stdin_reader_broken_pipe_is_end_of_input_and_stops_the_watch` (error 109 gives `b""`, and `watch_stdin` then sets `stop`);
  - `test_stdin_reader_other_error_ends_with_one_warning` (`b""` plus exactly one WARNING naming the code);
  - `test_stdin_reader_blocks_on_a_file_console_or_posix` (a handle that is not a pipe, or a non-win32 platform, takes the blocking path);
  - `test_serve_reads_its_own_stdin_through_stdin_reader` (`serve` with `stdin=None` goes through `stdin_reader`);
  - **the regression test, `test_open_pipe_watch_lets_a_native_import_finish`** (`skipif not win32`; a real child process): `sys.executable -I -c …` loads `hearing_worker.py` by file path, starts `watch_stdin(stdin_reader(0), stop)` on its real stdin, then runs `import numpy` (in the ProbOS venv, and not yet imported in a fresh `-I` child) and prints `imported`. The parent keeps the pipe open and expects `imported` within 30 s, reading on a thread and killing the child on timeout; it then closes stdin and expects `stopped` within 10 s, and exit code 0.
- **Mutations of record:** Y39 and Y40 (section 13).

**Part 2, segmentation and the self-test cases (D-H3-2, D-H3-3; section 9).**
- `src/probos/audio/hearing/features.py`: the four constants; the split rule (replacing `:172-176`), the start rule, the end rule; `HeardNote.timed_by` after `onset`; the `segment` docstring restated to the new rules. Stdlib only, pure (no librosa in CI).
- **Fixture tests** (`tests/test_ad1378_s1_features.py`; synthetic `FrameTrack`, hop 0.0116 s):
  1. `test_held_tone_with_ripple_and_onsets_is_one_note`: a held tone with ±0.3 dB ripple and an onset every 10 frames gives exactly 1 note (parametrised over the onset density);
  2. `test_same_pitch_reattack_with_a_rise_splits_at_the_onset`: a same-pitch dip of 1.6 dB then a rise of 3.7 dB at an onset gives 2 notes; the second starts at the onset time, kind `energy`;
  3. `test_reattack_rise_threshold_is_inclusive_at_0_8_db`: a rise of exactly 0.8 dB splits; 0.7 dB does not;
  4. `test_onset_before_the_first_stable_frame_times_the_note`: stable frames from frame 20 with an onset at frame 11: `start_s` is the onset, `timed_by` is `onset`, and the pitch matches the run without the onset;
  5. `test_onset_beyond_start_reach_is_ignored`: an onset more than `START_REACH_S` early is ignored; the start is the stable frame and `timed_by` is `frame`;
  6. `test_onset_inside_the_previous_note_never_starts_the_next`: an onset more than one hop inside the previous note's stable frames is never taken as the next note's start;
  7. `test_slur_with_an_onset_starts_at_the_onset_without_overlap`: a slur with an onset at the pitch change and no RMS rise gives 2 notes; the second starts at the onset, and the two durations sum with no overlap;
  8. `test_each_onset_is_used_at_most_once`;
  9. `test_voicing_starts_own_onset_never_splits_it_again`;
  10. `test_no_onsets_reproduces_every_h1_fixture`: with no onsets, every existing H1 fixture gives the same result;
  11. `test_no_note_has_zero_or_negative_duration`;
  12. `test_onset_at_a_dying_tail_does_not_split_or_rob_the_next_note` (revision 2g, D-H3b-1);
  13. `test_reattack_split_survives_a_one_frame_dropout`;
  14. `test_lead_in_noise_onset_below_the_gate_does_not_time_the_start` (D-H3b-2);
  15. `test_legato_onset_above_the_gate_times_a_voicing_start_without_a_rise`;
  16. `test_energy_start_is_at_its_confirming_onset` (an onset one hop after `k`);
  17. `test_dropped_blip_releases_its_onset`;
  18. `test_prev_is_the_merged_note`;
  19. `test_legato_change_after_a_dropout_starts_at_its_onset` (revision 2h, D-H3b-1). Fixture, hop `512/44100`: a B4 at 493.88 Hz, stable for at least 20 frames through frame `m+1`, its level falling to -25 dB over its last 5 frames; frames `m+2` and `m+3` non-stable (`voiced_p` 0.2) at -25.5 dB; an A4 at 440 Hz, stable from `m+4` for at least 30 frames, its level rising to -20 dB; onsets at the B4's start and at `(m + 0.4) * hop`, with a rise of at least 2 dB across it (trough -25.6, peak at least -23.5 in the after-window). Asserts: exactly 2 notes, B4 then A4, and no `energy` note; the A4 has `onset == "pitch"`, `timed_by == "onset"` and `start_s == (m + 0.4) * hop` (abs 1e-9); the B4's end equals the A4's start. The onset sits 0.4 hop inside the A4's window on purpose, so the test pins the survival rule, not the edge. It fails on 2g;
  20. `test_survival_test_agrees_with_the_scan` (revision 2h, D-H3b-1). Seeded with `random.Random(1378)`: 2,000 tracks of 40 frames; the pitch is A4 offset by cents drawn from {0, +-30, +-45, +-55, +-70, +-200}, in runs of 1 to 4 frames; non-stable runs of 1 to 3 frames with probability 0.1 per run. For every stable `k`, `_survives(stable, pitch, k, hop)` equals `bool(spans) and spans[0].frames[0] == 0`, where `spans = _scan(<the track sliced from k>, <stable sliced from k>, [], gate)`. Plus an explicit case, cents `[0, +40, +60, +60, +60, +60, +60]`: it survives, because the running median moved;
  21. `test_onset_on_a_window_edge_is_inside_under_any_rounding` (revision 2h, D-H3b-2). Each case renders its onset times under four conventions (the exact `m * hop`, then round, floor and ceil to 4 decimals) and asserts, as a precondition, that for the chosen `m` floor and ceil differ from the exact time by more than 5e-5 (so the slack is exercised). Parametrised over the edge and the convention; all four conventions must give the same notes (count, names, onset kinds, `timed_by`, and `start_s` equal to that convention's onset time). **`hi`:** silence, then a stable tone from frame `f`, onset at frame `f+1`; expect `voicing`, `timed_by onset`. **`lo`:** a kept note whose last stable frame is `L` is closed by a pitch change, onset at frame `L-1`; expect the `pitch` start timed by the onset. **Reach, low side:** a held note with a one-frame dropout at `k-1`, a re-attack with a rise of at least 2 dB, onset at frame `k-1`, the first stable frame after it `k`; expect an `energy` split at `k`, `timed_by onset`;
  22. `test_legato_onset_one_hop_before_the_old_notes_last_frame_times_the_new_note` (revision 2h, D-H3b-2). Test 19's fixture with the onset at exactly frame `m` (`= prev_last - 1`), not `m + 0.4`. Under all four conventions: 2 notes, and the A4 is `pitch`, `timed_by onset`, `start_s` equal to the onset. This is the Twinkle note-7 geometry.
- **Existing tests to update** (never delete; a comment records why): `test_rebowed_notes_split_on_energy_onsets` (`:160`), `test_onset_within_one_hop_starts_the_note` (`:294`; revision 2g: it expects the onset's own time, and a comment says why), `test_onset_reach_tolerates_float_noise` (`:306`), `test_energy_wins_over_pitch_on_the_same_frame` (`:313`). Their fixtures gain an RMS rise at the onset, or they expect the new count. Every constructor call of `HeardNote` in the tests gains `timed_by`. **Revision 2h (D-H3b-2):** before editing, grep `tests/test_ad1378_s1_features.py` for `ONSET_REACH_HOPS`, `START_REACH_S`, `MIN_NOTE_S`, `1e-9`, `+ 1e-` and `- 1e-`; any test that puts an onset within 2e-4 s of a window edge encoded the old slack: move its onset at least one hop away, or assert the new inclusive outcome, and record why inline; never delete it.
- **The self-test** (`scripts/hearing_worker.py`): two cases with the noise 45 dB below the tone (-70 dBFS), **`tone-a4-noise70`** and **`reattack-four-notes-noise70`**, appended after the existing eight (so `selftest_cases()[:6]` at `test_ad1378_s1_worker.py:2502` stays the six tones of -55 dBFS; the new tone joins G-H1 through the smoke's grading). Update the case-list pins (`test_ad1378_s1_worker.py:2110`, the counts at `:2147`, `:2178`, `:2262`; `test_ad1378_s1_smoke.py:35`) to ten, each with a comment. `test_onsets_selftest_within_25_ms` (`:2515`) covers both re-attack sequences and the one-note-per-tone count of G-H2's new wording; it is extended, never weakened.
- **Mutations of record:** Y41 to Y57 (section 13).

**Exit:** `pytest tests/test_ad1378_s1_features.py tests/test_ad1378_s1_worker.py -q -n 0` (the regression test runs, not skips, on the vessel PC), **plus G-H2 and G-H4 re-measured in the hearing venv:** reuse the venv at `G:\speech-hearing-h3`; `hearing_smoke.py --selftest` for G-H2; for G-H4, re-analyse H3's SWAM clips and render **one extra clip, a held A4 at `vibrato_depth` 0.8** (SWAM's default is 0.00; the first H3b Builder already rendered `swam-a4-vibrato.wav`: reuse it), from the spike's scratch pedalboard venv, outside the repo, playing nothing aloud. `test_ad1378_s1_smoke.py` changes only where the new cases and rules require, each with a comment: the case-list pin (ten), the counts (9 of 9 tones, 10 of 10 cases), the `[:7]` loop, `late_note` moving its onset with its note (its complaint becomes +40 ms), and `OracleAnalysis` giving sequence notes a real fade, so a repeated note has a level rise; no assertion is loosened. Paste the gate table (G-H2, G-H4 with each start's error and `timed_by`) and the mutation table. **Revision 2h, evidence of record (run once, on the repaired candidate, before the Diff Reviewer):** the replay of the cached worker replies under all four onset-time conventions (as reported, exact, floor and ceil to 4 decimals; `runs\h3b2_orch_robust.py`-style, on the code that ships), `h3b2_measure.py` (the byte-for-byte proof that the worker's analysis matches the cache) and a fresh `hearing_smoke.py --selftest` (G-H2).

**Stop rules.** Stop and report (do not tune a constant) if: G-H2 fails at either noise level; the Twinkle count is not 14, any start is beyond ±60 ms, fewer than 10 of the 13 are within ±25 ms, or the vibrato A4 splits; **the 10 s render is below 11 of 12 or the 60 s render below 67 of 70 (revision 2g, D-H3b-6)**; the regression test times out with the polling reader in place; G-H1 moves (it must not: pitch still comes from the stable frames).

### Section 4 (H4, about 150 tool calls; after S0 merges): listener, control, routes, config, events
- **4a, `HearingConfig`** (`config_models/experience.py`, after S0's `MusicConfig`; docstring `"""AD-1378 (#1935) S1 -- the hearing faculty's worker and the listen_to_sound tool, off by default. The Captain's mute is runtime state in the crew profile, not config. ..."""`): `enabled: bool = False`; `crew_allowlist: list[str] = Field(default_factory=list)`; `python_path: str = "tools/hearing/venv/Scripts/python"` (no `.exe`; resolved by `resolve_executable_path`, as `MusicConfig.python_path` is, `experience.py:847`); `profile_path: str = "tools/hearing/hearing.json"`; `max_listen_seconds: float = Field(default=30.0, ge=1.0, le=60.0, allow_inf_nan=False)`. Two `field_validator`s apply `MusicConfig`'s rules with `hearing.` messages (`experience.py:858-885`): a path must be non-blank and free of NUL; a role must match `_ROLE_NAME`, must not be `is_secret_field_id`, and is listed once. Place the class after `MusicConfig` (which ends at `experience.py:885`). Add the import and `__all__` entry beside `MusicConfig` in `config_models/__init__.py` (`:46`, `:306`) and the import in `config.py` (`:52`). Put `hearing: HearingConfig = Field(default_factory=HearingConfig)  # AD-1378 S1 (#1935), off by default` on the line after `config.py:4030`. **Facade, measured at `60051d99` (revision 2i):** public_names 312, owned 299, incidental 13, own_models 230, field_definitions 1894, baseline names 312, baseline models 231. **After H4:** 313 / 300 / 13 / 231 / **1900** (5 fields plus `SystemConfig.hearing`; S0's comment counts the same way, `:1586`); baseline names 313, models 232; `--check` prints `names=313`. Update `tests/test_ad1270e1_config_facade.py:1531-1536`, `:1586-1587`, `:1593-1594` and `:1833-1834`, each with an `AD-1378 S1 (#1935)` comment. Edit `docs/development/config-facade-baseline.yaml` by hand, as S0's M4a did (`9df8b6b1`): `surface_counts` (expect `canonical_dump_leaves` 1897 to 1901, matching S0's +4), `canonical_dump_sha256`, the `names` row, the `HearingConfig` model block, and `SystemConfig`'s `schema_sha256` and `hearing` field row, each as the checker computes it. **Stop and report if any other delta appears.** In `docs/development/config-profiles.yaml`, add a `hearing.enabled` row after `music.enabled` (`:516-529`): `kind: product-feature`, `profiles: []`, `evidence_to_promote: tests/test_ad1378_s1_e2e.py::test_e2e_hearing_on_by_default_ezri_hears_an_open_a`, an `external_dependency` naming the operator-installed hearing worker (`scripts/hearing-fetch.ps1`) and an instrument input, and `requires: [dm_agentic.enabled]`. Re-measure the census block (`:15-26`, checked at `test_ad1185_config_profiles.py:866`): `boolean_fields_reachable` 448 to 449, `default_false` 227 to 228, `default_true` 221, `armed` 85, `never_armed` 142 to 143, and a new `measured_at_commit` note. Stop on any other delta. Regenerate `docs/development/config-reference.md` with `python scripts/gen_config_reference.py` (`test_config_reference_current.py:41`).
- **4b, `listener.py`:** `HearingListener(*, python_path, profile_path, worker_script="scripts/hearing_worker.py")`; `async listen(*, max_s, until, on_listening, on_captured) -> ListenOutcome`; `listening: bool` (a public property); `kill(reason: Literal["muted", "shutdown"]) -> None` (synchronous and non-blocking: it marks the outcome and kills the process; used by `HearingControl`); `close()` (synchronous, idempotent, never raises; kills a run in flight and removes its tempdir). One listen at a time: a second call answers `busy` at once. Deadline per D8. A protocol violation (an unparsable line, a wrong id, a failed decode, an event out of order) kills the worker and answers `failed`, with a bounded `repr` in a WARNING. **A process that ends without a reply** (R15): before its `listening` line, with exit 2, answers `host_unavailable` (nothing was opened: the preflight, a bad profile or a capture-package import; the stderr tail names which); after `listening`, with any exit code, answers `failed`. `kill` after the process has ended is a no-op (the ticket keeps the killer registered through the analysis, R11). The stderr tail (≤ 500 bytes) goes to the log only. **The callbacks run on the event loop:** the pipe reader hands each event to the loop with `loop.call_soon_threadsafe` (P17), so `HearingControl` always emits from the loop thread. `ListenOutcome(status, reply: ListenReply | None, ended_by, detail)`, with `LISTEN_STATUSES = ("ok", "busy", "cancelled", "muted", "shutdown", "timeout", "host_unavailable", "device_unavailable", "device_busy", "device_lost", "analysis_failed", "failed")`. **The launch:** the one `subprocess.Popen(...)` call sits directly in a synchronous method `HearingListener._spawn_sync`, run through the listener's executor, with `env=trusted_command_env()`. Add its row to `TRUSTED_ENV_SITES` in `tests/test_bf892_spawn_env_guard.py` (`:82-106`), in path order: after S0's `("src/probos/audio/expressive/host_client.py", "MusicHostClient._launch")` row (`:87`) and before `("src/probos/audio/tts/resident.py", "PiperWorker._spawn")` (`:88`):
  ```python
      ("src/probos/audio/hearing/listener.py", "HearingListener._spawn_sync"): (1, "the hearing worker: python -I scripts/hearing_worker.py --profile <hearing.json>, the listen request as one JSON line on stdin (AD-1378 S1)"),
  ```
  Without it `test_inventory_matches_the_code[trusted]` fails (`:495-503`). If the Builder names the method differently, the row uses the scope the scan reports. **Paths and stderr (revision 2i)** as `MusicHostClient._launch` does them (`host_client.py:40`, `:689-733`): `resolve_executable_path` and `anchor_install_path` from `probos.audio.tts.piper_backend`, a `tempfile.mkdtemp` directory, and `stderr.log` opened in it. **The AD-1346 censuses (both scan `src/probos` only, `ad1346_effect_census.py:253`):** (a) add to `tests/fixtures/ad1346_effect_census.py` after `:133`: `("src/probos/audio/hearing/listener.py", "HearingListener._spawn_sync"): (1, System(SHIP, "the operator's hearing worker (AD-1378 S1), a separate process the operator installed and runs under its own interpreter; one listen request on stdin")),`, and in `test_ad1346_admission_effect_census.py` change `:220` `System: 21` to `22` and `:223` `41` to `42`. (b) Add to `tests/fixtures/ad1346_file_write_census.py` after `:206`: `"src/probos/audio/hearing/listener.py": System(SHIP, "HearingListener opens a file in a temporary directory as the stderr of the hearing worker process and removes the directory when the listen ends or its launch fails: no audio, no text"),`, and in `test_ad1346_admission_file_write_census.py` change `:167` 74 to 75, `:169` `"System": 69` to `70`, and the `:170-189` name counter by exactly the listener's own calls (S0's client added `open` +1 and `rmtree` +2), with a comment. **Stop and report** if a count moves for any file other than `listener.py`. **SRP:** `HearingListener`, `HearingControl` and the tool class each stay at 15 direct methods or fewer and 500 body lines or fewer (`check_architecture_principles.py:187-188`). A new `srp-size` finding is decomposed, never added as a row: the baseline is sha-pinned (`test_ad1324_srp_layout.py:37`) and srp-size stays 92 (`test_ad1270b_architecture_fitness.py:1165-1169`).
- **4c, `control.py`:** `HearingControl(emit, *, profiles: ProfilePort, clock=time.time)`, where `ProfilePort` is a `Protocol` with `get(agent_id) -> Any | None` and `update(profile) -> None` (`ProfileStore` satisfies it). One private helper `_is_muted(agent_id) -> bool` reads the profile (5a-1, 5a-7) and is the only mute read. Public surface:
  - `muted(agent_id) -> bool`; `state(agent_id) -> HearingState` (frozen: `agent_id`, `muted`, `mute_changed_at`, `mute_durable`, `problem`, `listening`, `listen_id`, `listen_started_at`).
  - `set_muted(agent_id, muted: bool) -> MuteOutcome(changed: bool, durable: bool, changed_at)`, with the order and failure rules of 5a-6. **A mute with a listen in flight for that agent:** set the flag, call the registered killer with `"muted"`, call `end_listen(listen_id, "muted")` (emits `listening: false` if `listening: true` was emitted), write the profile, then emit `hearing_mute_changed`. Unmute emits `hearing_mute_changed` only after the write succeeds. A repeated mute or unmute changes nothing and emits nothing.
  - `begin_listen(agent_id, *, killer) -> ListenTicket | Literal["muted", "busy"]` (no await inside: the mute re-check and the registration are one step); `mark_listening(listen_id, *, input_label, channel, started_at)`; `end_listen(listen_id, ended_by)`. Each emits at most once per transition; `end_listen` is idempotent; `mark_listening` after `end_listen` is ignored.
  - **`finish_listen(listen_id) -> bool` (R11).** The ticket lives from `begin_listen` until `finish_listen`, not until `end_listen`: `end_listen` ends only the listening state and its event. While the ticket lives, the agent is `busy` to a second `begin_listen`, its killer stays registered, and **`set_muted(agent_id, True)` sets the ticket's mute latch** (then calls the killer with `"muted"`, a no-op if the worker has exited, and `end_listen(listen_id, "muted")`, which emits nothing if the listening state already ended). **An unmute never clears the latch.** `finish_listen` returns the latch, releases the ticket and the killer, and emits nothing; a second call, or a call with an unknown id, returns False. `close()` calls the killer with `"shutdown"` for a live ticket, whether or not the listening state has ended.
  - `close()`: for a listen in flight, calls the killer with `"shutdown"` and `end_listen(…, "shutdown")`. It never changes a mute.
  It never touches the listener except through the killer the tool passes for the duration of a listen (`begin_listen` to `finish_listen`).
- **4d, `routers/hearing.py`** (prefix `/api/hearing`, every route `dependencies=[Depends(require_crew_scope)]`):
  - `GET /state` → `{"agents": [{"agent_id", "agent_type", "callsign", "hearing": "on" | "muted", "muted", "mute_changed_at": ISO | null, "mute_durable", "problem": null | "profile_missing", "listening", "listen_id", "listen_started_at"}], "input": {"label", "device" | "clip", "channel"} | null, "input_problem"?: str}`, one entry per crew agent whose type is on `hearing.crew_allowlist`. `input` is read from the profile without opening anything (S1-H uses `device` for the speech-mic guard); a missing or invalid profile gives `input: null` and `input_problem`.
  - `POST /{agent_id}/mute` and `POST /{agent_id}/unmute` (no body) → 200 `{"agent_id", "muted", "changed", "changed_at", "durable"}`; 503 `{"detail": {"code": "mute_not_durable", "applied_until_restart": true}}` (mute applied in memory, not written); 503 `mute_store_write_failed` (unmute not written; still muted); 404 `profile_not_found` (unmute only, 5a-7).
  - Every route: 503 `hearing_unavailable` when `runtime.hearing_control` is absent (hearing disabled); 404 `agent_not_found` (resolve slot ids as `agent_stop._slot_id` does: through `identity_registry.resolve_slot_id`); 422 `not_enabled_for_agent` when the agent's type is not on `hearing.crew_allowlist`. The routes emit nothing themselves.
  - **The error body (R17):** every refusal answers `{"detail": "<code>"}`, or `{"detail": {"code": "<code>", ...}}` when it carries fields (`mute_not_durable` above). S1-H reads `detail` or `detail.code`. **The id (R18):** `agent_id` in `GET /state`, the mute routes and both events is the runtime agent id (the key the HXI's agent map uses), never a certificate UUID or DID.
- **4e, `api.py`:** import `hearing as hearing_router` after `agent_stop as agent_stop_router` (`:302`) and add `hearing_router` to the loop after `:348`.
- **4f, events:** Section 0, with both declarations and the counts they move (revision 2i; both are routed DURABLE members, as `SECRET_MASKED` was). `test_ad1195_event_persistence_contract.py`: `:448` docstring and `:460` `(390, 42, 348)` to `(392, 44, 348)`; `:595` 390 to 392. `test_ad1195_durable_event_seam.py:330-334`: 390 to 392, `ROUTED_VALUES` 30 to 32, `(30, 360)` to `(32, 360)`, DURABLE 38 to 40. `test_ad1195_durable_producers.py`: `:163` 30 to 32, `:173` 38 to 40, and in `_PRODUCER_FILES` (`:35-70`) add `"HEARING_MUTE_CHANGED": ("audio/hearing/control.py",),` and `"HEARING_LISTENING_CHANGED": ("audio/hearing/control.py",),`. PROD-1 (`:145-155`) looks for a call whose name contains `emit` and whose first argument is the member, so write `self._emit(EventType.HEARING_MUTE_CHANGED, {...})` with the member literal. Comment each change; stop on any other count change.
- **4g, `crew_profile.py`:** the two fields and the fail-closed `from_dict` (5a-1). Run the existing perception and profile tests unchanged.
- **4h, `scripts/hearing_smoke.py --listen [--max S]`:** one listen through `HearingListener`, as the tool would, printing the result. It bypasses the mute (it is the Captain's own operator command, run by him) and says so in its output.
- **4i, the G-H3 retake (revision 2f, D-H3-4; on the vessel PC):** through `--listen` on the real WASAPI endpoint (the listener holds stdin open, so this is also the first live run of H3b's reader), spawn to `listening` with the device open and a 60-s capture, one run each quiet, loaded and with a cold numba cache. Set `ANALYSIS_MARGIN_S` by D8's retake rule (never below 20; above 45 s is stop-and-report) and record the numbers on #1935.
- Exit: `pytest tests/test_ad1378_s1_listener.py tests/test_ad1378_s1_control.py tests/test_bf892_spawn_env_guard.py tests/test_ad1346_admission_effect_census.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1195_event_persistence_contract.py tests/test_ad1195_durable_event_seam.py tests/test_ad1195_durable_producers.py tests/test_ad1270e1_config_facade.py tests/test_ad1185_config_profiles.py tests/test_config_reference_current.py tests/test_ad1378_s0_config.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1324_srp_layout.py tests/test_ad742c_per_agent_camera.py tests/test_ad746_source_binding.py tests/test_ad733c5_per_agent_engagement.py -q -n 0`, an import of `probos.events` (the declaration check runs at import), plus the facade checkers.

### Section 5 (H5, about 170 tool calls; after S0 merges): the tool, wiring, the seam tests
- **5a.** `tools/hearing_tool.py` per section 8; each note in the `heard` result carries `timed_by` beside `onset` (revision 2f, R37). Export `HEARING_TOOL_ID`, `HEARING_WITHHELD_CONTEXT_KEYS`, `HEARING_ON_NOTE`, `HEARING_MUTED_NOTE` and `hearing_state_note`.
- **5b, `cognitive/agentic_dispatch.py`:** its own block after S0's `synth_ids` block (`agentic_dispatch.py:3314-3369`; before `owned_steps_ids` at `:3371`), in S0's shape (revision 2i). **Outer condition:** `hearing.enabled is True`, `plan_mode_tool_ids is None`, `confinement is None`, `registry is not None`, and both `runtime.hearing_control` and `runtime.hearing_listener` not None (read with `getattr`). **Inner condition,** S0's positive provenance (`:3338-3346`): `not HEARING_WITHHELD_CONTEXT_KEYS.intersection(_context)`, `DISPATCHED_WORK_ITEM_RUN.get() is not True`, a non-empty `agent_id` with `CAPTAIN_CONVERSATION_AGENT.get() == agent_id`, the agent's type on `hearing.crew_allowlist`, and `await in_conversation_thread(runtime, agent_id, thread_id)` imported from `probos.tools.conversation_scope` (D-H5-1). Register idempotently (`provider="AD-1378"`) and set `hearing_ids = [HEARING_TOOL_ID]`: the constant, never a literal list, because `test_ad1156_plan_execute_mode.py:936-950` scans `_ids = ["..."]`. Clear it again when `registry.check_permission(agent_id, HEARING_TOOL_ID, ToolPermission.READ, agent_department=department, agent_rank=rank)` is False (`:3355-3362`). Any exception logs a WARNING and leaves `[]`. Add `"listen_to_sound"` to `_BLOCK_ONLY_TOOL_IDS` (`:157-159`; extend its comment to name `hearing_tool.HEARING_TOOL_ID`), so a `crew_grant_tool` grant never adds it (`:3138`). The block also computes the run's note, `hearing_state_note(runtime.hearing_control.muted(agent_id))`. `*hearing_ids,` after `*synth_ids,`. Never in `PLAN_MODE_TOOL_IDS`, `ROUTINE_TOOL_IDS`, `ELEVATED_TOOL_IDS` or `PARALLEL_SAFE_TOOL_IDS`. **The offer note:** extract the description-appending part of `_announce_shared_session` (`:785-809`) into `_append_offer_note(definition, note, *, warning: str) -> dict` (a new definition; the same warning shape when the function block is missing) and have `_announce_shared_session` call it, passing its current warning text verbatim (its tests assert `"AD-1163"` in the log, `test_ad1163_shared_session_announcement.py:141`, `:175`), behaviour unchanged (`tests/test_ad1163_shared_session_announcement.py` passes unchanged). In the offer loop (`:3824-3838`), `if tid == HEARING_TOOL_ID and hearing_note is not None: definition = _append_offer_note(definition, hearing_note)`; and keep the hearing definition out of manifest deferral when it carries the note, as the announced browser is (`:3841-3847`): the `keep_full` condition gains `or (tid == HEARING_TOOL_ID and hearing_note is not None)`, so the note reaches the model. **Collision re-check first**, exactly as S0's 5c (`git fetch origin`; `git log --oneline HEAD..origin/main -- src/probos/cognitive/agentic_dispatch.py`; open PRs touching it; BF-1015's status); re-anchor if needed and record the base SHA in the commit message.
- **5c, `startup/finalize.py`:** `_wire_hearing(*, runtime, config)` on the line after `_wire_music(runtime=runtime, config=config)` (`finalize.py:4286`); define it after `_wire_music` (`:252-288`). When `hearing.enabled`: build `HearingListener` and `HearingControl` (its `emit` is `runtime.emit_event`; its `profiles` is `runtime.profile_store`, already loaded, 5a-2), set `runtime.hearing_listener` and `runtime.hearing_control`; one INFO line per allowlisted type naming its callsign and its state ("hearing on", or "hearing muted since <time>", or "profile missing: treated as muted"). When disabled, both are `None`. It starts nothing.
- **5d, `startup/shutdown.py`:** `_close_hearing(runtime)` on the line after `_close_music_host(runtime)`: `control.close()`, then `listener.close()`. The mute is not touched; `ProfileStore` is closed where it is today.
- **5e, `audio/expressive/host_client.py`:** `@property def playing(self) -> bool` returning `self._job_lock.locked()`, with a docstring ("True while a play or probe holds the host; never blocks, never spawns"). Nothing else in S0's files changes. **Revision 2i:** `MusicHostClient` goes from 24 to 25 direct methods and its span from 467 to about 472 lines (under 500); its debt row's trigger stays `methods` (`architecture-baseline.yaml:323-330`); stop if the checker reports `lines`.
- Exit: `pytest tests/test_ad1378_s1_hearing_tool.py tests/test_ad1378_s1_e2e.py tests/test_ad1378_s1_boundaries.py tests/test_ad1378_s0_synth_tool.py tests/test_ad1378_s0_host_client.py tests/test_ad1163_shared_session_announcement.py tests/test_bf690_browser_offer_schema.py tests/test_ad1229_message_receipts.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1356_s2_tool_effect_table.py tests/test_ad1378_s0_e2e.py tests/test_ad1378_s0_turn_provenance.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1324_srp_layout.py -q -n 0`.

### Section 6 (H6, about 70 tool calls; after S0 merges): licences, the faculty page, trackers
- `THIRD_PARTY_LICENSES.md`: the entry "Hearing worker: librosa and its dependencies, sounddevice, PortAudio, numpy (AD-1378 S1)", in the shape of S0's "Music host" entry (`THIRD_PARTY_LICENSES.md:185-191`), placed after it, with its posture-sentence form ("no module under `src/probos` imports ..."; `python -I`; a venv that cannot import `probos`) and the versions from H3's `pins.txt` (revision 2i; these may differ from the music host's sounddevice 0.5.6 and numpy 2.5.5), with section 3's posture and `pins.txt`'s versions, **all 27 packages** including certifi (MPL-2.0) and the others section 3 lists (R27).
- `docs/architecture/hearing.md`: section 4's table and lists, the segmentation constants **quoted by name** (revision 2f, R38: `START_REACH_S`, `REATTACK_RISE_DB`, `REATTACK_BEFORE_S`, `REATTACK_AFTER_S` beside `ONSET_REACH_HOPS` and the rest, with the split, start and end rules and what `timed_by` means), section 7's table, the stereo-device guidance, the privacy model (on by default for an enabled crew member, the Captain's persistent mute, what she is told, the indicator, no storage), and how to read a result. Modelled on `docs/architecture/self-perception-framing.md` and S0's `expressive-output.md`. `mkdocs.yml`: `- Hearing: architecture/hearing.md` after S0's Expressive Output line.
- `docs/research/reference-projects.md` (revision 2i): three rows in "Speech and voice (interval: 180 days)" after S0's Windows MIDI Services row (`:86`), columns `| Project | Last reviewed | Depth | Where recorded |`: librosa, libf0 and aubio, each Last reviewed 2026-11-29 with Depth `checked`. The file's only depths are absorption, checked, passing and never (`:15-19`), so the outcome goes in *Where recorded*: libf0 considered, not adopted; aubio rejected (GPL-3.0); each citing the S1 contract section that decided it.
- Trackers: section 18.

## 12. Tests (no hardware in CI)

| File | Named tests (at minimum) |
|---|---|
| `test_ad1378_s1_protocol.py` (H1) | `test_encode_listen_bounds_and_nulls`, `test_decode_events_then_reply_in_order`, `test_decode_refuses_wrong_id_version_or_types`, `test_bool_is_not_a_number`, `test_frame_arrays_equal_length_and_capped`, `test_unknown_reply_fields_never_reach_the_result`, `test_reply_carries_no_samples`, `test_refusal_needs_code_and_detail`, `test_line_over_one_mib_refused`; H12-a: `test_reply_window_carries_the_gate`, `test_decode_refuses_a_missing_or_out_of_range_gate` |
| `test_ad1378_s1_features.py` (H1) | `test_open_string_is_one_note_with_its_cents`, `test_cents_sign_sharp_is_positive`, `test_note_names_match_pitch_number`, `test_rebowed_notes_split_on_energy_onsets`, `test_slurred_change_splits_on_pitch`, `test_short_blips_are_not_notes`, `test_note_pitch_ignores_attack_and_release`, `test_gap_starts_a_new_phrase`, `test_silence_gives_no_phrase`, `test_level_is_median_rms`, `test_module_imports_stdlib_only`; H3b (revision 2f): the eleven fixture tests of Section 3b, and `test_rebowed_notes_split_on_energy_onsets`, `test_onset_within_one_hop_starts_the_note`, `test_onset_reach_tolerates_float_noise`, `test_energy_wins_over_pitch_on_the_same_frame` updated |
| `test_ad1378_s1_compare.py` (H1) | `test_identical_phrase_matches_with_zero_errors`, `test_errors_are_attempt_minus_model`, `test_alignment_uses_first_onsets`, `test_onset_window_bounds_matches`, `test_missed_and_extra_notes_listed`, `test_wrong_pitch_still_matches_in_time`, `test_deterministic_tie_break`, `test_s0_note_satisfies_noteref` (a dataclass with S0's three fields, no S0 import), `test_as_record_is_plain_json` |
| `test_ad1378_s1_worker.py` (H2; H3 adds the importorskip set) | `test_worker_imports_no_probos_and_only_stdlib_at_module_level` (AST), `test_profile_refuses_unknown_keys_and_names_the_key`, `test_profile_clip_or_device_form`, `test_device_lookup_exact_name_among_inputs_only`, `test_channel_one_only_never_a_mix`, `test_stream_opens_every_endpoint_channel`, `test_phrase_gate_needs_sound_first`, `test_phrase_gate_ends_after_the_gap`, `test_frame_params_by_rate`, `test_refine_pitch_accepts_within_50_cents_only`, `test_reply_rounding_floor_and_caps`, `test_capture_clip_refuses_a_path_outside_clips`; H12-a: `test_reply_echoes_the_profile_gate`, `test_missing_analysis_package_exits_2_before_the_input_opens`, `test_invalid_rate_at_open_is_unsupported_other_failures_busy`, `test_fake_worker_reply_delay_is_killable` (and `test_channel_one_only_never_a_mix` rewritten to drive the production callback, #20); importorskip: `test_pyin_selftest_tones_within_two_cents`, `test_onsets_selftest_within_25_ms` (extended in H3b to the -70 dBFS cases); H3b (revision 2f): the six `stdin_reader` tests of Section 3b and `test_open_pipe_watch_lets_a_native_import_finish` (`skipif not win32`) |
| `test_ad1378_s1_listener.py` (H4) | `test_listening_callback_comes_from_the_worker_line`, `test_captured_callback_before_the_reply`, `test_callbacks_delivered_on_the_event_loop`, `test_deadline_kills_and_answers_timeout`, `test_crash_before_captured_is_failed_and_end_listen_runs`, `test_kill_discards_the_capture`, `test_kill_reason_is_the_outcome_status` (`muted`, `shutdown`), `test_second_listen_is_busy`, `test_cancelled_caller_kills_and_reraises`, `test_stderr_tail_only_in_the_log`, `test_runs_off_the_event_loop_and_voice_executor`, `test_close_is_idempotent`, `test_missing_python_is_host_unavailable`, `test_exit_2_before_listening_is_host_unavailable_after_is_failed` (R15) |
| `test_ad1378_s1_control.py` (H4) | `test_on_by_default_for_a_legacy_profile`, `test_mute_value_parse_fails_closed` (parametrised: `True`, `"false"`, `1`, `None` read as muted; a missing key reads as on), `test_missing_profile_reads_as_muted_and_unmute_is_404`, `test_mute_persists_across_a_new_profile_store` (a second `ProfileStore` on the same temporary `crew_profiles.db` reads muted), `test_mute_and_unmute_emit_once_each_and_repeat_is_silent`, `test_mute_kills_listen_in_flight_and_ends_it_once` (events in order: `listening: false` with `ended_by: "muted"`, then `hearing_mute_changed`), `test_mute_write_failure_stays_muted_and_reports_not_durable`, `test_unmute_write_failure_stays_muted_and_emits_nothing`, `test_begin_listen_refuses_while_muted`, `test_listening_true_then_false_once_each`, `test_listening_after_end_is_ignored`, `test_killed_before_listening_emits_nothing`, `test_close_ends_listen_with_shutdown_and_keeps_the_mute`, `test_single_emission_owner` (the routes emit nothing; count events), `test_hearing_events_declared_durable`, `test_routes_require_crew_scope`, `test_route_404_422_503`, `test_get_state_matches_the_last_events` (snapshot and live parity), `test_get_reports_input_without_opening_it`, **`test_state_shape_matches_the_hxi_fixture`** (R20: the key sets of a real `GET /state` answer, of an agent entry and of `input` equal those of `ui/src/__tests__/fixtures/ad1378/hearing-state.json`, and the keys of the mute 200 answer equal those of `hearing-mute-200.json`); R11: `test_mute_after_captured_latches_and_kills_the_analysis` (begin, `mark_listening`, `end_listen("phrase_end")`, then a mute: the killer is called with `"muted"`, no second listening event, `finish_listen` is True), `test_mute_then_unmute_during_a_listen_still_discards`, `test_finish_listen_without_a_mute_is_false`, `test_busy_until_finish_listen_then_free_and_idempotent`, `test_close_kills_a_ticket_whose_listening_already_ended` |
| `test_ad1378_s1_hearing_tool.py` (H5) | `test_absent_when_disabled_or_not_allowlisted`, `test_absent_in_plan_mode_confinement_and_child_runs`, `test_offered_while_muted`, `test_invoke_rechecks_allowlist`, `test_refuses_outside_a_chat_thread`, `test_refuses_while_muted_and_reads_nothing` (the fake worker's `--record` file is never written), `test_refuses_busy_while_the_instrument_plays`, `test_status_maps_to_result` (parametrised over section 8), `test_every_result_states_hearing_and_input_read` (parametrised over every status), `test_description_notes_and_messages_pinned`, `test_offer_note_states_on_or_muted` (the offered definition), `test_offer_note_survives_manifest_deferral`, `test_notes_and_messages_do_not_read_as_a_capability_gap` (`_CAPABILITY_GAP_RE`), `test_result_caps_and_truncated`, `test_writes_nothing`, `test_music_host_playing_property_tracks_the_job_lock` (S0's fake music-host worker); revision 2i: `test_hearing_tool_is_block_only_so_a_grant_never_adds_it`, `test_refuses_a_granted_call_from_a_child_or_work_item_run`, `test_listens_when_music_is_off`; R11: `test_mute_after_the_reply_before_the_result_discards` (a stub listener calls `on_captured`, yields to the loop while the test mutes, then returns `ok` with the open-A reply: `muted_while_listening`, no `phrases` or `window`, `input_read: true`); R12: `test_segment_gets_the_gate_from_the_reply` (a reply with `gate_dbfs` -30 and frames at -35 dB: those frames are not stable; a stubbed constant would pass -45) |
| `test_ad1378_s1_e2e.py` (H5; crosses the seams) | `test_e2e_hearing_on_by_default_ezri_hears_an_open_a` (enabled config → `GET` shows on → offer with the on note → tool → fake worker with the open-A track → result `A4`, `-3` cents, `hearing: "on"` → events `listening` true then false in order → `GET` matches the last event); **`test_captains_speech_reaches_ezri_as_speech_while_he_plays`**; **`test_violin_never_appears_in_the_transcript`** (server form: the thread holds only the Captain's message after a listen; nothing in the transcript path); `test_muting_mid_listen_kills_discards_and_tells_her` (mute route during the fake worker's hold → result `muted_while_listening`, no numbers, `GET` muted); `test_e2e_mute_route_then_offer_says_muted_and_nothing_spawns`; `test_e2e_worker_crash_leaves_runtime_running_and_agent_told`; R11: `test_e2e_mute_during_analysis_kills_and_discards` (the fake worker with `--reply-delay 2`; the mute route after the `captured` event: the worker process is killed, the result is `muted_while_listening` with no numbers, the listening events are true then false once with `ended_by: "phrase_end"`, `GET` shows muted) |
| `test_ad1378_s1_boundaries.py` (H5) | `test_hearing_faculty_imports_no_expressive_skill_voice_router_or_cognitive` (AST), `test_no_src_module_imports_audio_or_dsp_packages` (librosa, numba, llvmlite, scipy.signal, soundfile, soxr, sounddevice, aubio, essentia, pedalboard), `test_expressive_faculty_imports_no_hearing`, `test_hearing_tool_imports_no_s0_module` (revision 2i, AST: no `probos.audio.expressive`, `probos.skills.violin` or `probos.tools.synth_phrase_tool`) |
| `test_bf892_spawn_env_guard.py` (existing, H4) | `test_inventory_matches_the_code[trusted]` passes with the new row |

**Tests that must not change:** every `tests/test_ad1378_s0_*.py` (S0's tool tests pass unchanged even if section 8 step 3 moves the thread check), `test_ad1163_shared_session_announcement.py`, `test_bf690_browser_offer_schema.py`, `test_ad742c_per_agent_camera.py`, `test_ad746_source_binding.py`, `test_ad733c5_per_agent_engagement.py`, `test_ad1229_message_receipts.py`, `test_ad1156_plan_execute_mode.py`, `test_ad1356_s2_tool_effect_table.py`, every `tests/test_ad738g_*.py`. Only these change, each with an `AD-1378 S1 (#1935)` comment (revision 2i): the facade counts; one `test_bf892_spawn_env_guard.py` row; one row each in the two `tests/fixtures/ad1346_*_census.py` fixtures and their counts; the EventType, routed and durable counts in the three `test_ad1195_*` files and two `_PRODUCER_FILES` rows.

**The Captain's third test, `test_quiet_acoustic_sound_of_an_electric_violin_reaching_the_brio_is_not_transcribed`, has no honest CI form** (section 7, S-3); it is G-H8c. Its UI filter cases are S1-H's.

**Focused gates (`-n 0`; set `PYTHONPATH` to the worktree's `src`, since the venv's editable install maps `probos` to `D:\ProbOS\src`):** per section 11. **The broad gate runs once** for S1, by the orchestrator: `scripts/run_test_gate.py --label ad-1378-s1 --receipt logs/gates/ad-1378-s1.receipt.json`.

## 13. Milestones, budgets and the review plan

| M | Content | Budget (tool calls) | Needs | Exit |
|---|---|---|---|---|
| H1 | pure faculty: protocol, features, compare | 130 | nothing | H1 gate |
| H2 | worker, fake worker | 150 | nothing | H2 gate |
| H12-a | revision 2a's amendment to H1 and H2 (section 11) | 60 | H1, H2 built | H1 and H2 gates; the rows of section 11's H12-a list |
| H3 | installer, smoke (without `--listen`), G-H1 to G-H5 | 115 | the vessel PC; the spike's scratch pedalboard venv for G-H4; A5 (approved) for G-H5 | gate table (G-H2 and G-H4 recorded as measured FAIL, revision 2f), `pins.txt`, `ANALYSIS_MARGIN_S` |
| H3b | revision 2f: `stdin_reader` and the open-pipe regression test; onset-timed segmentation, the RMS-confirmed split, `timed_by`; two -70 dBFS self-test cases; G-H2 and G-H4 re-measured (Section 3b) | 90 | H3 committed; the vessel PC and `G:\speech-hearing-h3`; the scratch pedalboard venv for the vibrato clip | Section 3b's exit |
| H4 | listener, control, routes, config, events and declarations, the profile fields, the spawn row, `--listen`, the G-H3 retake (4i) | 150 | S0 merged (config files); H3b | H4 gate, checker counts |
| H5 | tool, dispatch block and offer note, wiring, `playing`, e2e | 170 | S0 merged; H4 | H5 gate, 5b re-check output |
| H6 | licences, `hearing.md`, rows, trackers | 70 | S0 merged; H3's pins | link check of the new page |

**Total about 935 tool calls** (revision 2: 785; revision 2a adds H12-a's 60; H4 and H5 absorb R11 and R15 inside their budgets, about +10 between them; revision 2f adds H3b's 90). H4 loses the sessions' expiry, minutes and two config fields and gains the profile fields, the failure rules, the event declarations, the spawn row and `--listen`: about even. H5 gains the offer note and its refactor (+10). **Order (a DAG):** H1 ∥ H2 → H3 (needs H1's `features` and H2's worker) → **H3b (revision 2f)** → [S0 merges; merge `origin/main` into the S1 branch] → H4 → H5 → H6. H1 to H3 live on `feat/ad-1378-s1-hearing-<date>`, branched from `origin/main`, and touch only new files, so they cannot collide with S0's branch. One PR for S1.

**Review plan** (the GPT-6.1 Sol Diff Reviewer, delegated by the orchestrator):

| Candidate | Content | Kind |
|---|---|---|
| K1 | H1 + H2 + H12-a, frozen after H12-a | Round 1 (the wire contract both sides share, including `window.gate_dbfs`), then deltas |
| K2 | H3 | Round 1; property: nothing writes audio except `--capture-clip`, and nothing plays sound |
| K2b | H3b (revision 2f) | Round 1. Properties: no thread blocks in a read of an inherited Windows pipe while the process can run anything else; end of stdin still sets `stop`; no onset splits a note without the RMS rise; notes never overlap and no `dur_s` is zero or negative; pitch (G-H1) unchanged. Consumers: H4's listener (holds stdin open), the smoke's `--selftest` grading |
| K3 | H4 | Round 1, **high risk** (the mute is a privacy control; consumers: `ProfileStore` and its other writers, `event_persistence.assert_complete`, the spawn inventory, the facade checkers, `require_crew_scope`, `emit_event`). Properties: a mute is never lost or reversed by a failure; nothing opens the input while muted; only `HearingControl` emits |
| K4 | H5 | Round 1, **high risk** (privacy, the offer conditions and note, S0's surfaces, AD-1163's refactor); also run the Copilot Diff Reviewer if the main session is Claude |
| K5 | H6 | Delta-sized; docs and licences |

**Section audit (the Builder ticks each):** sections 6 and 9 → H1 and H2 tests; section 3 and G-H1 to G-H5 → H3's table and pins; D10, D11, 5a, Section 0 and the spawn row → H4 tests; sections 7 and 8, D3, D12, D13, D17 and 5b → H5 tests; section 4 → `hearing.md` and the pinned `bandwidth` sentence.

**Mutation rows** (one at a time on the frozen candidate, each restored byte for byte; one campaign of record per candidate):

| # | Mutant | Must fail |
|---|---|---|
| Y1 | Make `HearingControl._is_muted` return False | `test_begin_listen_refuses_while_muted`, `test_refuses_while_muted_and_reads_nothing` |
| Y2 | Drop the allowlist condition from the 5b block | `test_absent_when_disabled_or_not_allowlisted` |
| Y3 | Drop the invoke-time allowlist re-check | `test_invoke_rechecks_allowlist` |
| Y4 | Drop the `music_host.playing` check | `test_refuses_busy_while_the_instrument_plays` |
| Y5 | Emit `listening: true` at spawn instead of on the worker's line | `test_listening_callback_comes_from_the_worker_line` |
| Y6 | Mute without calling the killer | `test_mute_kills_listen_in_flight_and_ends_it_once`, `test_muting_mid_listen_kills_discards_and_tells_her` |
| Y7 | Keep column 1 (device channel 2), in `channel_index` (revision 2a: production code, not a test-only helper) | `test_channel_one_only_never_a_mix`, `test_stream_opens_every_endpoint_channel` |
| Y8 | Average the channels, in `_Recorder.on_block` | `test_channel_one_only_never_a_mix`, `test_stream_opens_every_endpoint_channel` |
| Y9 | Open only `channel` channels | `test_stream_opens_every_endpoint_channel` |
| Y10 | Set `MIN_NOTE_S` to 0 | `test_short_blips_are_not_notes` |
| Y11 | Include attack frames in the note's pitch | `test_note_pitch_ignores_attack_and_release` |
| Y12 | Flip the cents sign | `test_cents_sign_sharp_is_positive` |
| Y13 | Let `compare_attempt` match beyond the onset window | `test_onset_window_bounds_matches` |
| Y14 | Compute errors as model minus attempt | `test_errors_are_attempt_minus_model` |
| Y15 | Pass unknown reply fields through to the result | `test_unknown_reply_fields_never_reach_the_result` |
| Y16 | Write the result into the thread | `test_writes_nothing`, `test_violin_never_appears_in_the_transcript` |
| Y17 | Change one word of `DESCRIPTION`, an offer note, a pinned message or the `bandwidth` sentence | `test_description_notes_and_messages_pinned` |
| Y18 | Import librosa at the worker's module level | `test_worker_imports_no_probos_and_only_stdlib_at_module_level` |
| Y19 | Import `probos.voice` from `probos.audio.hearing` | `test_hearing_faculty_imports_no_expressive_skill_voice_router_or_cognitive` |
| Y20 | Parse `hearing_muted` with `value is True` (a non-bool reads as on) | `test_mute_value_parse_fails_closed` |
| Y21 | Emit from the route as well | `test_single_emission_owner` |
| Y22 | Drop the deadline | `test_deadline_kills_and_answers_timeout` |
| Y23 | Accept YIN within 500 cents | `test_refine_pitch_accepts_within_50_cents_only` |
| Y24 | End the phrase before any sound | `test_phrase_gate_needs_sound_first` |
| Y25 | Match the device name among output devices too | `test_device_lookup_exact_name_among_inputs_only` |
| Y26 | Skip the profile write on a mute | `test_mute_persists_across_a_new_profile_store` |
| Y27 | On an unmute write failure, leave the flag unmuted | `test_unmute_write_failure_stays_muted_and_emits_nothing` |
| Y28 | Omit `hearing` from a refusal result | `test_every_result_states_hearing_and_input_read` |
| Y29 | Drop the offer note | `test_offer_note_states_on_or_muted` |
| Y30 | Call the listener's callbacks from the reader thread | `test_callbacks_delivered_on_the_event_loop` |
| Y31 | (H12-a) The worker echoes `DEFAULT_SOUND_DBFS` instead of the profile's gate | `test_reply_echoes_the_profile_gate` |
| Y32 | (H12-a) The decoder accepts any finite `gate_dbfs` | `test_decode_refuses_a_missing_or_out_of_range_gate` |
| Y33 | (H5) The tool passes a constant -45 to `segment` | `test_segment_gets_the_gate_from_the_reply` |
| Y34 | (H4/H5) `finish_listen` always returns False | `test_mute_after_captured_latches_and_kills_the_analysis`, `test_mute_after_the_reply_before_the_result_discards`, `test_e2e_mute_during_analysis_kills_and_discards` |
| Y35 | (H4) Release the ticket and its killer in `end_listen` | `test_mute_after_captured_latches_and_kills_the_analysis`, `test_e2e_mute_during_analysis_kills_and_discards` |
| Y36 | (H4) Clear the latch on unmute | `test_mute_then_unmute_during_a_listen_still_discards` |
| Y37 | (H12-a) Run the analysis preflight after `capture_loader`, or drop it from `main` | `test_missing_analysis_package_exits_2_before_the_input_opens` |
| Y38 | (H12-a) Map every open failure to `device_busy` | `test_invalid_rate_at_open_is_unsupported_other_failures_busy` |
| Y39 | (H3b) Turn the poll back into a blocking `os.read` on a Windows pipe | `test_open_pipe_watch_lets_a_native_import_finish` (on its timeout), `test_stdin_reader_never_reads_an_empty_pipe` |
| Y40 | (H3b) Drop the error-109 branch | `test_stdin_reader_broken_pipe_is_end_of_input_and_stops_the_watch`, `test_stdin_reader_polls_a_real_pipe_and_sees_it_close` (the subprocess regression does not see it: H3b-1's build and review) |
| Y41 | (H3b) Split on any unused onset, without the RMS test | `test_held_tone_with_ripple_and_onsets_is_one_note`, `test_reattack_rise_threshold_is_inclusive_at_0_8_db` |
| Y42 | (H3b) Start every note at its first stable frame (ignore `t*`) | `test_onset_before_the_first_stable_frame_times_the_note`, `test_slur_with_an_onset_starts_at_the_onset_without_overlap` |
| Y43 | (H3b) Make the rise test exclusive (`>`) | `test_reattack_rise_threshold_is_inclusive_at_0_8_db` |
| Y44 | (H3b-2, revision 2g) Drop the survival test (a split may leave a short note) | `test_onset_at_a_dying_tail_does_not_split_or_rob_the_next_note` |
| Y45 | (H3b-2) Survival test as "the next `n` frames are all stable" | `test_reattack_split_survives_a_one_frame_dropout` |
| Y46 | (H3b-2) Drop the gate qualification (a lead-in noise onset times the start) | `test_lead_in_noise_onset_below_the_gate_does_not_time_the_start` |
| Y47 | (H3b-2) Time an energy start at the frame, not at its confirming onset | `test_energy_start_is_at_its_confirming_onset` |
| Y48 | (H3b-2) A dropped note keeps the onsets its start marked used | `test_dropped_blip_releases_its_onset` |
| Y49 | (H3b-2) `prev` is the unmerged span, not the kept note | `test_prev_is_the_merged_note` |
| Y50 | (H3b-2, revision 2h) The survival test follows the gap rule only (2g's) | `test_legato_change_after_a_dropout_starts_at_its_onset`, `test_survival_test_agrees_with_the_scan` |
| Y51 | (H3b-2, 2h) "Off pitch" in the survival test is measured from `pitch[k]`, not the running median | `test_survival_test_agrees_with_the_scan` |
| Y52 | (H3b-2, 2h) The survival test does not flush pending frames at a non-stable frame | `test_survival_test_agrees_with_the_scan` |
| Y53 | (H3b-2, 2h) Drop the slack at the window's `hi` | `test_onset_on_a_window_edge_is_inside_under_any_rounding[hi-round]`, `[hi-ceil]` |
| Y54 | (H3b-2, 2h) Drop the slack at the window's `lo` (inclusive, no slack) | `test_onset_on_a_window_edge_is_inside_under_any_rounding[lo-floor]`, `test_legato_onset_one_hop_before_the_old_notes_last_frame_times_the_new_note` |
| Y55 | (H3b-2, 2h) The window's `lo` exclusive (`bisect_right(lo + slack)`) | the same two, every convention |
| Y56 | (H3b-2, 2h) Drop the slack from `confirming`'s reach | `test_onset_on_a_window_edge_is_inside_under_any_rounding[reach-floor]` (the high side of the reach is close to equivalent: a split missed at `k` because of rounding happens at `k+1` with the same onset and the same `start_s`; its killer is the low side, the dropout case) |
| Y57 | (H3b-2, 2h) `ONSET_TIME_SLACK_S` below the rounding step (5e-5) | the floor and ceil cases of both edge tests |
| Y58 | (H5, revision 2i) Drop `listen_to_sound` from `_BLOCK_ONLY_TOOL_IDS` | `test_hearing_tool_is_block_only_so_a_grant_never_adds_it` |
| Y59 | (H5, 2i) Drop the invoke-time provenance check (step 3) | `test_refuses_a_granted_call_from_a_child_or_work_item_run` |

Re-run Y44, Y45 and every Y row whose site was the pitch branch of `_scan` or `_off_pitch`, because those sites move into `_extend` (revision 2h).

## 14. S1-H, the HXI lane's part (an interface for the lane's own slice; `ui/` only)

Needed **before the live check** (section 15, step 5 onward). This contract does not build it; it fixes what the backend gives it.

**The backend surface:**

| Kind | Name | Payload or answer |
|---|---|---|
| route | `GET /api/hearing/state` | 4d. 503 `hearing_unavailable` while hearing is disabled. |
| route | `POST /api/hearing/{agent_id}/mute` | 200 `{"agent_id", "muted": true, "changed", "changed_at", "durable": true}`; 503 `mute_not_durable` with `applied_until_restart: true`; 404, 422, 503 as 4d |
| route | `POST /api/hearing/{agent_id}/unmute` | 200 `{"agent_id", "muted": false, "changed", "changed_at", "durable": true}`; 503 `mute_store_write_failed` (still muted); 404 `profile_not_found` |
| event | `hearing_mute_changed` | `{"agent_id", "muted", "changed_at", "durable"}` |
| event | `hearing_listening_changed` | `{"agent_id", "listen_id", "listening", "input_label", "channel", "started_at", "ended_by"}` |

1. **Always-visible hearing state, with the mute control.** While `GET /api/hearing/state` answers 200, show for each entry in `agents`, app-wide (the voice controls or the status area, not only her profile): her callsign and **"Hearing on"** or **"Hearing muted"** (with the time it was muted), and one button, **Mute** or **Unmute**, posting the route above. **The state shown is the server's** (the route's answer, the event, or `GET`), never an optimistic local flip. Mute is never disabled while the route is reachable. On `mute_not_durable`, show "Muted until the next restart: the mute was not saved." On `mute_store_write_failed`, show "Still muted: the unmute was not saved." Show `problem: "profile_missing"` as "Hearing muted: no profile". Hidden while `GET` answers 503.
2. **Listening indicator:** visible app-wide while `hearing_listening_changed.listening` is true, naming the agent and the input label; reconciled with `GET` on load and on reconnect (snapshot and live parity). It is separate from, and more prominent than, the on/muted state: "on" means she may listen; the indicator means the input is open now.
3. **Speech-mic guard (S-2, S-4):** after `getUserMedia`, read the opened track's `label` and `getSettings().channelCount`. If the label equals `GET`'s `input.device`, or `channelCount` is 2 or more (R19), while hearing is enabled (`GET` answers 200, muted or not), do not arm speech capture, and say which device the speech path opened. Show the opened device's label in the voice controls in any case.
4. **TTS playback signal for S2 (D13):** post the start and end of each spoken reply's playback (from `voice.ts`) to S2's route `POST /api/audio/tts-playback`, as S2 section 8 and section 11 item 5 specify (R10). One contract for the signal, whichever of S1-H or S2-H builds it.
5. **UI tests:** the on/muted state renders from `GET` and follows `hearing_mute_changed`; the button posts the right route and the shown state changes only on the server's answer or event; the two 503 messages; hidden on 503 `hearing_unavailable`; reconciled on reconnect; the listening indicator on and off from the event; the transcript-filter cases of S-2 in `transformersWorker`'s tests; a `pcmCaptureWorklet` test that a two-channel input forwards channel 0 unchanged; the guard of item 3 with a stubbed track.

**Her voice's output device is not the HXI's choice.** `ui/src/audio/` sets no output device (absence: no `setSinkId` or `selectAudioOutput` in `ui/src`, section 23): TTS plays through `new Audio(...)` (`voice.ts:733`, `:843`) and UI sounds through an `AudioContext` (`soundEngine.ts:22`), both to the browser's output device, which Windows and Chrome choose. The Captain sets that to `Analog (3+4)`. Nothing in S1 or S1-H needs to change that; an output picker is not designed here.

## 15. The Captain's live check (after S0's live check, S1's merge and S1-H)

**What he provides:** A5 (approved, comment 7261028188: input 3 read for 10 s while he plays, numbers only, nothing recorded); Q2 (may `--capture-clip` record his open string); a chromatic tuner (clip-on or phone) for D14; headphones on, with the browser's output set to `Analog (3+4)` so Ezri's voice is in them, as for S0.

1. `powershell -ExecutionPolicy Bypass -File scripts\hearing-fetch.ps1` (it runs the worker's self-test, which proves the stack runs: exit 0, every case answered `ok`). Then `d:\ProbOS\.venv\Scripts\python.exe scripts\hearing_smoke.py --selftest` for the verdict: expect G-H1 and G-H2 PASS (revision 2f, R25). Copy `tools\hearing\hearing.example.json` to `hearing.json`.
2. `d:\ProbOS\.venv\Scripts\python.exe scripts\hearing_smoke.py --devices`: the profile resolves to the WASAPI input `Analog (3+4) (RME Babyface Pro)`, 2 channels, 44100 Hz. Nothing is opened.
3. **A5.** `--level --seconds 10`: play, then stop. Channel 1 moves, channel 2 stays still. Put the suggested `sound_dbfs` into `hearing.json`. **G-H7, bleed:** run `--level` again while `musichost_smoke.py --note` plays in his headphones, and while Ezri speaks a sentence in them: channel 1 stays below the gate.
4. **Q2 yes:** `--capture-clip tools\hearing\clips\open-a.wav --seconds 8` while he bows the open A, then `--clip tools\hearing\clips\open-a.wav`. **G-H6:** the note is A4 and the cents agree with his tuner within ±5. Repeat for G, D and E if he likes.
5. Set `"input": {"clip": "clips/open-a.wav"}` (relative to `hearing.json`'s own directory, section 6). Add `hearing: {enabled: true, crew_allowlist: [counselor]}` to `config/system.yaml`. **Restart the vessel.** The HXI shows **"Hearing on"** for Ezri; there is nothing to open. Ask: "Ezri, is hearing on?" She says it is (the offer note). Say: "Ezri, listen to the recording of my open A." She reports A4 and the same cents as step 4 (**the recorded-clip test**).
6. Set the device form back (no restart needed). "Ezri, listen: I'll bow my open A." The indicator lights; he bows for about 3 s and stops; the indicator goes off about 1.5 s later; she reports A4 and its cents. **Done when (S1): within ±5 cents of his tuner, the note named right.** Then the other three strings. **Then (revision 2f, D-H3-2):** one long note with his normal vibrato gives **one** note, and one re-bowed repeated pair (the same note bowed twice) gives **two**. If either fails, record each onset's RMS rise from the reply and retake `REATTACK_RISE_DB` (a follow-up BF; do not tune it during the check).
7. **G-H8a:** during step 6 he talks to her while playing; she answers what he said. **G-H8b:** with the voice loop armed, he plays for 60 s without speaking: no transcript appears. **G-H8c:** the same with the BRIO about 1 m away at normal playing strength.
8. **G-H9, the mute.** (a) He mutes in the HXI: it shows "Hearing muted". "Ezri, listen again": she says hearing is muted and nothing was read; the listening indicator never lights. (b) **Restart the vessel:** the HXI still shows muted, and she still says so. (c) He unmutes, asks her to listen, and mutes while the indicator is lit: the indicator goes off, and she says he muted it while she was listening and nothing was measured. (d) He unmutes; the HXI shows "Hearing on". (e) **R11:** he asks her to listen, bows a short phrase and stops; when the indicator goes off (the analysis is running, about 1 to 3 s) he mutes: she says he muted it while she was listening and nothing was measured. (f) He unmutes.

## 16. Prior art and blind spots

**Internal.**
- The issue's own facts (P2, the Kokoro pattern, BF-932's latency) and S0's seams (section 3b of the S0 contract: `probos.audio.hearing` named, honest-bandwidth pages, the scope guard).
- AD-733c-7's privacy invariant ("audio bytes never leave the browser") is the model for D9's: audio never leaves the hearing worker.
- AD-705a's single PCM tap and BF-309/BF-315's transcript filter (P4, P5) define what S1-H can and cannot add.
- **The mute's home:** AD-742c and AD-746's per-agent `PerceptionProfile` settings (P15), chosen; AD-1343's persisted stops, whose failure rules are reused and whose store is not (5a).
- **Telling her:** the Captain's trial rules (#1123, 2026-10-20) and the Westworld principle (D17, 5b); AD-1163's per-run offer note and its capability-gap check (P18).
- AD-1195's event declarations (P16) and AD-1274's cross-thread emission (P17).
- `docs/research/` has no study of hearing or pitch tracking (only one line about "hearing conversations", `agent-situation-awareness-architecture.md:223`). `reference-projects.md` has no audio rows, so none is overdue (date used: 2026-11-29); S0's M6 adds pedalboard, DawDreamer and Windows MIDI Services, and H6 adds librosa, libf0 and aubio.

**External, each decided.**
- **librosa's pYIN source** ([pitch.py](https://librosa.org/doc/main/_modules/librosa/core/pitch.html)): the output is snapped to bins, the frame-length check, parabolic interpolation before binning. **Absorbed:** YIN refinement within ±50 cents (D2), `frame_length` by rate (D6), a narrow default range.
- **Viterbi cost** ([Torbi](https://pypi.org/project/torbi/): librosa's Viterbi decodes 208 timesteps/s at 1,440 states on one CPU). **Absorbed:** the profile's 175 to 1,760 Hz range gives about 800 states, about 0.3 of that cost; G-H3 measures it. **Rejected:** GPU Viterbi.
- **librosa 1.0.1** ([PyPI](https://pypi.org/pypi/librosa/json): ISC, 2026-11-12, numba ≥ 0.61) and **numba 0.68.1** ([PyPI](https://pypi.org/pypi/numba/json): numpy < 2.6), **soxr** ([PyPI](https://pypi.org/pypi/soxr/json): LGPL-2.1-or-later, bundles libsoxr). **Absorbed** into section 3.
- **libf0** ([PyPI](https://pypi.org/project/libf0/), [docs](https://groupmm.github.io/libf0/build/html/index_pyin.html)): MIT per the listing, "other" per GitHub metadata; the original pYIN plug-in is GPL-2.0-or-later ([c4dm/pyin](https://github.com/c4dm/pyin)). **Considered, deferred** as the fallback.
- **Chrome's echo cancellation downmixes stereo capture to mono** ([discuss-webrtc](https://groups.google.com/g/discuss-webrtc/c/dwA_mGq0Ey8), [W3C public-audio](https://lists.w3.org/Archives/Public/public-audio/2016JanMar/0000.html), [addpipe](https://blog.addpipe.com/recording-true-stereo-audio-using-getusermedia/); older sources, not confirmed for current Chrome). **Absorbed:** S-4 is documented as unsupported and guarded in S1-H, not claimed.
- **Whisper writes fluent text for non-speech** ([Barański et al., 2025](https://arxiv.org/abs/2501.11378); [Calm-Whisper](https://arxiv.org/html/2505.12969v1)). **Absorbed:** S-3's evidence is the live test; the CI filter cases are labelled as pinning markers only. **Considered, deferred:** a fine-tuned non-speech-robust model (the HXI lane's call).
- **The pYIN notes plug-in's note segmentation** ([c4dm/pyin `PYinVamp.cpp`](https://raw.githubusercontent.com/c4dm/pyin/master/PYinVamp.cpp); revision 2f): it ends a note on an RMS rise (`level[i] / level[i+2] <= 0.7`, about +3.1 dB) with a 0.1-s prune. **Adapted:** split on an onset only when the RMS rises at least `REATTACK_RISE_DB` across it (D-H3-2). **GPL-2.0-or-later: a design reference only; nothing is copied.** **Considered, deferred:** splitting on the rise alone with no onset (our 4096-sample RMS frames are 93 ms long and would need a finer hop). Tony's own evaluation reports under-segmentation of successive notes ([Li, Demirel, Prutskova, Dixon, NLP4MusA 2021](https://webspace.eecs.qmul.ac.uk/s.e.dixon/pub/2021/LiDemirelProutskovaDixon-NLP4MusA2021.pdf)), the opposite risk to the one H3 measured; the live check covers it (section 15 step 6).
- **Android's microphone privacy indicator and access toggle** ([Android privacy indicators](https://source.android.com/docs/core/permissions/privacy-indicators); [Explain access to more sensitive information](https://developer.android.com/training/permissions/explaining-access)): a status-bar indicator while an app uses the microphone, and a device-wide toggle under which "an app gets silent audio". **Absorbed:** an indicator only while the input is open, plus a persistent switch the owner controls (D11, S1-H). **Rejected:** silent audio under the mute. For Ezri silence would mean "the Captain did not play"; she is told `muted` instead (D17). **Considered, deferred:** a global switch (5a-5).

**Blind spots this contract adds:**
- a shared-mode WASAPI open with fewer channels than the endpoint has may be downmixed by the driver (D6: open all, select one);
- the input and output endpoints share a name (D6);
- pYIN's 5-cent quantisation hiding his intonation (D2);
- his tuning reference not being 440 Hz (section 4: a fact, not an error);
- his speech or her instrument or **her spoken voice** leaking into the pickup and being "heard" as notes (G-H7; section 4; her voice now plays in the same headphones);
- TotalMix loopback on outputs 3/4 feeding SWAM or her voice into input 3 (G-H7 catches it);
- clipping at the interface (`clipped`, reported);
- a capture overflow under load (`overflows`, reported);
- numba's first-run compile making the first listen slow (the installer warms the cache; G-H3 measures cold and warm);
- **a mute mid-listen:** the capture is discarded, not returned, and she is told (D10, D17);
- **a mute that could not be saved:** applied until restart and reported, never silently lost (5a-6);
- **a corrupt or hand-edited mute value:** read as muted (5a-1);
- **a mute inherited by a new crew member in the same slot after a reset** (5a-3; an open point);
- **an event emitted from the pipe-reader thread** losing the HXI's listener (P17; 4b);
- **an undeclared event member** breaking `probos.events`' import (P16; Section 0);
- **a mute after the offer:** the run's note is stale, the next result is not (5b);
- a restart during a listen: the process dies with the vessel's pipes; the mute is unaffected;
- the qualification blind spot from S0 (her own render is always in tune) does not arise in S1, which hears only the Captain;
- the slurred-onset lag: **settled in revision 2f** (D-H3-3: onset-timed when an onset is found, up to about 110 ms late when not, and `timed_by` says which); S2's rhythm figures leave out `frame`-timed notes or give them a 110-ms window;
- **a thread blocked reading an inherited Windows pipe stalls the next native import** (found by H3; section 6, the Windows pipe rule; H3b);
- **onsets firing inside a steady tone under noise** (H3: 6 to 13 per held tone at -55 dBFS): an onset splits only with an RMS rise (section 9);
- **his vibrato or a fast crescendo could raise the RMS by 0.8 dB at a spurious onset and split a note** (revision 2f; **lower in revision 2g, so likelier**; an adaptive threshold relative to the note's own level ripple is follow-up **FS18**; the live check, section 15 step 6, retakes `REATTACK_RISE_DB`, and matters more now);
- Windows's microphone-in-use icon may or may not appear for a line input (checked at A5, not claimed).

## 17. What this does NOT change

- `ui/` (S1-H is the HXI lane's slice, section 14); the speech path, its device choice and its STT; the browser's output device.
- The music host's protocol, worker, contract checks and reserved ops; S0's tool (except, if needed, calling the shared thread check, behaviour unchanged); S0's record format (`measured` stays null until S2).
- `ProfileStore` itself, its schema and its other fields; the camera and source-binding routes; AD-1343's stop service.
- AD-1163's browser announcement (refactored to share `_append_offer_note`, behaviour unchanged).
- Memory, decay, dreams, episodes (no lesson memory in S1); BF-1018.
- Recordings, their storage under the vessel's data directory, list, play and delete (S2).
- The lesson loop, the TTS pause and skill registration (S2).
- `effect_tiers.py`, `agent_mode.py`, `agentic_loop.py`'s sets; `pyproject.toml`; `config/system.yaml`; `tests/test_layer_boundaries.py`; `probos reset`'s tiers.
- Any second consumer of hearing, any feature beyond section 4, any instrument knowledge in the faculty.

## 18. Tracking

- **`PROGRESS.md`** (top, at merge): `**AD-1378 S1 (2026-12-..), #1935 -- hearing: the crew's faculty for non-speech sound (probos.audio.hearing), a one-shot operator-installed worker (librosa pYIN, tools/hearing/), on by default for an enabled crew member with the Captain's persistent mute, an indicator event, and the listen_to_sound tool (off by default, per crew member); she is always told whether hearing is on or muted; no audio kept; #1935 stays open for S2.**`, then a bullet per milestone.
- **`DECISIONS.md`** (top of Era V, at merge): `### AD-1378 S1 -- hearing as a general faculty: numbers, not audio; a one-shot worker outside the vessel; on by default for an enabled crew member, with the Captain's persistent mute, and she is told the state (2026-12-.., #1935)`, carrying D1, D2, D9, D10 (with 5a), D12, D13 and D17 in two to four sentences each.
- **No tracker edit in this revision.** The ledger pair is regenerated by `scripts/gen_ad_ledger.py`. There is no roadmap row.

## 19. Timeline (target: S0 to S2 by about 2026-12-20)

| Window | Work |
|---|---|
| Nov 30 to Dec 5 | **H1, H2, H3 on their own branch, in parallel with S0's M3b to M6.** H1 and H2 are being built now and need no rework. H3's offline gates need the vessel PC, which S0's M6 also uses (Dec 4-5): run H3 on Dec 2-3. A5 is approved, so G-H5 runs with H3 when the Captain is at the desk. **Revision 2f:** H3 was built on Nov 29 and is committed as built; **H3b on Dec 1-3** on the vessel PC (Section 3b), before S0's M6 window. |
| Dec 6 | S0 merges (S0 contract, section 19). Merge `origin/main` into the S1 branch. |
| Dec 7 to 9 | H4, H5, H6; K3 to K5 reviews (K3 is now high risk). **S1-H** in the HXI lane in the same window: the mute control and state, the indicator, the guard. |
| Dec 10 | Broad gate, PR, **S1 merged about Dec 10**; the Captain's live check (section 15) on Dec 10-11. |
| Dec 11 to 18 | S2 (it ships with its one BF-1018 test marked as waiting if BF-1018 has not merged; R10). |

**Verdict: unchanged; it holds only if H1 to H3 run beside S0, not after it.** Revision 2 moves about 5 calls of work and adds about 5 (785 against 780), and S1-H grows by a control and a state that reuse the indicator's plumbing. Run one after the other, S1 is about 785 calls on top of S0's remaining work, which puts S1's merge near Dec 13 and squeezes S2 to five days with BF-1018 still open. **Levers, in order:** (1) move `compare.py` to S2 (about 25 calls); (2) let S1-H's TTS signal (item 4) slip to S2; (3) drop `--capture-clip` if Q2 is no (the SWAM and synthetic clips stand in). None touches privacy, the mute, what she is told or the speech-path guarantees.

**Risks not closed:** G-H3 (pYIN's speed on his machine, retaken in H4 with the device open); his vibrato or a fast crescendo splitting a note (revision 2f; the live check retakes `REATTACK_RISE_DB`); the music host's stdin reader until it is ported (section 20); G-H4's slurred-onset lag is settled (D-H3-3); whether Windows shows a microphone icon for a line input; S-3 rests on the browser chain; G-H7 with her voice now in the same headphones; whether the HXI's event stream forwards the two hearing events (`GET` is the snapshot either way; the lane confirms).

## 20. Follow-ups (the orchestrator files one consolidated issue after a duplicate search)

1. S2: the lesson service as the single owner of phrases and captures, with the TTS-playback pause (D13).
2. S2: write `Comparison.as_record()` into the take's `measured`.
3. HXI: an explicit speech-mic selection (`deviceId: {exact}`) in voice settings.
4. A persistent hearing worker, only if G-H3 shows the one-shot cost matters in lessons.
5. Tempo-scaled alignment in `compare.py`, if S2's rhythm figures need it.
6. The libf0 fallback, only if librosa fails a gate.
7. A non-speech-robust STT model, if G-H8 finds transcripts of playing.
8. A "mute all" control, when a second crew member gets hearing (5a-5).
9. **Port the polling stdin reader to `musichost_worker.py` after S0 merges** (revision 2f, D-H3-1; Medium): S0's prompt pins the same rule in M6b now (a docstring and an AST test); M6's vessel-PC run (Dec 4-5) includes two `play`s, a `stop` and a `probe` after `serve` starts, with the pipe held open. **If any of them stalls, the port blocks S0's merge;** otherwise it is a follow-up BF after Dec 6, with a test that pins the helper's text identical in both workers.
10. Check whether `scripts/kokoro_worker.py`, which reads stdin, loads a native module after its first read (revision 2f; Medium until checked).
11. Back-fill a slur's start through unvoiced frames that carry the new pitch when no onset is found (D-H3-3; Low; S2 rhythm; measured +57 ms on the SWAM pair).
12. Median rather than first-onset alignment in `compare.py` (Low; S2's question).

## 21. Questions for the Captain (one batch; a recommendation for each)

1. **Q1, when hearing may listen: answered** (comment 7261028188). On by default for a crew member he has enabled; he mutes it in the HXI; the HXI shows on or muted; Ezri is told the state; a mute holds until he unmutes; only the violin input channel, numbers only. **This contract reads "listens by default" as: she may listen whenever she calls the tool, and the input opens only during a call.** If he meant continuous listening between calls, that is a different design (push, section 2) and a new decision.
2. **Q1a, a mute across a reset** (new, 5a-3). The mute is kept on Ezri's seat, so a new crew member commissioned into her slot after a reset starts muted if she was. *Recommend:* keep it (the same rule as a stop). *Blocks:* nothing.
3. **Q2, his own clip.** May `hearing_smoke.py --capture-clip` record about 8 s of his open string to `tools\hearing\clips\` (outside the repo and the vessel's data; nothing reads it but the smoke and the clip input; he deletes it when he wants)? A5's approval says nothing is recorded, so it does not cover this. *Recommend:* yes. *Blocks:* step 4 of section 15, and his clip in step 5 (the SWAM clip can stand in).
4. **Q3, a tuner.** Does he have a chromatic tuner (clip-on, or a phone app) to read the same open strings? *Recommend:* any one. *Blocks:* the ±5-cent check (D14).
5. **Q4, A5: answered** (approved: input 3 for 10 s while he plays, numbers only, nothing recorded).
6. **Q5, A3: answered.** Her voice plays in his headphones: the browser's output is `Analog (3+4)`, which the music host opens in shared mode (S0 revision 3a). Setting the browser's output is his Windows or Chrome setting, not ProbOS's (section 14).

## 22. Acceptance criteria

- [ ] Every milestone gate is green (H1 to H6). The facade checkers print the expected delta. The broad gate receipt `logs/gates/ad-1378-s1.receipt.json` is green.
- [ ] With `hearing.enabled` false (the default), every agent's offered tool list is unchanged, and `/api/hearing/*` answers 503 (tests).
- [ ] For an enabled, allowlisted crew member with no mute recorded, hearing is on with no opening step; a mute persists across a new `ProfileStore` on the same file; a non-bool value reads as muted; a failed mute stays applied and is reported; a failed unmute stays muted (tests); G-H9 (live).
- [ ] While muted, no worker is started; a mute mid-listen kills the worker and discards its capture (tests).
- [ ] Every `listen_to_sound` result carries `hearing` and `input_read`; each run's offered definition says whether hearing is on or muted; no note or message matches `_CAPABILITY_GAP_RE` (tests).
- [ ] Only `HearingControl` emits `hearing_mute_changed` and `hearing_listening_changed`, from the event-loop thread; both are declared DURABLE; `GET /api/hearing/state` matches the last events (tests).
- [ ] `tests/test_bf892_spawn_env_guard.py` lists `HearingListener._spawn_sync` and `test_inventory_matches_the_code[trusted]` passes.
- [ ] G-H1 to G-H5 pass and their numbers, `pins.txt` and `ANALYSIS_MARGIN_S` are on #1935.
- [ ] The mutation rows Y1 to Y30 each fail their named test (and Y31 to Y43 in their milestones).
- [ ] On the vessel PC, `test_open_pipe_watch_lets_a_native_import_finish` runs and passes, and H3b's re-measured G-H2 and G-H4 pass under revision 2f's wording (Section 3b).
- [ ] No module under `src/probos` imports an audio or DSP package; `probos.audio.hearing` imports none of the layers D4 names; the worker imports only the standard library at module level (tests).
- [ ] No audio is written by the vessel, the tool or the worker's protocol path until S2, which adds `record_to` for lessons only (S2 D6; R10); `--capture-clip` writes only under `tools/hearing/clips/` (tests).
- [ ] The Captain's live check (section 15) is reported on #1935: the open strings within ±5 cents of his tuner, G-H8a to G-H8c and G-H9.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 23. Verified Against Codebase (2026-11-29)

### Revision 1 (this worktree HEAD `9ae5c29a`; `origin/main` `a787a618`; S0 code read in `D:\ProbOS-worktrees\speech-ad1378`)

```
git rev-parse --short HEAD                                   -> 9ae5c29a
git log --oneline -3 origin/main                             -> a787a618 (Merge #1944, BF-1008 batch G)
git diff --stat 9ae5c29a a787a618 -- src/probos ui/src/audio scripts tests/test_layer_boundaries.py THIRD_PARTY_LICENSES.md pyproject.toml
  -> THIRD_PARTY_LICENSES.md +9; pyproject.toml 1 line; ui/src/audio/transformers{Stt,Worker}.ts and whisperLoader.ts
     (transformers.js v3 -> v4 comments and a pin); no src/probos change
git log --oneline -8 feat/ad-1378-s0-music-host-20261129     -> ea71ff67 (M1), 39343f0d (prompt rev 2), 9ae5c29a
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py     -> CEILING AD-1378 (all three sources), NEXT AD-1379

ui/src/audio/voiceActivity.ts:251-257   getUserMedia({audio: {echoCancellation: true, noiseSuppression: true, autoGainControl: true}}) (no deviceId)
ui/src/audio/voiceActivity.ts:268       new Ctor({ sampleRate: SAMPLE_RATE })  (SAMPLE_RATE = 16000 at :60)
ui/src/audio/voiceActivity.ts:285-288   pcmCaptureWorklet loaded, createMediaStreamSource, AudioWorkletNode 'pcm-capture'
ui/src/audio/pcmCaptureWorklet.js:28-32 process(inputs): const input = inputs[0]; const channel = input[0];
ui/src/audio/transformersWorker.ts:56-75 _isMeaningfulTranscript (BF-309 + BF-315)
ui/src/audio/voice.ts:980               export function stopSpeaking()
src/probos/voice/_substrate.py:54-74    BrowserSpeechRecognizer: "The runtime side does no transcription"
src/probos/routers/agent_stop.py:11-12  url_guard refuses loopback to agent tools; :52-59 _captain_stops (503, then 403 without a token)
src/probos/routers/perception.py:692    @router.post('/cameras/binding', dependencies=[Depends(require_crew_scope)])
src/probos/routers/auth.py:31           async def require_crew_scope(
src/probos/api.py:258-303               router imports, agent_stop as agent_stop_router at :302
src/probos/api.py:304-350               include loop, agent_stop_router at :348, app.include_router at :350
src/probos/events.py:484-486            # Creative Expression (AD-525): CREATIVE_WORK_PUBLISHED, CREATIVE_SKILL_AFFINITY_QUERIED
src/probos/runtime.py:2046              def emit_event(self, event, data=None)
src/probos/cognitive/agentic_dispatch.py:3308 receipt_ids = []; :3310 owned_steps_ids; :3641 *receipt_ids,
src/probos/startup/finalize.py:227      def _wire_creative_expression(...); :4242 its call
src/probos/startup/shutdown.py:1668     _close_voice_synthesis(runtime)
src/probos/audio/tts/piper_backend.py:62 anchor_install_path; :70 resolve_executable_path
src/probos/execution/command_env.py:134 def trusted_command_env()
pyproject.toml:86                       "numpy>=2.0",
git show a787a618:THIRD_PARTY_LICENSES.md -> :62 License policy; :69-73 the classes (paid: Rejected); :178-183 Kokoro entry
git show a787a618:tests/test_layer_boundaries.py -> :16 LAYER_MAP (no audio, music, skills or hearing entry)

speech-ad1378:src/probos/music/protocol.py:21      RESERVED_OPS = ("render", "analyse")
speech-ad1378:src/probos/music/protocol.py:57-64   encode_request refuses an op outside OPS
speech-ad1378:src/probos/music/protocol.py:313-337 decode_reply keeps only known fields
speech-ad1378:src/probos/music/protocol.py:401-408 _check_unknown_ops: reserved ops must answer unknown_op
speech-ad1378:scripts/musichost_worker.py:129-151  Engine protocol; ENGINES = {}
speech-ad1378:scripts/musichost_worker.py:688-692  unknown op -> unknown_op; unknown field -> bad_request
speech-ad1378:scripts/musichost_worker.py:739-747  one job at a time, else busy
speech-ad1378:src/probos/music/host_client.py:435  self._job_lock = asyncio.Lock()
speech-ad1378:src/probos/music/host_client.py:437-536 closed, describe, play, probe, health, exchange, close
speech-ad1378:src/probos/music/phrase.py:78-90     class Note: pitch: int ... start_s: float, dur_s: float
spike-a1-devices.txt:64  [54] Windows WASAPI Analog (3+4) (RME Babyface Pro) in=2 out=0 44100 Hz
spike-a1-devices.txt:65  [55] Windows WASAPI Microphone (Logitech BRIO) in=2 out=0 48000 Hz
```

### Revision 2 (the same HEAD `9ae5c29a`; the S0 contract here is byte-identical in size to `de095170`'s, 117,665 bytes)

```
#1935 comment 7261028188 (the Captain's answers; read whole from the orchestrator's session file)
gh issue view 1123 (comments of 2026-10-20)  -> "Design principle for Ship Trials: crew always know when it's a trial"; rule 1 "service-written notice", "The crew's own situation is never hidden from them"; rule 2 "Never penalize awareness"
tests/trials/catalog.py:12-14          the Captain's trial rules (#1123, 2026-10-20) are schema
tests/trials/catalog.py:100-101        "disclosure_at_entry": "required", "awareness": "never_penalised"
docs/development/design-principles.md:146-175  Authentic AI Identity -- The Westworld Principle

src/probos/crew_profile.py:329-356     class PerceptionProfile: engagement_enabled, initial_mode, camera_device_id, bound_sources
src/probos/crew_profile.py:374-389     to_dict = asdict; from_dict reads each key with a default
src/probos/crew_profile.py:438         perception: PerceptionProfile = field(default_factory=PerceptionProfile)
src/probos/crew_profile.py:521,558-559 "perception": self.perception.to_dict(); from_dict when "perception" in data
src/probos/crew_profile.py:570-600     class ProfileStore: sqlite3; __init__ -> _init_db -> _load_all (every row at construction)
src/probos/crew_profile.py:624-628     def update(profile): last_updated, in memory, _persist
src/probos/crew_profile.py:642-652     _persist: INSERT OR REPLACE ... commit (raises on a failed write)
src/probos/runtime.py:793-795          self.profile_store = ProfileStore(db_path=str(self._data_dir / "crew_profiles.db"))
src/probos/routers/perception.py:692-732  camera binding: profile.perception.camera_device_id = ...; profile_store.update(profile); 500 persist_failed
src/probos/routers/perception.py:805-807  profile.perception.bound_sources = cleaned; profile_store.update(profile)
src/probos/__main__.py:2737-2773       RESET_TIERS 1-3 files and dirs: no crew_profiles.db, no agent_stops.db
src/probos/agent_stop.py:47            STORE_FILENAME: Final = "agent_stops.db"
src/probos/agent_stop.py:328-367       AgentStopService(data_dir, event_log, connection_factory, clock); start() loads orders in force
src/probos/routers/agent_stop.py:112-122  503 stop_not_durable, applied_until_restart: True
src/probos/routers/agent_stop.py:141-143  lift not written -> stays stopped, 503 stop_store_write_failed
src/probos/storage_declarations.py:235-257 agent-stop.captain-orders; :247 "a reset never lifts a stop"
src/probos/bridge_alerts.py:99,170-177 self._muted: set[str] (memory only); mute/unmute
src/probos/governance/decision_queue.py:81-90  self._paused = False; paused property (memory)
src/probos/degradation/subsystem.py:64-86      self._paused (memory)

src/probos/event_persistence.py:1-13   a member must be declared; probos.events calls assert_complete at import
src/probos/event_persistence.py:47-97  DECLARATIONS; "CONFIG_CHANGED": _DURABLE at :82
src/probos/event_persistence.py:483-497 assert_complete: "undeclared ... declare each in DECLARATIONS; a new member is never added to GRANDFATHERED"
src/probos/runtime.py:2062-2077        _emit_from_any_thread: emitting from a worker thread loses a coroutine listener, "the HXI live-refresh listener ... is in the lost set"

src/probos/cognitive/agentic_dispatch.py:755-779  _shared_session_note (AD-1163; checked against _CAPABILITY_GAP_RE by tests)
src/probos/cognitive/agentic_dispatch.py:782-806  _announce_shared_session: new definition, description + note
src/probos/cognitive/agentic_dispatch.py:3766-3774 the offer loop: tool_registration_to_llm_definition, _announce_shared_session for the browser
src/probos/cognitive/agentic_dispatch.py:3779-3783 manifest_offer.may_defer ... or (tid == "browser" and _captain_row is not None)
src/probos/cognitive/decomposer.py:52-59  _CAPABILITY_GAP_RE
tests/test_ad1163_shared_session_announcement.py  exists

tests/test_bf892_spawn_env_guard.py:51       from probos.execution.command_env import trusted_command_env
tests/test_bf892_spawn_env_guard.py:82-105   TRUSTED_ENV_SITES, keyed (path, scope), path order; :86 agents/code_search.py, :87 audio/tts/resident.py PiperWorker._spawn
tests/test_bf892_spawn_env_guard.py:478-483  _scan_tree: sorted(_SRC.rglob("*.py")) -- src/ only
tests/test_bf892_spawn_env_guard.py:494-502  test_inventory_matches_the_code[trusted|indirect]: found == listed

ui/src/audio/voice.ts:733              audio: new Audio(`/api/chat/attachments/${data.audio_attachment_id}`)
ui/src/audio/voice.ts:843              audio.play()
ui/src/audio/soundEngine.ts:22         this.ctx = new AudioContext();
tests/test_ad742c_per_agent_camera.py, tests/test_ad746_source_binding.py, tests/test_ad733c5_per_agent_engagement.py  exist
```

### Absence Verified (2026-11-29)

```
CLAIM: nothing in src/probos hears non-speech sound or imports a pitch tracker
RUN:   Grep (?i)\bhearing\b|listen_to_sound|pyin|librosa  in src/probos
FOUND: prose only (integrations.py:537, chat_facilitator.py:133,147, cognitive_agent.py:3763,3801, thread_fanout.py:368, mcp_workbench.py:884)
HOLDS: yes

CLAIM: the runtime does no speech-to-text
RUN:   Grep def transcribe|/api/.*stt|faster_whisper|openai-whisper  in src/probos
FOUND: voice/_substrate.py:35 (Protocol), :72 (BrowserSpeechRecognizer stub returning "")
HOLDS: yes

CLAIM: no server-side signal of browser TTS playback
RUN:   Grep (?i)(tts_playback|speaking_state|is_speaking|playback_started|playback_ended|tts_started|tts_finished|speech_playing)  in src/probos
FOUND: no matches
HOLDS: yes

CLAIM: MusicHostClient has no public "playing" accessor
RUN:   Grep ^(class |def |    def |    async def ) in speech-ad1378 host_client.py
FOUND: closed (property), describe, play, probe, health, exchange, close; _job_lock private at :435
HOLDS: yes (H5 adds the property)

CLAIM: no hearing or pitch-tracking study in docs/research, no audio row in reference-projects.md
RUN:   Grep (?i)librosa|pyin|aubio|hearing in docs/research; Grep (?i)audio|music|pitch|sound in reference-projects.md
FOUND: one prose line (agent-situation-awareness-architecture.md:223); reference-projects.md has no audio row
HOLDS: yes

CLAIM: no scripts/ CLI calls a Captain route with the bearer token
RUN:   Grep (?i)crew.scope|bearer|/api/stops in scripts
FOUND: no files
HOLDS: yes (so the mute control is the HXI, S1-H, not a script)

CLAIM (rev 2): no persisted per-agent mute or pause exists to reuse; the in-memory ones would reset on restart
RUN:   Grep (?i)(muted|paused|_mute|mute_|is_paused)\b in src/probos
FOUND: bridge_alerts.py:99,170-177 (_muted set), degradation/subsystem.py:64-86 and manager.py:140 (_paused), governance/decision_queue.py:81-90 (_paused),
       events.py / event_persistence.py (event names only), routers/system.py:239 ("paused" answer), :830, :846 (alert mute and unmute answers),
       experience/commands/commands_alert.py:106-160 (the alert mute command), cognitive/turn_promotion.py:393 (a comment)
HOLDS: yes -- every mute or pause found lives in memory (the routes and the command front those services); the persisted per-agent precedents are agent_stops.db and PerceptionProfile (table 5a)

CLAIM (rev 2): no agent code writes PerceptionProfile; only the Captain's perception routes do
RUN:   Grep \.perception\.\w+\s*=[^=]|perception=PerceptionProfile|PerceptionProfile\(  in src/probos
FOUND: routers/perception.py:713 (camera_device_id), :805 (bound_sources)
RUN:   Grep profile_store\.update\(  in src/probos
FOUND: routers/agents.py:480 (voice), :857 (appearance.dsl), :954 (appearance.vrm_url) -- each mutates the stored object from get_or_create, so it writes the current mute back unchanged; routers/perception.py:715, :807
HOLDS: yes

CLAIM (rev 2): crew_profiles.db is deleted by no reset tier
RUN:   Grep crew_profiles|agent_stops in src/probos (all .py); Read __main__.py:2737-2776
FOUND: runtime.py:794 (the path); RESET_TIERS lists neither file; _ALWAYS_PRESERVED = ["archives/"]
HOLDS: yes

CLAIM (rev 2): the HXI sets no output device
RUN:   Grep setSinkId|sinkId|selectAudioOutput in ui/src
FOUND: no matches
HOLDS: yes

CLAIM (rev 2): no tests pin PerceptionProfile's dict exactly
RUN:   Grep "camera_device_id":|'camera_device_id': in tests; Grep PerceptionProfile\(\)\.to_dict|perception\.to_dict\(\) ==|== \{"engagement_enabled" in tests
FOUND: no matches (engagement_enabled appears in test_ad733c5_per_agent_engagement.py and test_ad733c7_vad_engagement.py, run in H4's exit)
HOLDS: yes, with H4's exit as the check
```

**Not verified in this pass:** whether `WSEventStreamHub` (`ws_event_stream.py:340`, served at `api.py:358-362`) forwards every runtime event type to the HXI or a subset (no global type filter was found in a grep; the lane confirms, and `GET /api/hearing/state` is the snapshot either way); `security/url_guard.py` itself (cited through `agent_stop.py`'s docstring); libf0's LICENSE file (404); current Chrome's stereo behaviour; whether Windows shows a microphone-in-use icon for a line input; how the Captain's Windows or Chrome routes the browser's output to `Analog (3+4)` (his setting); S0's `synth_phrase_tool.py`, `MusicConfig`, its `TRUSTED_ENV_SITES` row and the post-M3b paths, which do not exist on this tree (H4 and H5 re-anchor on the merged S0); the exact scope string the spawn scan reports for a method run through an executor (4b names the rule if it differs).

### Revision 2a (2026-11-29; the built H1 and H2, staged and uncommitted in `D:\ProbOS-worktrees\speech-ad1378-s1`; the hand-back `h12-handback.md`)

```
src/probos/audio/hearing/features.py:24      ONSET_REACH_HOPS = 1.0  # ... within this many hops of one
src/probos/audio/hearing/features.py:152     reach = ONSET_REACH_HOPS * hop + _EPS          (either side: R13)
src/probos/audio/hearing/features.py:257-281 segment(...) gate_dbfs: float ... rms >= gate_dbfs   (R12's consumer)
src/probos/audio/hearing/protocol.py:74-82   class ReplyWindow: captured_s ... overflows   (no gate: R12 adds it; no defaults)
src/probos/audio/hearing/protocol.py:89-90   frames.hop_s is analysis.hop_length / analysis.sample_rate ... exactly
src/probos/audio/hearing/protocol.py:287-296 _window(obj) picks seven fields with _pick
src/probos/audio/hearing/protocol.py:299-303 wire_hop cross-checked against hop_length / sample_rate
src/probos/audio/hearing/protocol.py:97-98   frames: FrameTrack; onsets_s: tuple[float, ...]   (section 8 step 7's names)
scripts/hearing_worker.py:89                  DEFAULT_SOUND_DBFS = -45.0
scripts/hearing_worker.py:272                 "sound_dbfs": _real(gate.get(...), "gate.sound_dbfs", *GATE_SOUND_DBFS_RANGE)
scripts/hearing_worker.py:322-337             find_input_device: inputs only, exact name, host API substring, >1 match device_unavailable
scripts/hearing_worker.py:340, :347           channel_index; select_channel
scripts/hearing_worker.py:539-599             build_reply: window has seven fields, no gate; >MAX_FRAMES unsupported (:560-565)
scripts/hearing_worker.py:622-638             refine_pitch: refined / voiced, 0.0 when none voiced
scripts/hearing_worker.py:661-670             measure_window: peak = max |y|; floor = 10th percentile; clipped = peak >= 0.999 (CLIP_LEVEL :76)
scripts/hearing_worker.py:716-733             _Recorder.on_block: block = indata[:take, self._column]
scripts/hearing_worker.py:765-769             wasapi check; exclusive on non-WASAPI unsupported; extra_settings None off WASAPI
scripts/hearing_worker.py:783-789             any InputStream/start exception -> device_busy
scripts/hearing_worker.py:1045                gate = PhraseGate(until=..., **profile["gate"])   (the gate R12 echoes)
scripts/hearing_worker.py:1047-1050           capture_loader failure -> exit 2 before listening
scripts/hearing_worker.py:1067-1079           captured sent, then analysis_loader(); import failure -> exit 2 after captured (#13)
scripts/hearing_worker.py:1082-1088           window built from the recording and result["levels"]  (R12's insertion point)
scripts/hearing_worker.py:1111-1153           serve(...) passes capture_loader and analysis_loader to listen
scripts/hearing_worker.py:1256-1267, :1311    main(... analysis_loader=load_analysis ...) -> serve(...)
tests/fixtures/fake_hearing_worker.py:63-67   default reply "window" with noise_floor_dbfs -80.0  (gains gate_dbfs)
tests/fixtures/fake_hearing_worker.py:84-90   flags --frames --fail --crash-after --hang --slow-listening --hold --record
tests/test_ad1378_s1_worker.py:567-578        test_channel_one_only_never_a_mix exercises select_channel and channel_index only
tests/test_ad1378_s1_worker.py:581-603        test_stream_opens_every_endpoint_channel drives the production callback; :603 one column, no mix
runs/h2-mutation.txt:7-8 (orchestrator's session files)   Y7, Y8 KILLED by test_channel_one_only_never_a_mix, "[1 failed, 161 passed]"
```

### Absence Verified (revision 2a, 2026-11-29)

```
CLAIM: select_channel has no production caller
RUN:   Grep select_channel in speech-ad1378-s1/scripts; in speech-ad1378-s1/src
FOUND: scripts/hearing_worker.py:347 (its definition only); src: no matches; tests: test_ad1378_s1_worker.py:569-572, :578
HOLDS: yes

CLAIM: the reply carries no gate today
RUN:   Grep gate_dbfs in protocol.py; Read hearing_worker.py:568-599 (build_reply's body)
FOUND: protocol.py: none (features.py:261-281 is the only gate_dbfs); build_reply's window has seven keys, none a gate
HOLDS: yes

CLAIM: the fake worker has no delay between captured and the reply
RUN:   Grep add_argument\("-- in fake_hearing_worker.py
FOUND: :84-90, seven flags, none a reply delay
HOLDS: yes (H12-a adds --reply-delay)

CLAIM: nothing in the worker checks for the analysis packages before the input opens
RUN:   Grep find_spec|import librosa|load_analysis\( in hearing_worker.py; Read :1026-1108
FOUND: load_analysis at :968-972 (the import), called only at :1076, after captured at :1067-1074; no find_spec
HOLDS: yes

CLAIM: R11's hole is real in revision 2's text: no mute after captured reaches the listen
RUN:   Read this contract's section 8 step 6 and 4c (revision 2)
FOUND: "the two callbacks call control.mark_listening(...) and control.end_listen(listen_id, ended_by)"; "It never touches the listener
       except through the killer the tool passes for the duration of a listen"; set_muted kills only "a listen in flight"
HOLDS: yes -- end_listen at captured ended the listen in flight, so a mute during the analysis or after the reply reached no killer
       and no latch, and step 7 built the result from the numbers

CLAIM: section 8 pinned no message for analysis_failed or timeout
RUN:   Read section 8's message list (revision 2)
FOUND: muted, muted_while_listening, busy, host_unavailable, device_unavailable, device_busy, device_lost, shutdown, no_sound
HOLDS: yes (R15 adds the two)
```

**Not verified in revision 2a:** sounddevice 0.5.6's `PortAudioError.args[1]` being PortAudio's error code (from its `_check` helper as recalled, not read; H3 confirms at G-H5 and stops if it differs); whether PortAudio's WASAPI shared mode answers -9997 for a rate other than the mix rate without `auto_convert` (H3, the same step). No external prior-art search: these are ProbOS wire and control decisions with no outside analogue that would change them.

### Revision 2f (2026-11-29; this worktree at HEAD `5fcebea0` (H2) over `47c78744` (H1), with H3's six files staged and uncommitted)

```
src/probos/audio/hearing/features.py:24       ONSET_REACH_HOPS = 1.0   (unchanged by 2f)
src/probos/audio/hearing/features.py:25       MIN_NOTE_S = 0.06
src/probos/audio/hearing/features.py:55-66    class HeardNote: ... level_dbfs; onset: str   (last field; timed_by goes after it)
src/probos/audio/hearing/features.py:148-149  "the first of voicing, energy, pitch wins; each onset starts at most one note"
src/probos/audio/hearing/features.py:152      reach = ONSET_REACH_HOPS * hop + _EPS
src/probos/audio/hearing/features.py:168      near = range(bisect_left(onsets, k*hop - reach), bisect_right(onsets, k*hop + reach))
src/probos/audio/hearing/features.py:172-176  elif any(index not in spent for index in near): ... _open(k, ..., "energy")  (the rule 2f replaces)
src/probos/audio/hearing/features.py:180-181  pitch start at pending[0]
src/probos/audio/hearing/features.py:198      _merge_short measures (span.end - span.frames[0] + 1) * hop   (the stable span)
src/probos/audio/hearing/features.py:231-232  start_s = first * hop; dur_s = (span.end - first + 1) * hop   (what 2f's start and end rules change)
tests/test_ad1378_s1_features.py:160, :294, :306, :313   test_rebowed_notes_split_on_energy_onsets, test_onset_within_one_hop_starts_the_note,
                                                          test_onset_reach_tolerates_float_noise, test_energy_wins_over_pitch_on_the_same_frame
tests/test_ad1378_s1_compare.py:96            def test_alignment_uses_first_onsets
scripts/hearing_worker.py:95-96               SELFTEST_TONE_DBFS = -25.0; SELFTEST_NOISE_BELOW_DB = 30.0   (-55 dBFS; 45 dB below gives -70)
scripts/hearing_worker.py:102-110             SELFTEST_TONES ("tone-a4", ...); SELFTEST_SEQUENCE   (names the -70 cases extend)
scripts/hearing_worker.py:770, :775           SelftestCase("reattack-four-notes", ...); SelftestCase("silence", ...)
scripts/hearing_worker.py:1322-1336           def watch_stdin(read_chunk, stop): while read_chunk(): pass ... stop.set(); daemon thread
scripts/hearing_worker.py:1452-1457           serve: stdin None -> descriptor = sys.stdin.fileno(); read_chunk = os.read(descriptor, 4096)
scripts/hearing_worker.py:1464                raw = reader.readline(MAX_LINE_BYTES + 1)   (the request line, main thread)
scripts/hearing_worker.py:1479                watch_stdin(read_chunk, stop)   (the only call)
scripts/hearing_worker.py:1624-1646           --level: {"line": "level", ...} rows, then {"line": "summary", ...}; a clip profile -> exit 2
scripts/hearing_worker.py:1653, :1680-1688    --profile required except --devices and --selftest; --seconds only with --capture-clip or --level
scripts/hearing-fetch.ps1:108-115             & $Python -I $Worker --selftest; exit, case count and refused-reply checks (no grading)
scripts/hearing_smoke.py:338, :397-430        grade(case); run_selftest prints G-H1 / G-H2 PASS or FAIL
tests/test_ad1378_s1_worker.py:2110, :2147, :2178, :2262   the case list and its count of 8
tests/test_ad1378_s1_worker.py:2502           for case in worker.selftest_cases()[:6]   (the six tones)
tests/test_ad1378_s1_worker.py:2515-2516      def test_onsets_selftest_within_25_ms: importorskip("librosa")
tests/test_ad1378_s1_smoke.py:35              the case list
```

**Evidence relied on** (the orchestrator's session files, `ad1378\`): `h3-builder-report.md` (findings 1 to 3, the gate table, timing, the 27 packages and their licences); `runs\orch-h3-selftest.txt` (G-H1 PASS 7 of 7; G-H2 FAIL: tone-g3 7, d4 8, a4 7, e5 12, +7c 13, -13c 6 notes, reattack-four-notes 5); `runs\orch-h3-twinkle.txt` (the 14 starts and their onset kinds); `runs\h3-scratch\h3-frames-render1.log` (raw onsets 0.2438 ... 10.7508 s; first stable frame 0.348 s after the 0.244-s onset; the RMS figures behind `REATTACK_RISE_DB`); the stdin probes (`h3_hang3.py`, `orch_h3_stdin_probe.py`, as reported: A, B, D and E stall, C and F do not). The decisions: `arch-h3-answer.txt` (D-H3-1 to D-H3-6).

**Absence Verified (revision 2f):**
```
CLAIM: watch_stdin is started only from serve (so stdin_reader replaces one read site)
RUN:   Grep "watch_stdin\(|read_chunk" in scripts/hearing_worker.py
FOUND: :1322 (definition), :1456, :1461 (the two read_chunk closures in serve), :1479 (the only call)
HOLDS: yes

CLAIM: the worker imports no ctypes or msvcrt today
RUN:   Grep "import ctypes|import msvcrt|sys\.platform" in scripts/hearing_worker.py
FOUND: none
HOLDS: yes (H3b adds them, after the request line)
```

**Not verified in revision 2f:** S0's `musichost_worker.py` M6b lines (not committed on S0's branch when D-H3-1 was decided; the music-host half lives in S0's prompt); the 0.9868-s slur onset and the -13 ms / +57 ms slur figures (from the legato clip analysed in the H3 decision session, not re-read here); PortAudio's behaviour at a device open with the polling reader (H4's 4i is its first live run).
