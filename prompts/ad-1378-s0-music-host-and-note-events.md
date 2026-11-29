# AD-1378 S0 — the music host, the note-event tool and the practice record

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-28
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29 (the Captain's 2026-11-29 decisions on #1935: SWAM Violin, controller curves, the performer layer, solo practice; verbatim in `prompts/_ad1378_captain_1129.md`)

**One line:** Ezri plays a phrase on a synthesizer voice (the Captain's SWAM Violin, a modelled VST3 instrument) from note events and a musical intent, through a supervised operator-installed host process, against a click. A thin performer layer turns her intent into expression, bow and vibrato curves under recorded, versioned rules. Each take is recorded in Ship's Records next to her note events, her intent and the rules version, with the Captain's next words in the thread, verbatim, as his verdict.

**Status:** draft, revision 2. M1, M1b and M2 to M5 can be built before the spike reports. M6 cannot, and it is marked `SPIKE-DEPENDENT`. The spike waits for the Captain's SWAM install on the vessel PC. **Owning issue:** #1935, which stays open for S1, S2, solo practice and the Captain's live check. Commits say `Refs #1935.` and never use a closing keyword.
**Dependencies:** BF-1012 (#1899) is merged (it is in `origin/main` at `9ae5c29a`; see section 23). The Captain's spike (section 4) must report before M6. S0 needs nothing from BF-1018 (#1927).
**Verified at:** revision 1 at `38e5de631fbbfdb9b66a66463f36aa6230e85e6b` (2026-11-28). **Re-verified at `origin/main` = `9ae5c29a779952cdf964b635ef0f0bf3176b00a4` (2026-11-29)**, which is HEAD of this worktree: every anchor this revision touches or relies on was re-checked there (section 23, "Re-verification").
**AD number:** AD-1378 is allocated (#1935). `scripts/ad_ceiling.py` on 2026-11-29 gives CEILING AD-1378 (GitHub issue titles and `prompts/ad-*.md` filenames, the latter being this prompt) and NEXT AD-1379; git subjects stop at AD-1359. 1378 is unbuilt.
**Estimated tests:** about 105 new tests in 7 files (plus golden fixtures), and updated counts in 2 existing files.

### Changes in this revision (2026-11-29)

| # | Change | Where |
|---|---|---|
| R1 | The instrument is **SWAM Violin** (violin only for 2026-12-20), installed by the Captain on the vessel PC. S-0's "which PC" question is answered. SWAM is silent without an Expression controller (vendor KB), so velocity-only rendering is no longer a fallback: G-B2 becomes a hard gate. | P13, section 4, D17 |
| R2 | **Controller curves are part of the format from S0.** The protocol's `play` carries breakpoint curves (seconds, values 0.0 to 1.0, `linear` or `step`) and per-note legato joins; the worker expands them to CC (7-bit, or 14-bit pairs) or parameter events. The agent no longer writes raw control points. | D14, D18, sections 6, 7 |
| R3 | **A performer layer** `probos.music.performer` (ProbOS side, stdlib only) turns a closed-vocabulary intent into curves under a versioned rule table (`RULES_VERSION`, `RULES_SHA256`), KTH-style: each rule has a quantity `k`. It never changes pitch, onset, duration or velocity. New milestone **M1b**. | D15, section 7b, section 11 (Section 1b) |
| R4 | **"Read from the plug-in":** a spike step (B7) measures SWAM's controller map after the saved state is restored and writes the `controls` block for `host.json`; a new worker op `probe` and `musichost_smoke.py --controls` repeat that measurement whenever the Captain changes his preset. Vendor documents are a cross-check only. | D16, sections 4, 6, 11 (6a, 6c), 15 |
| R5 | **The take record** carries the intent, the rules id and hash, overrides (empty in S0), a curves summary with hashes, the measured control map and the state hash, and reserves `practice: null`, so S1, S2 and solo practice extend `v: 1` without a migration. A silent render is recorded as `silent`, never `played`. | D17, section 9 |
| R6 | **The ladder** gains **SP, solo practice** (after S2, before S3); section 19 names what S1 and SP rely on from S0. Milestone budgets and the timeline are restated. | sections 13, 19, 20 |
| R7 | Anchors re-verified at `9ae5c29a`: only `config_models/experience.py` moved (+1 line from BF-1012 at :663), so its references shift by one (`TTSConfig` :829; validators :692-698, :700-706; AD-738f :677-683). | P12, section 4a, section 23 |

Unchanged and still open: the interface channels for the violin and the mic, WASAPI exclusive against ASIO, and retention stay `CAPTAIN-ANSWER` with their defaults (the Captain answers after the SWAM install). The framing ("Ezri, playing a synthesizer voice"), the creative-only tool, the per-crew allowlist, the GPL boundary and the BF-1015 collision watch stand as written.

`SPIKE-DEPENDENT` marks a value the Captain's spike settles. `CAPTAIN-ANSWER` marks a question asked on #1935; the contract uses the stated default until he answers.

---

## 1. Problem (premise table, each premise verified at `38e5de63`)

| # | Premise | Evidence |
|---|---|---|
| P1 | Nothing in ProbOS hosts an instrument or renders note events. | Absence: `rg -i music src/probos` finds only `creative/skills_registry.py:35,82,83`, the catalogue entry. No file in the repo (py/toml/ps1) imports `pedalboard`, `dawdreamer`, `sounddevice`, `mido` or `rtmidi`. |
| P2 | Music Composition exists only as a catalogue entry. | `src/probos/creative/skills_registry.py:82-86` (`"music_composition"`, media `("algorithmic", "procedural")`). |
| P3 | Creative output already has a writer, wired at boot. | `creative/output_writer.py:67-139` `CreativeOutputWriter.publish(author_callsign, topic_slug, content, *, medium, skill_id, department="", classification=None) -> str` writes `creative/{callsign}/{topic_slug}.md`; `startup/finalize.py:227-249` sets `runtime.creative_output_writer` when `creative_expression.enabled` (default True, `config_models/agentic.py:47-51`; `config/system.yaml:2323-2325`). |
| P4 | A records write can update a file in place. | `knowledge/records_store.py:811-825` (AD-550: keeps `created`, increments `revision`). |
| P5 | The operator-tool pattern exists: a worker in the repo, its own venv under gitignored `tools/`, reached over a JSON-lines pipe. | `scripts/kokoro_worker.py:1-30,171-220`; `scripts/kokoro-fetch.ps1:66-107` (uv venv; checks the venv cannot `import probos`); `.gitignore:3` `/tools/`; `THIRD_PARTY_LICENSES.md:169-174`. |
| P6 | The resident voice service is built around the Piper/Kokoro shape (text plus `output_file` in, a path line out, LRU per key) on a voice executor shared with TTS. | `audio/tts/resident.py:103-127` (`WorkerKey`), `:289-331` (`_request`), `:481-531` (`VoiceSynthesisService`, `VOICE_EXECUTOR_WORKERS = 4`). |
| P7 | DM tools are registered in `WorkItemAgenticExecutor._run_reserved`, one idempotent block per tool, then joined into a single offer. | `cognitive/agentic_dispatch.py:3284-3308` (the AD-1229 block, the model for ours) and `:3635-3643` (the `tool_ids` union). |
| P8 | Plan mode keeps only the tools on an explicit list. Agent work is confined. An unlisted tool is `critical`. | `agentic_dispatch.py:3657-3659`; `cognitive/agent_mode.py:68-83` (`PLAN_MODE_TOOL_IDS`); `agentic_dispatch.py:3661-3662` (`confine_calls`); `tools/effect_tiers.py:31-55` (a tool missing from both sets is `TIER_CRITICAL`). |
| P9 | A tool's context carries `agent_id` and `thread_id`. The `thread_id` is the chat-thread store's id. | `agentic_dispatch.py:4056-4062`; `cognitive/cognitive_agent.py:980-1000` (BF-698: the 1:1 turn's thread is the store's). |
| P10 | The Captain's words (typed, or spoken through STT) are stored in the chat thread with `role="captain"`. | `routers/agents.py:2991` (`runtime.chat_thread_store`), `:3050-3056` (`append_message(..., author_id="captain", role="captain", ...)`); `threads/__init__.py:189-196` (`ChatThreadMessage`: id, thread_id, author_id, role, body, created_at, metadata), `:1560-1567` (`list_messages(thread_id, *, limit=200, before=None, newest=False)`). |
| P11 | The conversational loop runs only for a 1:1 `direct_message` with `dm_agentic.enabled`. | `cognitive_agent.py:4884-4913`. |
| P12 | Agent identity comes from the registry, so the allowlist keys on `agent_type`. The callsign can change: Ezri's profile callsign is still "Troi". | `agentic_dispatch.py:526-565` (`resolve_agentic_identity` → `agent_type`); `config/standing_orders/crew_profiles/counselor.yaml:1-2` (`callsign: "Troi"`, VRM `Ezri.vrm`); `config_models/experience.py:677-683` (AD-738f keys voices by `agent_type`; :676-682 at `38e5de63`). |
| P13 | The Babyface Pro's WDM endpoints come in stereo pairs. The vessel PC had no instrument plug-in on 2026-11-28; the Captain is installing **SWAM Violin** on it (2026-11-29). | `prompts/_ad1378_machine_facts.md` (the orchestrator's read-only measurement, 2026-11-28); `prompts/_ad1378_captain_1129.md:4`. |
| P14 | SWAM produces no sound without an Expression controller, defaults Expression to CC11, cannot be driven by velocity alone, and lets the user remap every controller (including 14-bit CC and NRPN in Solo Strings v3). Factory maps for vibrato depth/rate (CC1/CC19) come only from a third-party extraction, and bow controls may have no default CC. | Audio Modeling KB ("Expression controller not received"; "only note-on velocity?"); SWAM Solo Strings v3 feature list; KVR post (section 16). Not verified on the Captain's install: spike B7 measures it. |
| P15 | BF-1012 set the house pattern for intent → rules: a named intent looks up one shared rule table (`intent_rules` in `ui/src/audio/modulation_manifest.json`), and the record names the rule, not an observation. | `src/probos/avatars/telemetry.py:63,284` (`intent_rule_factors`); `audio/tts/kokoro_backend.py:73-83`; `audio/tts/delivery.py:158`. |

## 2. Overview

S0 has three pieces plus the performer layer between the tool and the host, and none of them touches `ui/`. **The performer layer** (`probos.music.performer`, section 7b) is ProbOS-side and pure: the tool hands it the validated notes and Ezri's intent; it returns breakpoint curves for the controls the host names (expression, bow pressure, vibrato depth, vibrato rate) and the legato joins, under the rule table whose version and hash go into the take record.

1. **The music host.** `scripts/musichost_worker.py` is one resident process the runtime supervises. It runs from the operator venv `tools/musichost/venv`, which cannot import `probos`. Its protocol is a host-agnostic JSON-lines exchange (section 6). Note events go in and a played/failed status comes out. The worker reads the operator's `tools/musichost/host.json` (engine, instrument, output device, control map, safety limits). An engine adapter inside the worker loads the instrument, **renders the phrase and click offline**, caps the peak level and plays the buffer through WASAPI. S0 is call and response (BF-932 puts a reply 19 to 41 s after the prompt), so offline render is enough; real-time playing is S4's problem. In ProbOS, `probos.music.host_client.MusicHostClient` supervises the worker: start, hello, play, stop, health, restart budget, shutdown.
2. **The creative tool `play_synth_phrase`.** It is offered only to a crew member whose `agent_type` is on `music.crew_allowlist` (empty by default), and only on a root conversational run (not plan mode, not confined agent work, not a delegated or crew child). It validates a phrase given in beats, converts it to seconds, has the host play it, and tells the agent plainly what happened. It never claims she heard anything.
3. **The practice record.** `probos.music.practice_record.PracticeRecordService`, not the tool, writes one Ship's Records entry per take through `CreativeOutputWriter`: `creative/{callsign}/music-take-{UTC stamp}-{take8}.md`. The format is fixed and versioned (`v: 1`). The verdict is the Captain's own chat messages in the take's thread after the take started, copied verbatim. It is bound when her next take in that thread is requested; until then it shows as `pending`. No audio is stored.

**Rejected heavier designs (one line each):**
- *Reuse `VoiceSynthesisService`*: its line protocol carries text and `output_file` only, it has no request ids and no stop that can arrive mid-request, and a 30-s phrase would take one of the four voice-executor slots that Ezri's TTS replies need (P6).
- *A persistent lesson service with its own store*: that is S2 (the four-beat loop and retention). S0 needs one record per take, and Ship's Records already versions and indexes entries.
- *A Captain-only verdict route or UI*: the Captain gives his verdict by voice, and his voice already lands in the chat thread (P10). Reading it there is honest (verbatim, no agent paraphrase) and needs no UI.
- *A compiled host on the VST3 SDK (now MIT) with PortAudio*: fully permissive, but weeks of C++ against a 2026-12-20 target. Recorded as the long-term option (section 3, H4).
- *Real-time streaming (pedalboard `AudioStream`, MIDI clock sync)*: S4.
- *The performer inside the worker*: the rules would sit outside ProbOS's tests and record, and depend on the engine; the protocol would have to carry the rules hash back anyway.
- *Agent-authored raw control points alongside the intent*: two levers on one sound, hundreds of numbers for the LLM to write, and a sound change no longer traceable to the rules alone. Ezri chooses the intent (the Captain's wording); SP adjusts rules, not points.
- *Dense pre-sampled curves on the wire*: about 18,000 points for a 45-s phrase, and the sampling rate and CC resolution are engine facts. Breakpoints plus `interp` cross the boundary; the worker expands them.
- *A learned or optimised performance model*: the Captain wants every change to be Ezri's choice and traceable (SP condition 1). A fixed, versioned rule table is that.

## 3. The host decision, ranked (licences checked 2026-11-28)

| Rank | Host | Licence (checked today) | Hosts | Audio out | Risk |
|---|---|---|---|---|---|
| **H1 (chosen, conditional on G-B1, G-B2, G-B3, G-C1)** | Python worker venv with **`pedalboard`** for the plug-in and offline render, and **`sounddevice`** for output | pedalboard **GPL-3.0** (README: "licensed under the GNU General Public License v3"; it statically includes JUCE 6 (GPLv3/commercial) and a VST3 SDK under GPLv3). sounddevice **MIT**. PortAudio **MIT-style** (non-binding requests only). numpy BSD-3. | VST3 instruments on Windows, rendered from MIDI messages (since 0.7.4). Parameters as attributes. `show_editor()` and state persistence are `SPIKE-DEPENDENT`. | Render to a buffer, then `sounddevice` with `WasapiSettings(exclusive=True)` | GPL, held behind the process boundary. Kontakt/iLok in a headless JUCE host is not established. A plug-in detected as an effect (pedalboard #255). |
| H2 (fallback if G-B1 fails on H1 only) | **DawDreamer** | **GPL-3.0** (README). | VST2/VST3 instruments; `add_midi_note(note, vel, start, dur)`; beat/PPQN timing; parameter automation. **Open issue #180: Kontakt 7.6 does not open** (Oct 2023). | Offline `render()`, then `sounddevice` | The same GPL boundary. The Kontakt risk is no smaller. |
| H3 (fallback for G-B3/G-C1: Kontakt, iLok, or a modelled instrument that wants its own app) | **MIDI out to the vendor's standalone app or the Captain's DAW**, over a Windows MIDI Services loopback port, using `mido` + `python-rtmidi`, with the click from `sounddevice` | Windows MIDI Services **MIT** (open source; loopback endpoints built into Windows 11 24H2/25H2, rolled out from 2026-02-17). mido **MIT**. python-rtmidi: verify `License` with `pip show` at install (RtMidi is modified-MIT). | Whatever the vendor app hosts. Activation stays in the vendor's GUI, which removes the headless-activation risk. | The vendor app's own driver (ASIO or WASAPI) | No offline render, so the peak cap is the app's job. Python scheduling jitter of a few ms (fine for call and response). Needs the vendor app running. The Windows MIDI Services runtime is the Captain's install. |
| H4 (long term, not this target) | A small compiled host on the **VST3 SDK 3.8 (MIT since 2025-10-29)** with PortAudio (MIT) | Fully permissive. | VST3 | PortAudio WASAPI | Too much C++ for the target. Revisit at S4. |

**JUCE** (inside pedalboard and DawDreamer): JUCE 8 modules are dual-licensed AGPLv3 / commercial (JUCE `LICENSE.md` as quoted; Wikipedia). JUCE 6 inside pedalboard is GPLv3. Either way JUCE stays inside the worker venv. **ASIO**: Steinberg added a GPLv3 option to the ASIO SDK alongside its proprietary licence (press release 2025-10-15). An ASIO-enabled PortAudio would also be GPL-side and allowed in the worker only. Default **WASAPI exclusive** stands (the Captain's constraint), and ASIO is a spike option (A4), not a dependency.

**Host-agnostic by construction:** the protocol (section 6) carries only seconds, MIDI numbers and control names. The engine name is a field of `host.json` that only the worker reads. Changing from H1 to H2 or H3 means a new engine class inside `scripts/musichost_worker.py` and one `host.json` field. ProbOS code, config and tests do not change.

## 4. The spike plan, corrected (the orchestrator runs it with the Captain; record each gate's outcome on #1935)

Scratch directory outside every repo, for example `C:\scratch\musichost-spike\`, with its own `uv venv --python 3.12`. Throwaway scripts only.

**S-0, before touching audio: inventory.** Answered 2026-11-29: the lessons run on the vessel PC, and the instrument is **SWAM Violin**, installed there by the Captain (P13). **The spike starts only after he reports the install.** Record: the SWAM version, the VST3 path (do not assume one; list `C:\Program Files\Common Files\VST3\`), whether a standalone app was installed too (H3 needs it), and how it was authorised (Audio Modeling's installer or Software Center, online or offline, machine-bound or not). Still `CAPTAIN-ANSWER`: which Babyface output endpoint goes to his headphones (he will wear headphones in lessons), which endpoint the browser (TTS) uses, and the violin and mic input channels.

**A. Audio output (and the input meter S1 needs). `uv pip install sounddevice numpy`.**
- A1: `sd.query_hostapis()` and `sd.query_devices()`; record the WASAPI names of the Babyface endpoints.
- A2: open **output** on the chosen endpoint with `WasapiSettings(exclusive=True)` at 48 kHz, 16- or 24-bit (exclusive mode needs a format the hardware takes). Play a 440 Hz sine at **−30 dBFS** for 1 s.
- A3 (blind spot: **exclusive mode locks the endpoint**): while the browser plays a TTS reply on its endpoint, open the instrument endpoint in exclusive mode, and the reverse. Record what fails and how (error, silence, glitch).
- A4 (optional): set `SD_ENABLE_ASIO=1` and see whether `ASIO Fireface USB` appears as a host API. Record only. The default stays WASAPI.
- A5 (for S1, no storage): open the violin **input** channel alone (exclusive if possible), print per-channel RMS once a second for 10 s while he plays an open string, and **discard every buffer in the callback**. Confirm the speech-mic channel reads near silence while only the violin plays.

**B. The plug-in (H1), SWAM Violin. `uv pip install pedalboard mido numpy`.** Every render below is offline and at 48 kHz; play nothing aloud until B5. Use the pedalboard MIDI form `plugin(messages, duration=..., sample_rate=48000)`; `show_editor()` may only be called on the main thread.
- B1, load and headless activation: in a fresh process that has never shown SWAM's GUI, `load_plugin(path)`. Record `is_instrument`, the load time, whether any window or dialog appeared, and the full `plugin.parameters` list (name, range, current value); mark the ones for expression, bow pressure, bow (exciter) position, vibrato depth and vibrato rate. Then render A4 (velocity 64, 1 s) **twice: with no CC, and with CC11 = 90 sent at t = 0**. Expected (P14): the first near-silent, the second not. Print both peaks in dBFS.
- B2, CC response: render a C major scale at 80 bpm with a CC11 ramp 40 → 110 and a CC1 ramp 0 → 100, then the same with the matching parameters moved by `raw_value` between 10-ms chunks (`reset=False` after the first chunk). Listen at low level. Record which path reaches the sound, and whether chunked rendering clicks.
- B3, saved state: open `show_editor()` once (main thread), choose the patch, and in SWAM's MIDI panel **check every controller assignment; if bow pressure has no CC, assign it one free CC (for example CC2) and note it**. Save `raw_state` (and `preset_data` as a second copy) into the scratch directory. Restart the process, load headless, set `raw_state`, and compare every parameter value with the saved list, then render B1's second note again. Pass: same values, same sound, no editor. (An invalid state can crash the process: that is the restart budget's job, section 6.)
- B4, timing: render a 30-s phrase **with four curves at 100 Hz** (about 12,000 control events); it must take 10 s or less. If any control needed the parameter path in B2, time the chunked render too.
- B5: play the B2 render through the A2 stream; record the time from the render call to the first sample out.
- B6 (S4 information only): try `AudioStream` and record the latency. S0 does not use it.
- **B7, the controller map, read from the plug-in (this writes `host.json`'s `controls`).** After B3's restore, for each candidate CC in {1, 2, 5, 7, 9, 10, 11, 17, 19, 20, 21, 64}, then 0 to 119: render a held A4 (CC11 = 80) with the candidate at 20 and at 100. Record, per CC, (a) which `plugin.parameters` value moved after the render (the plug-in's own mapping, if the JUCE host's VST3 MIDI mapping reflects it back), and (b) the RMS (dB) and spectral-centroid (Hz) differences between the two renders. A CC whose parameter moved, or whose difference exceeds 1 dB or 50 Hz, is mapped. Cross-check against the vendor documents (Expression CC11 per the KB; vibrato depth CC1 and rate CC19 per the third-party extraction, unverified) and record any disagreement: **the measurement wins**. For a 14-bit mapping, repeat with the LSB at CC n+32. Output: the JSON `controls` block for `host.json` (logical name → `{"cc": n}`, `{"cc": n, "lsb_cc": m}` or `{"param": "<name>"}`), posted on #1935. The Captain pastes it into `tools/musichost/host.json` at the live check (section 15, step 2); `musichost_smoke.py --controls` (M6) repeats the measurement against the real worker after any preset change.
- B8, curves and legato: render the first Twinkle phrase with hand-written curves equal to the `test_golden_captains_example` fixture (M1b; the spike may copy its JSON) and the notes joined pairwise. Listen: does expression shape the dynamics, does vibrato start late on the long note, and do joined notes (next note-on sent **before** the previous note-off at the same instant) give SWAM's legato transition rather than a new bow? If not, repeat with the previous note-off delayed by 0.02 s, then 0.05 s; record the smallest delay that gives legato (`host.json` `legato_overlap_s`).
- B9, headless hygiene: a 60-s held note has no dropouts or periodic silence (an unauthorised SWAM may run in a demo mode instead of refusing to load: check the waveform's RMS per 0.5 s); the process exits within 3 s after `del plugin` (record a hang at unload); CPU returns to idle after a render.
- If B1 fails, repeat B1 to B4 and B7 with `uv pip install dawdreamer` (H2).

**C. The fallback (H3).** C4: start SWAM's standalone app, create a Windows MIDI Services loopback endpoint (the Captain installs the Tools himself), select it as the app's MIDI input, and send B8's notes and curves with `mido` at their times. Record whether CC11 shapes the sound and whether the same B7 map holds (the standalone app keeps its own MIDI map). The earlier C1 (Kontakt) and C2 (iLok) cases are out of scope for SWAM; B1 and B9 cover its activation.

**Go/no-go gates and what each outcome decides**

| Gate | Pass | Fail means |
|---|---|---|
| G-A2 | Exclusive output plays at 48 kHz | `host.json` `"exclusive": false` (shared mode). No host change. |
| G-A3 | The instrument and TTS endpoints can coexist (different endpoints, or the stream opened per phrase) | Use shared mode, or route TTS to another endpoint (`CAPTAIN-ANSWER`). The worker already opens the stream per phrase. |
| G-B1 | Loads as an instrument headless and renders non-silent audio once CC11 is sent | H2, then H3. |
| G-B2 | **Expression reaches the sound** (B1's second render non-silent; B2's CC11 ramp audible) | **Hard gate for SWAM** (P14: silent without expression). H3, where SWAM's own app receives CC11 over MIDI. |
| G-B3 | Headless state restore gives the same parameter values and sound | H3. |
| G-B4 | A 30-s phrase with four curves renders in 10 s or less | Lower `music.max_phrase_seconds`, or raise `RENDER_MARGIN_S` (the measured time plus 50%); `control_rate_hz` 50 if the CC count dominates. |
| G-B7 | Expression is mapped; vibrato depth, vibrato rate and bow pressure each mapped or knowingly absent | Not a blocker beyond expression: an unmapped control is left out of `host.json`; the performer drops its curve and the record lists it (`dropped_controls`). |
| G-B8 | Joined notes play legato with `legato_overlap_s` at most 0.05 | Not a blocker: `legato_overlap_s: 0.0`, and legato is carried by the expression curve alone (recorded on #1935). |
| G-C1 | B1 shows no dialog and B9 shows no dropouts (activation works headless) | H3. |

**What you must NOT do on the Captain's machine:** install anything outside the scratch directory (no system pip, no drivers, no loopMIDI or Windows MIDI Services Tools without his say-so); change Windows default devices, RME TotalMix routing or driver settings (he does those himself); activate, deactivate or move a plug-in licence; touch `D:\ProbOS`, the vessel or its `config/system.yaml`; record anything, write any audio buffer to disk or leave a capture running (A5 prints numbers only); open exclusive mode on a device he is using for a call; play anything above −20 dBFS through headphones before he has set the level; leave a process running after the spike.

## 5. Decisions

| # | Decision | Reason |
|---|---|---|
| D1 | H1, conditional on G-B1, G-B2, G-B3 and G-C1, with H3 as the fallback per instrument. M6 builds only the engine the spike selects. | Pip wheels, VST3 instruments, offline render, and a peak cap before playback. The others are fallbacks, not speculative code. |
| D2 | A new sibling client `probos.music.host_client`, not `VoiceSynthesisService`. It reuses `trusted_command_env` (`execution/command_env.py`, imported at `resident.py:47`), the BF-280 pattern (`subprocess.Popen` in a thread, never an asyncio subprocess) and BF-918's stderr-to-file. | P6. A 30-s phrase must not starve TTS, and it needs a stop that can arrive mid-request. |
| D3 | **The GPL boundary placement:** the worker lives in the repo at `scripts/musichost_worker.py` (Apache-2.0). Its module level imports only the stdlib. GPL and other third-party packages (`pedalboard`, `sounddevice`, `numpy`, `mido`) are imported only inside the engine loaders, as `kokoro_worker.load_engine` does (`scripts/kokoro_worker.py:194-203`). It runs only from `tools/musichost/venv`, which cannot import `probos` (the installer checks), and it exchanges only note events, control names and status (arm's length; `THIRD_PARTY_LICENSES.md:68-71`). No module under `src/probos` imports any of them, and a test enforces this. | The AD-738g precedent already runs GPL code (phonemizer, espeak-ng) in a repo worker's process (`THIRD_PARTY_LICENSES.md:172-174`). A direct import is the same boundary: Apache-2.0 code combined with GPLv3 code at run time on the operator's machine, never distributed together. The register entry (M6) records it. The Captain may overrule this; the alternative is an installer-written worker outside the repo, which would then be untested. |
| D4 | Machine and engine settings live in the operator's `tools/musichost/host.json`, which only the worker reads. `system.yaml` gets five fields (D7). | Keeps `SPIKE-DEPENDENT` choices (engine, device, control map) out of the config contract and its baselines. A host swap does not change the config facade. |
| D5 | Offline render, then play. The worker scales a render whose peak exceeds `host.json` `max_peak_dbfs` (default −6 dBFS) down to that peak, and logs it. | Hearing safety with headphones (blind spot). It is the same code path for every engine that renders. |
| D6 | The click is rendered by the worker into the same buffer as the instrument, sample-aligned: count-in beats plus the phrase's beats, accent on beat 1 of each bar, at `host.json` `click.level_dbfs` (default −18). | One clock. The Captain plays against what he hears. With H3 the click is played by `sounddevice` while MIDI is scheduled against the same `perf_counter` start. |
| D7 | Config `music` (new `MusicConfig`), **off by default**: `enabled: false`, `crew_allowlist: []` (agent types), `python_path`, `host_config_path`, `max_phrase_seconds: 45`. | The Captain enables it per crew member (agent type is stable; callsigns change, P12). |
| D8 | "Creative, no write or approval effects" means: (a) the tool's only effect is sound from the Captain's interface; (b) the agent names no path, no record content and no recipient, and the practice record is an audit of the take that the **service** writes, with content fixed by the service (note events as validated, timestamps, outcome, the Captain's words); (c) it needs no approval on its one intended route (the Captain's 1:1 turn, enabled per crew member by him); (d) it is withheld from plan mode (not in `PLAN_MODE_TOOL_IDS`), withheld from confined agent work and delegated or crew children (not offered), `critical` by omission in `effect_tiers` (not added to either set), and serial (not in `PARALLEL_SAFE_TOOL_IDS`). | P8. Membership is the only way in, and S0 adds none. |
| D9 | The verdict comes from the chat thread (P10): every `role == "captain"` message in the take's thread with `take.started_at < created_at <` (the next take's `requested_at`, or the time of binding), at most 3 messages, each cut to 2,000 characters with `"truncated": true`, verbatim. It is bound when her next take in the same thread is requested. A take with nothing to bind keeps `"status": "pending"`, and a process restart leaves an unbound take `pending`. S2's lesson service binds explicitly. | Honest and verbatim, with no UI. Pending is stated, never guessed. |
| D10 | One record entry per take, not per session. | Bounded size (at most 256 notes), and a verdict rewrite touches one file. S2 groups takes by `session` fields. |
| D11 | Audio retention (`CAPTAIN-ANSWER`). Default: **no audio is written anywhere**. The protocol has no audio-file field in v1. | The default the Captain set. A later opt-in adds an optional field (protocol versioning, section 6). |
| D12 | The tool also refuses unless the context's `thread_id` names a chat thread in `runtime.chat_thread_store` whose `participants` include the agent. | Keeps a scheduled or task run without a conversation from playing through the Captain's speakers (blind spot). An AD-1165 promoted turn keeps its thread and may still play, which is intended. |
| D13 | One phrase at a time ship-wide. A second call while one is playing gets `busy`. No queue. | One instrument and one pair of ears. |
| D14 | **Curves on the wire (protocol v1):** each curve is `{"name", "interp": "linear" \| "step", "points": [[time_s, value], ...]}`. Times are **seconds from the phrase start (after the count-in)**, finite, at least 0, at most the phrase's total seconds, non-decreasing (equal times allowed: the later point wins, which gives a jump). Values are **floats 0.0 to 1.0**, finite. Caps: `MAX_CURVE_POINTS = 1200` per curve, `MAX_PHRASE_CURVE_POINTS = 4096` per phrase, at most 8 curves, names unique. **The worker** expands them (one pure stdlib function, `expand_curves`): linear segments sampled at `host.json` `control_rate_hz` (default 100, 25 to 200) plus every breakpoint; values quantised per the control map (7-bit `round(v*127)`; 14-bit `round(v*16383)` as MSB on `cc` then LSB on `lsb_cc`; a parameter gets `raw_value = v`); an event equal to the previous one for its target is dropped; **each curve's first value is sent at render time 0 (the start of the count-in)**, so no note starts from a stale or zero controller. More than `MAX_CONTROL_EVENTS = 50000` expanded events is `bad_request`; a curve name missing from the map is `unknown_control`. Parameter targets render in `PARAM_BLOCK_S = 0.01` chunks (`SPIKE-DEPENDENT`, B2/B4). | The Captain's decision (curves from S0, `_ad1378_captain_1129.md:8`). Seconds, control names and unit floats keep the protocol host-agnostic (section 3); 7-bit or 14-bit, CC or parameter, and the sampling rate are engine facts in `host.json`. A curve's first value at render start matters for SWAM, which is silent at expression 0 (P14). |
| D15 | **The performer layer is ProbOS-side** (`src/probos/music/performer.py`, stdlib only, Apache-2.0), between `validate_phrase` and the host. It is pure and deterministic: no clock, no randomness, output rounded (times to 1e-6 s, values to 1e-4). Its rules are one module constant `RULES_V1` (section 7b) with `RULES_ID = "builtin/1"`, `RULES_VERSION = 1` and `RULES_SHA256` = sha256 of the table's canonical JSON (`sort_keys=True, separators=(",", ":"), ensure_ascii=True`). A test pins the hex, so a rule edit without a version bump fails (traceability). Each rule has a quantity `k` (default 1.0, bounds 0.0 to 2.0; 0 disables it), KTH-style. `perform` accepts `overrides` (rule name → `k`) and records them; S0 passes none. It **shapes curves and legato joins only**: it never changes a pitch, onset, written duration, velocity, tempo or note count. | The Captain's decision (rules recorded, Ezri chooses the intent). ProbOS-side keeps the rules in the record and the tests and away from the GPL side; the KTH rule quantity is the established form for "one adjustment" (section 16), which SP needs. A code constant avoids package-data plumbing (`pyproject.toml:177` has `packages.find` and no package-data). |
| D16 | **"Read from the plug-in" means measured, not documented.** The spike's B7 measures SWAM's controller map after the saved state is restored (the map lives in SWAM's state and the Captain may remap it), with the vendor documents as a cross-check only. At run time: the worker checks at start that every `{"param": ...}` name exists in the plug-in's parameter list (else exit 2 naming it); hello reports the map it uses and the sha256 of the state file; the new op `probe` re-measures each mapped control's effect offline (no audio played or kept); `musichost_smoke.py --controls` prints it. | P14: the only source for most of SWAM's defaults is a third-party extraction, and bow pressure may be unmapped. The record carries the map and the state hash, so a change of sound traces to rules, map or preset. |
| D17 | **A silent render is not a take that played.** The play reply carries `peak_dbfs` (before scaling; `null` for an engine that does not render, H3). Below `SILENT_DBFS = -70.0` the tool answers `not_played`, reason `silent`, sets `ToolResult.error`, and the record says `outcome: "silent"`. | SWAM renders silence when expression is unmapped or zero (P14); reporting `played` would tell Ezri and the Captain something false. |
| D18 | **Ezri chooses the intent, not the points.** The tool accepts a closed-vocabulary `intent` object and per-note `marks` (section 7); it no longer accepts `controls`. | The Captain's wording ("Ezri chooses the intent"); one lever per sound keeps every change traceable to the rules (rejected design, section 2). |

## 6. The worker boundary and protocol (v1)

**Process.** `MusicHostClient` starts `<python_path> -I scripts/musichost_worker.py --host-config <host_config_path>` with `env=trusted_command_env()`, stdin and stdout as pipes and stderr to `<tempdir>/stderr.log`. Paths are anchored as Kokoro's are (`audio/tts/piper_backend.py:62-67` `anchor_install_path`; `:70-82` `resolve_executable_path`; AD-1025). It starts lazily on the first call. There is no prewarm in S0: a follow-up, since Kontakt load time is `SPIKE-DEPENDENT`.

**Lines.** One ASCII JSON object per line each way (`json.dumps(..., ensure_ascii=True)`). Every request has `"v": 1`, a 32-hex `"id"` and an `"op"`. Every reply has `"v": 1`, the same `"id"` and `"ok"`.

| op | Request fields | Reply on success | Notes |
|---|---|---|---|
| `hello` | none | `engine`, `engine_version`, `instrument` (display name, ≤ 120 chars), `controls` (sorted list of names, ≤ 32), `control_map` (name → `"cc11"`, `"cc1/33"` for a 14-bit pair, or `"param:<name>"`), `control_rate_hz`, `legato_overlap_s`, `state_sha256` (of the state file's bytes, or `null`), `pitch_range` `[lo, hi]`, `sample_rate`, `output` (device name), `exclusive` (bool), `max_peak_dbfs` | Sent once after spawn. The client caches the answer. |
| `play` | `phrase`: `{"notes": [{"pitch": int, "start_s": float, "dur_s": float, "vel": int, "join": bool}], "curves": [{"name": str, "interp": "linear" \| "step", "points": [[float, float], ...]}], "click": {"bpm": float, "count_in": int, "beats": int, "beats_per_bar": int} \| null, "tail_s": float}` (curves per D14; `join` true means "legato into the next note": the worker sends that next note-on before this note-off at the shared instant, delaying this note-off by `legato_overlap_s`) | `played_s` (float), `peak_dbfs` (float before scaling, or `null`), `peak_scaled` (bool), `control_events` (int, after expansion), `started_ns`, `ended_ns` (the worker's `perf_counter_ns`; logs only) | Blocks until played. While playing, the worker still reads lines: `stop`, `health` and `shutdown` are served, and another `play` or `probe` gets `busy`. |
| `probe` | `controls`: list of names, or `null` for all mapped | `effects`: name → `{"rms_db_delta": float, "centroid_hz_delta": float, "param_moved": str \| null}` | Offline only: renders a held note (A4 if in range, else the range's midpoint; expression 0.6) with the control at 0.2 and at 0.8; plays nothing and keeps nothing. The next `play` re-sends every curve's first value at render start (D14), so a probe leaves no controller behind. An engine that cannot render (H3) answers `unsupported`. |
| `stop` | `target` (the play's id) | `{}` | The play then replies `ok: false, error: "cancelled"`. |
| `health` | none | `state` (`idle` or `playing`) | |
| `shutdown` | none | `{}` | Then exit 0. End of stdin also exits 0. |

**Error replies:** `{"ok": false, "error": <code>, "detail": <≤ 300 chars>}`, from a closed set: `bad_request`, `unknown_op`, `unknown_control`, `out_of_range`, `busy`, `cancelled`, `device_unavailable`, `device_busy`, `render_failed`, `no_instrument`, `unsupported`.
**Forward compatibility inside v1:** the worker rejects an unknown request field (`bad_request`); `decode_reply` **ignores unknown reply fields** (it still checks the exact type of every field it knows), so a later worker may add optional reply fields (S1's or SP's features) without a version bump. The op names `render` and `analyse` are reserved for SP (render without playing, and feature extraction inside the worker) and must not be used for anything else.
**Exit codes:** 0 (EOF or shutdown), 2 (cannot start: unreadable `host.json`, unknown engine, the engine import fails, the instrument does not load; stderr says which), 3 (an unreadable line), 4 (a request with `v != 1`). `stdout` is reserved for protocol lines (`sys.stdout = sys.stderr` after taking the binary stdout, as `kokoro_worker.py:212-214` does).

**ProbOS-side timeouts** (constants in `probos.music.host_client`, all `SPIKE-DEPENDENT` and set from the spike in M6): `HELLO_TIMEOUT_S = 90.0` (spawn plus plug-in load); play deadline = `count_in + phrase + tail` in seconds plus `RENDER_MARGIN_S = 20.0`; `STOP_GRACE_S = 3.0` (after a `stop`, kill if no reply); `HEALTH_TIMEOUT_S = 5.0`.

**Crash and restart.** A worker that exits mid-play makes that call return `host_failed`, with the exit code and a stderr tail of at most 500 bytes in the log only (P6 precedent `_STDERR_TAIL_BYTES`). The next call respawns it. At most `MAX_RESTARTS = 3` spawns in any rolling `RESTART_WINDOW_S = 600`; past that the client answers `host_unavailable` without spawning until the window clears, so a crashing plug-in does not reload in a loop. A worker that exits 2 at start returns `host_unavailable`, with the worker's first stderr line in the log. A hello saying `no_instrument` returns `no_instrument`. The vessel keeps running in every case. Every path is log-and-degrade.

**Shutdown.** `MusicHostClient.close()` is synchronous and idempotent and never raises. It sends `shutdown`, waits 1 s, kills, closes the pipes and removes the tempdir. It is called from `startup/shutdown.py` next to `_close_voice_synthesis` (`:1667-1668`).

**`tools/musichost/` layout (operator, gitignored):** `venv/` (uv, Python 3.12), `host.json` (the Captain's), `host.example.json` (written by the installer, never overwriting `host.json`), and `state/` (plug-in state if B3 needs it; `SPIKE-DEPENDENT`).

**`host.json` v1** (read only by the worker; the worker validates it at start and exits 2 naming the first bad key):
```json
{"v": 1, "engine": "pedalboard",
 "instrument_path": "C:/Program Files/Common Files/VST3/<SWAM Violin path from S-0>.vst3",
 "instrument_state_path": "tools/musichost/state/swam-violin.state",
 "output": {"device": "<WASAPI device name from A1>", "channels": [1, 2], "exclusive": true, "sample_rate": 48000},
 "pitch_range": [55, 100], "max_peak_dbfs": -6.0,
 "click": {"level_dbfs": -18.0},
 "control_rate_hz": 100, "legato_overlap_s": 0.0,
 "controls": {"expression": {"cc": 11}, "vibrato_depth": {"cc": 1},
              "vibrato_rate": {"cc": 19}, "bow_pressure": {"cc": 2}}}
```
The `controls` values above are placeholders: **the Captain pastes the block B7 measured** (D16). A control maps to `{"cc": 0-127}`, `{"cc": 0-31, "lsb_cc": cc+32}` (14-bit) or `{"param": "<plug-in parameter name>"}`. The performer's names are `expression`, `bow_pressure`, `vibrato_depth` and `vibrato_rate` (section 7b); a name it does not know is accepted and simply never driven in S0. `legato_overlap_s` is 0.0 to 0.05 (B8); `control_rate_hz` 25 to 200 (B4). `pitch_range` [55, 100] is the violin's G3 upward. The Captain edits this file once per instrument or preset.

## 7. The note-event model (`probos.music.phrase`, pure, stdlib only)

The agent writes in beats. ProbOS validates the phrase and converts it to seconds for the worker.

- **Phrase (tool input):** `tempo_bpm` (number, 30 to 240), `key` (string, ≤ 24 chars, for example `"D major"`, recorded as given, no music theory checked), `time_signature` (`"N/D"`, N 1 to 12, D in {2, 4, 8}; default `"4/4"`), `count_in_beats` (int, 0 to 8, default 4), `click` (bool, default true), `title` (string, ≤ 80 chars, optional), `notes` (1 to 256), `intent` (object, optional; every key optional, defaults filled).
- **Note:** `pitch`: an int 0 to 127, or a name matching `^[A-G](#|b)?(-1|[0-9])$` (C4 = 60, A4 = 69). `beat`: a number ≥ 0 from the phrase start, after the count-in. `beats`: a number, more than 0 and at most 32. `velocity`: an int 1 to 127, default 80. `marks`: a list, at most 3, no duplicates, from `accent`, `tenuto`, `vibrato`, `no_vibrato` (`vibrato` and `no_vibrato` exclusive); default `[]`.
- **Intent (closed vocabulary, D18):** `dynamics` `pp|p|mp|mf|f|ff` (default `mf`); `shape` `steady|crescendo|diminuendo|swell` (default `steady`); `shape_amount` `slight|moderate|strong` (default `moderate`); `articulation` `legato|detache|staccato|marcato` (default `detache`); `vibrato` `none|long_notes|all` (default `long_notes`); `vibrato_width` `narrow|medium|wide` (default `medium`); `vibrato_speed` `slow|medium|fast` (default `medium`); `bow` `light|normal|firm` (default `normal`). The Captain's example "legato, slight crescendo, vibrato on the long note" is `{"articulation": "legato", "shape": "crescendo", "shape_amount": "slight", "vibrato": "long_notes"}`. An unknown key or value is `invalid_phrase`, and the sentence lists the allowed values. The agent cannot pass `controls` or curves (an undeclared parameter, refused).
- **Limits:** every pitch inside the hello `pitch_range`. Total seconds = `count_in_beats*60/bpm + (max(beat+beats))*60/bpm + TAIL_S (1.0)`, which must be at most `music.max_phrase_seconds`. Every number finite (no NaN or inf, no bool where a number is expected). No unknown keys (`refuse_undeclared_params` for the top level; `bad_request` for nested ones).
- **Output:** `validate_phrase(raw, *, pitch_range, max_seconds) -> Phrase | PhraseProblem`. `Phrase` is a frozen dataclass holding the normalised beats form and the normalised `Intent` (frozen, defaults filled; for the record) and the seconds form (for the performer and the worker). `PhraseProblem` holds a closed `code` and one plain sentence naming the first problem, for example `"note 7: pitch G2 (43) is below this instrument's range (55 to 100)"`.
- **Cancellation:** if the tool's task is cancelled (the Captain stops the turn), the client sends `stop` and re-raises `CancelledError` after the play reply or after `STOP_GRACE_S`. The play deadline sends `stop` too. Shutdown sends `shutdown`.

## 7b. The performer layer (`probos.music.performer`, pure, stdlib only; D15)

**API.** `perform(phrase: Phrase, *, controls: Collection[str], rules: Mapping = RULES_V1, overrides: Mapping[str, float] | None = None) -> Performance`. `controls` is the hello's list; a curve for a control the host does not name is dropped and listed. `Performance` is frozen: `curves: tuple[Curve, ...]` (`Curve(name, interp, points: tuple[tuple[float, float], ...])`, sorted by name), `joins: tuple[bool, ...]` (one per note), `dropped_controls: tuple[str, ...]`, `rules_id`, `rules_sha256` (of the resolved table, base plus overrides), `overrides` (a sorted tuple of pairs). An override names a rule in the table and a `k` within its bounds, else `ValueError` (SP's tool will validate before calling). Helpers: `canonical_json(obj) -> bytes`, `curve_sha256(curve) -> str`, `summarise(performance) -> dict` (the record's `performer` block, section 9).

**What it may change:** the four curves and the joins. **What it may not:** any note's pitch, onset, written duration or velocity, the tempo, the note count, or the click. Joins are set only where a note ends exactly where the next begins (|gap| < 1e-6 s) and the articulation is `legato` and the next note has no `accent` (an accent asks for a new bow).

**`RULES_V1`** (values are normalised 0.0 to 1.0 controller positions; untuned starting points, which the Captain's verdicts and SP will move through versioned changes). `base` = the phrase's dynamic level; `T(t)` = the expression target at time `t`:

| Rule | `k` | Parameters | Effect (at `k`, clamped to 0.0 to 1.0) |
|---|---|---|---|
| `dynamic_level` | 1.0 | `pp .20, p .32, mp .44, mf .56, f .70, ff .84` | `base = 0.56 + k*(level - 0.56)` |
| `phrase_shape` | 1.0 | amounts `slight .08, moderate .15, strong .25` | over the span first onset → last note end, with `a = k*amount`: crescendo `base - a/2 → base + a/2`; diminuendo the reverse; swell up to `base + a/2` at the span's midpoint and back; steady 0. Evaluated at each note's breakpoint times. |
| `note_envelope` | 1.0 | per articulation `(attack_s, attack_from, release_at, release_to)`: detache `(.06, .70, .85, .85)`, legato `(0, 1.0, 1.0, 1.0)`, staccato `(.02, .60, .30, .35)`, marcato `(.03, 1.0, .40, .70)` | expression points per note (at most 4): onset `T*f(attack_from)`, onset+attack_s `T`, onset+release_at×dur `T`, note end `T*f(release_to)`, where `f(x) = 1 - k*(1 - x)`; a joined pair has no dip between its notes; duplicate times collapse. `tenuto` sets `release_at = release_to = 1.0` for its note. |
| `accent` | 1.0 | `boost .12` | an `accent` note's onset and attack points get `+ k*boost` |
| `bow_coupling` | 1.0 | bow `light .35, normal .50, firm .65`; `coupling .30` | bow pressure at each note's onset and end = `bow + k*coupling*(T - 0.56)` (2 points per note) |
| `vibrato_onset` | 1.0 | widths `narrow .25, medium .45, wide .65`; `long_note_s .50`; `delay_s .20`; `ramp_s .35` | a note vibrates when `vibrato == "all"`, or `"long_notes"` and `dur_s >= long_note_s`, or it is marked `vibrato`; never when marked `no_vibrato` or `vibrato == "none"`. Depth points (at most 4): onset 0, onset+delay 0, onset+delay+ramp `k*width`, end `k*width`, clipped at the note end by interpolation; a non-vibrating note gets 0 at its onset. |
| `vibrato_rate` | 1.0 | `slow .30, medium .50, fast .70` | one `step` point at 0.0: `0.50 + k*(speed - 0.50)` |

Every curve also gets a point at time 0.0 (the first note's onset value), so the worker sends a sensible value at render start (D14). `expression`, `bow_pressure` and `vibrato_depth` are `linear`; `vibrato_rate` is `step`. At 256 notes the counts are at most 1,025 / 513 / 1,025 / 1, inside D14's caps.

**Traceability.** The record names `rules_id`, `rules_sha256` and `overrides`, and summarises each curve with a hash (section 9), so the curves are reproducible from the record by `perform(notes, intent, rules, overrides)` and a sound change traces to a change in rules, overrides, the control map or the plug-in state. Changing `RULES_V1` means a new `RULES_VERSION` and `RULES_ID` (`builtin/2`), a new pinned hash and regenerated golden fixtures, in one commit that says why.

## 8. The creative tool `play_synth_phrase` (`src/probos/tools/synth_phrase_tool.py`)

- `tool_id` `"play_synth_phrase"`, `name` `"Play synthesizer phrase"`, `tool_type` `ToolType.UTILITY_AGENT`, following the AD-423a duck-typed protocol (`tools/message_receipts_tool.py:317-361`). `invoke` never raises except `CancelledError`.
- **Description (pinned verbatim as `DESCRIPTION`; the agent sees exactly this):**
  > Play a phrase on your synthesizer voice: a software instrument the Captain chose, sounding through his audio interface. This is you playing a synthesizer voice from note events, not playing a physical instrument, so describe it that way. You do not hear the result; the Captain's spoken reply is your feedback. Give the key and tempo the Captain asked for and the notes in beats. Choose how to perform it with the intent (dynamics, shape, articulation, vibrato, bow) and optional marks on single notes; your performer rules turn that into the instrument's expression, bow and vibrato, and never change your notes or their timing. The whole phrase plays as written, one phrase at a time. Each take is recorded in Ship's Records with your note events, your intent and the version of your performer rules, and the Captain's next words become his verdict, word for word. If the result says nothing was played, tell the Captain that plainly.
- **Schema:** the phrase fields of section 7, with `intent`'s keys as JSON-schema `enum`s and their defaults stated, and `notes[].marks` as an array of the four enum values. No `controls` property.
- **Invoke order:** (1) `refuse_undeclared_params`; (2) the agent is on the allowlist (resolved from `runtime.registry.get(agent_id).agent_type`; it is checked again here because the registry resolves every registered tool: BF-965, `agentic_dispatch.py:3650-3654`), otherwise `not_enabled`; (3) the D12 thread check, otherwise `not_in_conversation`; (4) `MusicHostClient.describe()` (hello), otherwise `host_unavailable` or `no_instrument`; (5) `validate_phrase`, otherwise `invalid_phrase` with its sentence; (5b) `perform(phrase, controls=hello.controls)` (pure; an exception here is a bug: log at ERROR and answer `invalid_phrase` with "the performer could not shape this phrase"); (6) `practice_records.open_take(...)` with the phrase and the performance, which binds the pending verdicts in this thread first (D9); (7) `MusicHostClient.play(phrase, performance)`; (8) `practice_records.close_take(take, outcome, ...)`, where a played reply with `peak_dbfs < SILENT_DBFS` is the outcome `silent` (D17).
- **Result** (`ToolResult.output`, always a dict):
  - played: `{"status": "played", "take_id", "record": "creative/<callsign>/music-take-....md" | null, "seconds", "notes", "instrument", "heard": false, "note": "The phrase played through the Captain's interface. You did not hear it; ask the Captain how it sounded."}`. If the record write failed, `"record": null` and `"note"` adds `"This take was not recorded."`
  - not played: `{"status": "not_played", "reason": <code>, "message": <one plain sentence>}`, with codes `not_enabled`, `not_in_conversation`, `host_unavailable`, `no_instrument`, `invalid_phrase`, `busy`, `cancelled`, `host_failed`, `timeout`, `silent`. `ToolResult.error` is set to the code for `host_unavailable`, `host_failed`, `timeout` and `silent`, so a fault observer sees real faults, and is `None` otherwise. Messages are pinned, for example `host_unavailable`: `"The music host is not running, so nothing was played. The Captain can run scripts/musichost_smoke.py to check it."`; `silent`: `"The instrument rendered silence, so nothing audible was played. The Captain can run scripts/musichost_smoke.py --controls to check its controller map."`
  - The played result also carries `"rules": "<rules_id>"` and `"dropped_controls": [...]`, so Ezri knows which of her intent's dimensions the instrument could not take.
- **Recorded outcomes:** a take that reached `play` is recorded as `played`, `silent`, `cancelled`, `host_failed` or `timeout`. A take that never reached `play` (codes before step 7, and `busy`) is not recorded.
- **Enabling it per crew member (the Captain adds this to `config/system.yaml` himself, then restarts):**
  ```yaml
  music:
    enabled: true
    crew_allowlist: [counselor]   # Ezri's agent type; add others later, one per line
  ```
  `dm_agentic.enabled` must also be true (P11), and `creative_expression.enabled` must stay true (its default). The boot log names each allowlisted type and the callsign it resolves to, or says it resolves to no crew member.

## 9. The S0 practice record (`src/probos/music/practice_record.py`)

- **Writer:** `PracticeRecordService(writer, threads, callsigns, *, clock=time.time)`. `writer` is `runtime.creative_output_writer`, `threads` is `runtime.chat_thread_store`, `callsigns` is `runtime.callsign_registry`. Methods: `async open_take(agent_id, agent_type, thread_id, phrase, performance, host) -> Take` (binds pending verdicts in that thread; returns a take with `take_id` = `uuid4().hex`), `async close_take(take, outcome, *, played_s=None, error=None) -> str | None` (writes the entry; returns the path, or `None` after a logged write failure). Pending takes are kept in memory per thread, at most 20 per thread (the oldest is dropped with a log line and stays `pending`).
- **Path:** `creative/{callsign}/music-take-{YYYYMMDDTHHMMSSZ}-{take_id[:8]}.md`, through `CreativeOutputWriter.publish(callsign, slug, content, medium="algorithmic", skill_id="music_composition")`, at the writer's default classification (`ship`). A verdict binding republishes the same path (AD-550 update in place, P4). The writer emits `CREATIVE_WORK_PUBLISHED` on each write; that is accepted and noted.
- **Content:** a heading `# Ezri, playing a synthesizer voice: <title or "untitled phrase">`, using the callsign at write time; one line `Synthesizer voice: <instrument>. Note events as sent; no audio kept.`; a short Markdown table (time, key, tempo, notes, outcome, verdict status, verdict text); then one fenced `json` block holding the record object:
  ```json
  {"format": "probos.music.take", "v": 1, "label": "creative/music",
   "framing": "<callsign>, playing a synthesizer voice", "audio_kept": false,
   "take_id": "...", "agent_type": "counselor", "callsign": "Ezri", "thread_id": "...",
   "requested_at": "ISO-8601Z", "started_at": "...", "ended_at": "...",
   "outcome": "played|silent|cancelled|host_failed|timeout", "played_seconds": 12.4,
   "instrument": {"name": "...", "engine": "...", "engine_version": "...",
                  "control_map": {"expression": "cc11", "vibrato_depth": "cc1", "vibrato_rate": "cc19", "bow_pressure": "cc2"},
                  "control_rate_hz": 100, "legato_overlap_s": 0.0, "state_sha256": "<64 hex> | null"},
   "phrase": {"title": "...", "key": "D major", "tempo_bpm": 80, "time_signature": "4/4",
              "count_in_beats": 4, "click": true,
              "intent": {"dynamics": "mf", "shape": "crescendo", "shape_amount": "slight",
                         "articulation": "legato", "vibrato": "long_notes",
                         "vibrato_width": "medium", "vibrato_speed": "medium", "bow": "normal"},
              "notes": [{"pitch": 62, "beat": 0, "beats": 1, "velocity": 80, "marks": []}]},
   "performer": {"rules": "builtin/1", "rules_version": 1, "rules_sha256": "<64 hex>", "overrides": {},
                 "joins": 6, "dropped_controls": [],
                 "curves": {"expression": {"interp": "linear", "points": 57, "min": 0.39, "max": 0.64,
                                           "sha256": "<64 hex of canonical points>"}}},
   "render": {"peak_dbfs": -14.2, "peak_scaled": false, "control_events": 3120},
   "verdict": {"status": "pending|bound|none", "source": "captain_chat",
               "messages": [{"id": "...", "at": "...", "text": "...", "truncated": false}]},
   "measured": null, "round": null, "session": null, "practice": null}
  ```
  `none` means the window closed with no Captain message. The intent is recorded with its defaults filled, so the record says what was performed, not only what was asked. **What stays out of the record:** audio bytes and audio paths (D11); the curve points themselves (reproducible from notes, intent, `rules` and `overrides`, and checked by each curve's `sha256`); the plug-in state bytes (only their hash). **What S1, S2 and SP extend:** S1 fills `measured` (heard pitch, onset, dynamics and vibrato features and errors) and may add `heard`; S2 fills `round` (`captain_phrase | attempt | model | retry`) and `session` (lesson id and the retention check); SP fills `practice` (the kept recording it targets, both feature sets, the measured error, Ezri's one adjustment as `{"rule", "k_from", "k_to"}`, and the previous error), sets `round: "practice"`, and writes non-empty `performer.overrides`. A field that becomes required bumps `v` to 2. A reader accepts any `v` up to the one it knows, and treats a missing field as null.
- **Guards:** the service never writes `text` it did not read from the thread store. It never accepts verdict text from the agent: there is no parameter for it. It never writes audio bytes or an audio path.

## 10. Files and placement

| File | New or changed | Milestone |
|---|---|---|
| `src/probos/music/__init__.py`, `phrase.py`, `protocol.py` | new | M1 |
| `src/probos/music/performer.py`, `tests/fixtures/ad1378_performer_golden/*.json` (one per golden intent) | new | M1b |
| `scripts/musichost_worker.py` (protocol loop, `Engine` protocol, engine registry with no real engine yet), `tests/fixtures/fake_musichost_worker.py` | new | M2 |
| `src/probos/music/host_client.py` | new | M3 |
| `src/probos/config_models/experience.py` (`MusicConfig`), `config_models/__init__.py`, `config.py` (re-export and `SystemConfig.music`), `docs/development/config-profiles.yaml` (row), regenerated baselines, `src/probos/music/practice_record.py` | changed or new | M4 |
| `src/probos/tools/synth_phrase_tool.py`, `cognitive/agentic_dispatch.py` (own block plus one union line), `startup/finalize.py` (`_wire_music`), `startup/shutdown.py` (`_close_music_host`) | new or changed | M5 |
| `scripts/musichost_worker.py` (the selected engine), `scripts/musichost-fetch.ps1`, `scripts/musichost_smoke.py`, `THIRD_PARTY_LICENSES.md`, `docs/research/reference-projects.md` (rows), `PROGRESS.md`, `DECISIONS.md` | changed or new | M6 |

`src/probos/music/protocol.py` holds the constants and the shared **contract checks** (`run_contract(client) -> list[str]`, the failures). The pytest double and `scripts/musichost_smoke.py --contract` run the same checks, so the real worker is held to the double's contract.

## 11. Implementation sections

### Section 1 (M1): `probos.music.phrase` and `probos.music.protocol`
New files only, stdlib only. `phrase.py`: constants `TEMPO_MIN = 30`, `TEMPO_MAX = 240`, `MAX_NOTES = 256`, `MAX_NOTE_BEATS = 32`, `MAX_MARKS = 3`, `TAIL_S = 1.0`, `COUNT_IN_MAX = 8`; the intent vocabulary as `INTENT_CHOICES: Mapping[str, tuple[str, ...]]` and `INTENT_DEFAULTS`, `NOTE_MARKS`; `pitch_number(value) -> int | None`; `validate_phrase(...)` (section 7); frozen `Phrase`, `Intent` and `PhraseProblem`. `protocol.py`: `PROTOCOL_VERSION = 1`, `OPS` (`hello`, `play`, `probe`, `stop`, `health`, `shutdown`), `RESERVED_OPS = ("render", "analyse")`, `ERROR_CODES`, `MAX_CURVE_POINTS = 1200`, `MAX_PHRASE_CURVE_POINTS = 4096`, `MAX_CURVES = 8`, `MAX_CONTROL_EVENTS = 50000`, `SILENT_DBFS = -70.0`, `EXIT_CANNOT_START = 2`, `EXIT_UNREADABLE_LINE = 3`, `EXIT_BAD_VERSION = 4`, `encode_request(op, **fields) -> tuple[str, bytes]` (id and line), `encode_play(phrase, performance) -> dict` (the seconds form plus `join` per note and the curves, D14), `decode_reply(raw, expected_id) -> dict` (raises `ValueError` on a wrong version, id or type of a known field; exact `type(...) is` checks per the hostile-wire-boundary standing order; unknown reply fields ignored, section 6), and `run_contract`. Exit: `tests/test_ad1378_s0_phrase.py` is green.

### Section 1b (M1b): `probos.music.performer`
New file, stdlib only, per section 7b and D15: `RULES_ID`, `RULES_VERSION`, `RULES_V1` (a nested mapping of plain literals, wrapped read-only with `types.MappingProxyType` at every level, so no caller can mutate it), `RULES_SHA256` (computed at import from `canonical_json(RULES_V1)`), `K_BOUNDS = (0.0, 2.0)`, `CONTROL_NAMES = ("bow_pressure", "expression", "vibrato_depth", "vibrato_rate")`, `perform`, `Performance`, `Curve`, `canonical_json`, `curve_sha256`, `summarise`. Golden fixtures: generate them **once** with the implemented module, inspect each against the section 7b table by hand (paste one worked note per fixture in the hand-back: its expression and vibrato points and the arithmetic), then pin them. Fixture names: `plain_default`, `captains_example` (legato, slight crescendo, vibrato on long notes, over the first Twinkle phrase in D major at 80 bpm with its two half notes), `staccato`, `marcato_accents`, `diminuendo_strong`, `swell`, `no_vibrato`, `wide_fast_vibrato_firm_bow`. Exit: `tests/test_ad1378_s0_performer.py` is green.

### Section 2 (M2): the worker loop and its double
`scripts/musichost_worker.py`: module-level imports from the stdlib only. `Engine` protocol (`describe() -> dict`, `play(phrase: dict, cancel: threading.Event) -> dict`, `close() -> None`), `EngineError(code, detail)`, `load_host_config(path) -> dict` (validates `host.json` v1, including `control_rate_hz`, `legato_overlap_s` and each control's form, section 6), the pure helpers `expand_curves(curves, control_map, *, rate_hz, count_in_s) -> list[tuple[float, str, int | float]]` (D14: time from render start, target such as `cc11`, `cc1/33` or `param:<name>`, quantised value) and `order_note_events(notes, *, count_in_s, legato_overlap_s) -> list[tuple[float, bytes]]` (note-on before note-off at a shared instant for `join` pairs; every other note-off before a note-on at the same instant), which every engine calls, so the realisation of curves and joins is tested without hardware; the `Engine` protocol gains `probe(controls: list[str] | None) -> dict`, and an engine without it answers `unsupported`; `ENGINES: dict[str, Callable[[dict], Engine]]`, which is **empty in M2** (an unknown engine exits 2 with `"engine <name> is not available in this build"`), `serve(engine, stdin, stdout, log) -> int` (a reader on the main thread, a play thread, writes under a lock, protocol per section 6), and `main(argv=None, *, engine_factory=None) -> int`. The docstring carries the licence posture as `kokoro_worker.py:24-29` does. Its protocol constants are its own (it cannot import probos); a test pins them equal to `probos.music.protocol`'s. `tests/fixtures/fake_musichost_worker.py`, modelled on `tests/fixtures/fake_kokoro_worker.py:36-113`: loads the real worker by path and calls `main(argv, engine_factory=...)` with a `FakeEngine`. FakeEngine's options: `--time-scale` (default 0.01), `--record PATH` (writes each received phrase as JSON for assertions), `--crash-at-note N` (`os._exit(9)` mid-play), `--hang` (never finishes until stopped), `--no-instrument`, `--controls a,b`, `--peak-dbfs X` (the peak its play reply reports; default -12.0, so `--peak-dbfs -90` simulates a silent SWAM), `--no-probe` (answers `unsupported`, as H3). FakeEngine's `play` runs the real `expand_curves` and `order_note_events` and writes their output into the `--record` file. Exit: `tests/test_ad1378_s0_worker.py` is green.

### Section 3 (M3): `probos.music.host_client`
`MusicHostClient(*, python_path: str, host_config_path: str, worker_script: str = "scripts/musichost_worker.py", clock=time.monotonic)`. Async methods `describe() -> HostDescription | HostRefusal`, `play(phrase: Phrase, performance: Performance) -> PlayOutcome` (carries `peak_dbfs` and `control_events`), `probe(controls: list[str] | None = None) -> dict | HostRefusal`, `health() -> bool`; sync `close()`; property `closed`. Its own `ThreadPoolExecutor(max_workers=2, thread_name_prefix="probos-music")`, not the voice executor. Blocking pipe I/O runs on it, and the event loop never blocks. An `asyncio.Lock` serialises play; a play attempted while another holds the lock returns `busy` at once. A `threading.Lock` guards writes to stdin, so a `stop` can be written while play's reader waits. Constants per section 6. Exit: `tests/test_ad1378_s0_host_client.py` is green.

### Section 4 (M4): config and the practice record
**4a, `src/probos/config_models/experience.py`.** SEARCH (line 829 at `9ae5c29a`; 828 at `38e5de63`):
```python
class TTSConfig(BaseModel):
```
REPLACE: insert a new `class MusicConfig(BaseModel):` immediately **before** it, with docstring `"""AD-1378 (#1935) S0 -- the music host and the play_synth_phrase tool, off by default. ..."""` and these fields: `enabled: bool = False`; `crew_allowlist: list[str] = Field(default_factory=list)` (each entry must match `_ROLE_NAME`, `experience.py:636`, and must not be a name the config API treats as secret, checked as `KokoroTTSConfig._keys_are_role_names` does at `:700-706`; duplicates are rejected); `python_path: str = "tools/musichost/venv/Scripts/python"`; `host_config_path: str = "tools/musichost/host.json"` (both with the `_paths_can_name_a_file` rule of `:692-698`); `max_phrase_seconds: float = Field(default=45.0, gt=0.0, le=120.0, allow_inf_nan=False)`. Then add the `TTSConfig` line back unchanged.
**4b, re-exports.** `config_models/__init__.py`: add `MusicConfig` to the import list beside `KokoroTTSConfig` (`:44`) and to `__all__` (`:292` area, keeping alphabetical order). `config.py`: add `MusicConfig,` to the `from probos.config_models.experience import (` list (`:42-58`, alphabetical). SEARCH (`config.py:4028`):
```python
    tts: TTSConfig = Field(default_factory=TTSConfig)  # AD-738 (Wave 157)
```
REPLACE:
```python
    tts: TTSConfig = Field(default_factory=TTSConfig)  # AD-738 (Wave 157)
    music: MusicConfig = Field(default_factory=MusicConfig)  # AD-1378 (#1935), off by default
```
**4c, regenerations** (the AD-738g 6.9 procedure, `prompts/ad-738g-s1-local-kokoro-voice.md:1030-1040`): run `scripts/check_config_facade.py --update-baseline`, `scripts/gen_config_reference.py`, then each with `--check`, then `scripts/check_config_profiles.py --check`. Expected facade counts: `public_names` 311 → 312, `owned` 298 → 299, `incidental` 13, `own_models` 229 → 230, `field_definitions` 1888 → 1894 (MusicConfig's five fields plus `SystemConfig.music`). Update the asserts in `tests/test_ad1270e1_config_facade.py:1531-1534,1584` with an AD-1378 comment line each, in the existing style. **If the checker prints other numbers, stop and report.**
**4d, `docs/development/config-profiles.yaml`.** Add after the `ward_room.message_receipts_enabled` row (`:504-514`), same shape: `path: music.enabled`, `kind: product-feature`, `profiles: []`, `evidence_to_promote: tests/test_ad1378_s0_e2e.py::test_e2e_offer_play_record_and_bind_the_captains_verdict -- ...`, `external_dependency: The operator-installed music host (scripts/musichost-fetch.ps1) and a VST3 instrument the Captain installs.`, `requires: [creative_expression.enabled, dm_agentic.enabled]`, `conflicts_with: []`. `check_config_profiles.py --check` and `tests/test_ad1185_config_profiles.py` must pass.
**4e.** `src/probos/music/practice_record.py` per section 9. Exit: `tests/test_ad1378_s0_practice_record.py`, `tests/test_ad1270e1_config_facade.py` and `tests/test_ad1185_config_profiles.py` are green.

### Section 5 (M5): the tool, its block, wiring and shutdown
**5a.** `src/probos/tools/synth_phrase_tool.py` per section 8. It also exports `SYNTH_TOOL_ID = "play_synth_phrase"`, `SYNTH_WITHHELD_CONTEXT_KEYS = frozenset({"_delegation_depth", "_crew_session_id", "_crew_work_item_id", "_dispatched_work_item_id"})` and `allowlisted_agent_type(runtime, agent_id) -> str | None`.
**5b, `cognitive/agentic_dispatch.py`, its own block.** Anchor, SEARCH (`:3308-3310`):
```python
                receipt_ids = []

        owned_steps_ids: list[str] = []
```
REPLACE: the same three lines with a new block inserted between `receipt_ids = []` and `owned_steps_ids`. The block opens with the comment `# AD-1378 S0 (#1935): ...`, declares `synth_ids: list[str] = []` and arms only when **all** of these hold: `runtime.config.music.enabled is True`; `plan_mode_tool_ids is None`; `confinement is None`; no key of `SYNTH_WITHHELD_CONTEXT_KEYS` is in `_context`; `getattr(runtime, "music_host", None)` and `getattr(runtime, "practice_records", None)` are not None; `registry is not None`; and `allowlisted_agent_type(runtime, agent_id)` is not None. When armed it registers idempotently (`if registry.get("play_synth_phrase") is None: registry.register(SynthPhraseTool(runtime=runtime), provider="AD-1378", tags=["play_synth_phrase", "creative"])`, mirroring `:3291-3300`) and sets `synth_ids = ["play_synth_phrase"]`. On an exception: `logger.warning("AD-1378: ...; continuing without it", agent_id, exc_info=True)` and `synth_ids = []`. Union, SEARCH (`:3640-3642`):
```python
                *publish_ids, *work_pull_ids, *browser_ids, *self_query_ids,
                *receipt_ids,
            ])
```
REPLACE: the same, with `*synth_ids,` on its own line after `*receipt_ids,`. Do **not** add the id to `PLAN_MODE_TOOL_IDS`, `ROUTINE_TOOL_IDS`, `ELEVATED_TOOL_IDS` or `PARALLEL_SAFE_TOOL_IDS` (D8).
**5c, collision re-check (BF-1015 #1904 adds `read_record` to this file).** Right before editing, run: `git fetch origin`; `git log --oneline HEAD..origin/main -- src/probos/cognitive/agentic_dispatch.py`; `gh pr list --state open --json number,title,headRefName`, then `gh pr diff <n> --name-only` for each open PR (look for `agentic_dispatch.py`); `gh pr list --state open --search "BF-1015"`; and Grep `read_record` in `src/probos/cognitive/agentic_dispatch.py`. If main moved, merge first and re-anchor. If a `read_ids` / `*read_record_ids,` line already sits after `*receipt_ids,`, put `*synth_ids,` after it. The block anchor (after the AD-1229 block) is unaffected unless BF-1015 inserts its block at the same place; in that case put ours after theirs. Record the base SHA in the commit message.
**5d, `startup/finalize.py`.** A new `_wire_music(*, runtime, config) -> bool`, placed after `_wire_creative_expression` (`:227-249`) and called right after its call (`:4242-4243`). If `config.music.enabled` is not True, return False. If `runtime.creative_output_writer` is missing, log a WARNING ("AD-1378: music is enabled but creative_expression is off, so takes could not be recorded; the tool stays unoffered") and return False. Otherwise build `MusicHostClient` (anchored paths) and `PracticeRecordService`, set the public attributes `runtime.music_host` and `runtime.practice_records`, and log one INFO line naming each allowlisted agent type and the callsign it resolves to, or `(no crew member)`. Start nothing; the worker starts lazily.
**5e, `startup/shutdown.py`.** `_close_music_host(runtime)`, modelled on `_close_voice_synthesis` (`:109-121`), called on the line after `_close_voice_synthesis(runtime)` (`:1668`).
Exit: `tests/test_ad1378_s0_synth_tool.py` and `tests/test_ad1378_s0_e2e.py` are green, and so are the existing `tests/test_ad1229_message_receipts.py`, `tests/test_ad1156_plan_execute_mode.py` and `tests/test_ad1356_s2_tool_effect_table.py`, **unchanged**.

### Section 6 (M6, `SPIKE-DEPENDENT`): the real engine, installer, smoke, licences, trackers
**6a.** In `scripts/musichost_worker.py`, add the one engine the spike selected (expected `pedalboard`: load in `__init__`, restore state if `instrument_state_path` (`raw_state`, per B3) and hash the file for hello's `state_sha256`, check every `param` control name against `plugin.parameters` (exit 2 naming the first missing one), render the `order_note_events` and `expand_curves` output (as `(bytes, seconds)` MIDI tuples for CC targets; in `PARAM_BLOCK_S` chunks with `reset=False` after the first when any target is a parameter) and the click offline, measure the peak, cap it, play through `sounddevice` with the configured WASAPI settings, open the stream per phrase and close it after; `probe` per section 6, offline). If the spike selected H3, the engine sends the same two lists over `mido` at their times and reports `peak_dbfs: null`. Its imports go inside the loader. `cancel` is checked between output blocks (`sd.OutputStream` callback, raising `CallbackStop` when set).
**6b.** `scripts/musichost-fetch.ps1`, modelled on `scripts/kokoro-fetch.ps1`: `param([switch]$Force, [string]$DestDir = "tools/musichost")`; uv venv Python 3.12; `uv pip install` with exact pins taken from the spike (`SPIKE-DEPENDENT`); the "cannot import probos" check (`kokoro-fetch.ps1:103-107`); write `host.example.json` if absent; **never** write or overwrite `host.json`; download no plug-in; print the three next steps (section 13).
**6c.** `scripts/musichost_smoke.py`, run with the ProbOS venv. It reads `config/system.yaml` the way the vessel does, using only `music.python_path` and `host_config_path`. Flags: `--hello` (default; prints the hello), `--contract` (`run_contract` against the real worker), `--note` (one A4 quarter note at velocity 64 after a one-beat click, with the performer's `plain_default` curves; it prints the peak and says "silent" below `SILENT_DBFS`), `--controls` (runs `probe` and prints each mapped control's measured effect, flagging any with less than 1 dB and 50 Hz of difference as "no audible effect: check SWAM's MIDI map"), `--twinkle KEY BPM [--intent JSON]` (the first Twinkle phrase through `probos.music.performer`, so the Captain hears the rules without Ezri), `--crash-test` (kills the worker mid-phrase, then checks the next hello succeeds). It writes nothing, and it never runs the vessel.
**6d.** `THIRD_PARTY_LICENSES.md`: one entry "Music host: pedalboard, sounddevice, PortAudio (AD-1378)" in the Kokoro entry's shape (`:169-174`): projects, licences (pedalboard GPL-3.0 with its statically linked JUCE 6 and VST3 SDK under GPLv3; sounddevice MIT; PortAudio MIT-style; numpy BSD-3; mido MIT and python-rtmidi only if H3 is chosen), "Used by", "Installation: not in `pyproject.toml`", and the licence posture of D3. Add the instrument note: "The Captain's plug-ins and their samples are his, installed by him and never bundled."
**6e.** `docs/research/reference-projects.md`: add rows for pedalboard, DawDreamer and Windows MIDI Services (Last reviewed 2026-11-29, depth `checked`, recorded in this prompt's section 16).
**6f.** Trackers (section 18). Exit: `tests/test_ad1378_s0_worker.py` (now including the engine's import-placement test) is green, and the Captain's smoke run (section 13) is reported on the PR.

## 12. Tests (no hardware anywhere in CI)

| File | Named tests (at minimum) |
|---|---|
| `tests/test_ad1378_s0_phrase.py` (M1) | `test_beats_convert_to_seconds_at_tempo`, `test_pitch_names_and_numbers_agree` (C4 = 60, A4 = 69, Bb3 = 58), `test_tempo_bounds_and_non_finite_refused`, `test_bool_is_not_a_number`, `test_pitch_outside_instrument_range_names_the_note`, `test_total_seconds_counts_count_in_and_tail`, `test_note_count_cap`, `test_empty_notes_refused`, `test_unknown_nested_key_refused`, `test_problem_is_one_plain_sentence`, `test_intent_defaults_filled`, `test_unknown_intent_value_refused_listing_the_choices`, `test_note_marks_closed_set_and_exclusive_vibrato_marks`, `test_raw_controls_are_an_undeclared_parameter`, `test_decode_reply_ignores_unknown_fields_but_checks_known_types`, `test_encode_play_carries_curves_and_joins` |
| `tests/test_ad1378_s0_performer.py` (M1b; no hardware) | `test_golden_curves_per_intent` (parametrised over the eight fixtures of Section 1b), `test_same_intent_and_rules_give_identical_curves` (two calls, and a fresh import via `importlib.reload`, compared as `canonical_json` bytes), `test_performer_never_changes_pitch_onset_duration_or_velocity` (every fixture plus 200 phrases from a seeded `random.Random(1378)` generator), `test_rules_sha_pinned_to_rules_version` (the pinned hex, with the comment "bump RULES_VERSION and RULES_ID when this changes"), `test_rules_table_is_read_only`, `test_every_rule_has_k_within_bounds`, `test_override_changes_hash_and_is_recorded`, `test_override_out_of_bounds_or_unknown_rule_refused`, `test_controls_absent_from_hello_are_dropped_and_listed`, `test_point_caps_hold_at_max_notes`, `test_every_curve_has_a_point_at_zero_and_expression_is_positive_there`, `test_values_in_unit_range_and_times_non_decreasing`, `test_joins_only_for_touching_legato_notes_without_accent`, `test_vibrato_only_on_long_notes_by_default_and_marks_override`, `test_summary_hashes_match_curves`, `test_module_imports_stdlib_only` (AST) |
| `tests/test_ad1378_s0_worker.py` (M2; M6 adds the engine test) | the real worker as a `python -I` subprocess with the fake engine: `test_hello_fields`, `test_play_then_reply_carries_played_seconds`, `test_stop_mid_play_returns_cancelled`, `test_second_play_while_playing_is_busy`, `test_unreadable_line_exits_3`, `test_wrong_version_exits_4`, `test_unknown_engine_exits_2_and_says_which`, `test_bad_host_config_exits_2_naming_the_key`, `test_shutdown_and_eof_exit_0`, `test_stdout_carries_only_protocol_lines`, `test_probe_reply_shape_and_unsupported_without_probe`, `test_unknown_curve_name_is_unknown_control`; pure helpers loaded from the worker by path: `test_expand_curves_linear_and_step_quantise_7_and_14_bit`, `test_expand_curves_drops_repeated_values`, `test_expand_curves_param_targets_are_unit_floats`, `test_initial_control_values_sent_at_render_start`, `test_control_event_cap_is_bad_request`, `test_legato_join_orders_note_on_before_note_off`, `test_unjoined_touching_notes_order_note_off_first`, `test_legato_overlap_delays_only_joined_note_offs`; AST: `test_worker_imports_no_probos_and_only_stdlib_at_module_level`, `test_protocol_constants_equal_probos_music_protocol` |
| `tests/test_ad1378_s0_host_client.py` (M3) | `test_lazy_start_then_hello_cached`, `test_play_deadline_sends_stop_then_kills`, `test_crash_mid_play_is_host_failed_and_next_call_restarts`, `test_restart_budget_refuses_without_spawning`, `test_cancelled_caller_sends_stop_and_reraises`, `test_no_instrument_is_reported`, `test_close_is_idempotent_and_kills`, `test_runs_off_the_voice_executor`, `test_contract_checks_pass_against_the_double` (`run_contract`) |
| `tests/test_ad1378_s0_practice_record.py` (M4) | `test_record_v1_fields_and_path`, `test_framing_line_and_label`, `test_no_audio_field_and_audio_kept_false`, `test_verdict_binds_captain_messages_verbatim_in_window`, `test_verdict_ignores_agent_and_system_roles`, `test_verdict_caps_three_messages_and_truncates`, `test_unbound_take_is_pending_and_empty_window_is_none`, `test_write_failure_returns_none_and_logs`, `test_rebind_updates_the_same_path`, `test_record_carries_intent_rules_and_curves_summary`, `test_record_stores_control_map_and_state_hash_from_hello`, `test_record_reserves_practice_measured_round_session_as_null`, `test_record_holds_no_curve_points_and_curves_reproduce_from_record` (re-run `perform` from the record's fields; the hashes match); config: `test_music_config_defaults_off_and_empty`, `test_allowlist_rejects_bad_and_duplicate_names` |
| `tests/test_ad1378_s0_synth_tool.py` (M5) | `test_description_pinned_and_honest` (contains "synthesizer voice" and "You do not hear the result"; does not contain the words "violin" or "playing the violin"), `test_offered_only_when_enabled_allowlisted_and_root`, `test_absent_for_agent_not_on_allowlist`, `test_absent_in_plan_mode`, `test_absent_under_confinement`, `test_absent_for_delegated_and_crew_children`, `test_absent_when_disabled_offer_unchanged`, `test_invoke_rechecks_allowlist`, `test_refuses_outside_a_participating_chat_thread`, `test_host_down_says_nothing_was_played`, `test_silent_render_is_not_played_and_recorded_silent` (fake `--peak-dbfs -90`), `test_schema_offers_intent_enums_and_no_controls`, `test_played_result_names_rules_and_dropped_controls`, `test_not_in_plan_mode_effect_tier_or_parallel_sets`, `test_no_module_under_src_imports_gpl_or_audio_packages` (AST over `src/probos/**/*.py` for `pedalboard`, `dawdreamer`, `juce`, `sounddevice`, `mido`, `rtmidi`) |
| `tests/test_ad1378_s0_e2e.py` (M5; crosses the seam) | `test_e2e_offer_play_record_and_bind_the_captains_verdict`: a real `WorkItemAgenticExecutor` run for an allowlisted agent offers the tool; a scripted LLM calls it; the real client drives the real worker loop with the fake engine; a real `RecordsStore` in `tmp_path` holds the take; a Captain message appended to a real chat-thread store; the second take binds it verbatim and the first entry shows `bound`; the scripted call carries the Captain's example intent, the fake engine's `--record` file holds exactly the curves `perform` produced (expanded by the real `expand_curves`), and the entry's `performer.rules_sha256` equals `RULES_SHA256`. `test_e2e_crash_leaves_runtime_running_and_agent_told`. |

**Tests that must not change:** `tests/test_ad1229_message_receipts.py`, `tests/test_ad1156_plan_execute_mode.py`, `tests/test_ad1356_s2_tool_effect_table.py`, every `tests/test_ad738g_*.py`. Only the counts in `tests/test_ad1270e1_config_facade.py` change, with a comment.

**Focused gates (run with `-n 0`):** M1: `d:/ProbOS/.venv/Scripts/pytest.exe tests/test_ad1378_s0_phrase.py -q -n 0`. M1b: `... tests/test_ad1378_s0_performer.py tests/test_ad1378_s0_phrase.py -q -n 0`. M2: `... tests/test_ad1378_s0_worker.py -q -n 0`. M3: `... tests/test_ad1378_s0_host_client.py -q -n 0`. M4: `... tests/test_ad1378_s0_practice_record.py tests/test_ad1270e1_config_facade.py tests/test_ad1185_config_profiles.py -q -n 0`, plus the 4c checkers. M5: `... tests/test_ad1378_s0_synth_tool.py tests/test_ad1378_s0_e2e.py tests/test_ad1229_message_receipts.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1356_s2_tool_effect_table.py -q -n 0`. M6: `... tests/test_ad1378_s0_worker.py -q -n 0`. The broad gate runs once, run by the orchestrator: `scripts/run_test_gate.py --label ad-1378-s0 --receipt logs/gates/ad-1378-s0.receipt.json`.

## 13. Milestones (each a bounded Builder delegation)

| M | Change in revision 2 | Files | Budget (tool calls) | Before the spike? | Exit |
|---|---|---|---|---|---|
| M1 | intent, marks, curve caps, `probe`, `encode_play`, forward-compatible decoder | `music/__init__.py`, `phrase.py`, `protocol.py`, test | 80 → **100** | yes | M1 gate green |
| **M1b** | **new: the performer layer** | `performer.py`, golden fixtures, test | **120** | yes | M1b gate green, worked notes pasted |
| M2 | `expand_curves`, `order_note_events`, `probe`, fake `--peak-dbfs`/`--no-probe` | worker loop, fake-worker fixture, test | 110 → **140** | yes | M2 gate green |
| M3 | `play(phrase, performance)`, `probe()` passthrough, `peak_dbfs` | `host_client.py`, test | 120 → **125** | yes | M3 gate green |
| M4 | record fields of section 9 | config (4a to 4d), `practice_record.py`, test | 130 → **140** | yes | M4 gate plus checkers |
| M5 | intent schema, new `DESCRIPTION`, `silent`, step 5b | tool, dispatch block, finalize, shutdown, two tests | 150 → **160** | yes (with the 5c re-check) | M5 gate |
| M6 | curves and joins in the real engine, parameter chunks, `probe`, state hash, smoke `--controls` and `--twinkle --intent` | engine, installer, smoke, licences, reference rows, trackers | 120 → **150** | **no** (needs G-B1, B2, B3, C1, the B7 map and the pins) | M6 gate plus the Captain's smoke run |

Total about 935 tool calls (revision 1: 710). The pre-spike work grows by about one delegation (M1b) plus the growth in M1 to M5.

Commit each milestone separately with explicit paths (never `git add -A`). `config/system.yaml` may hold the Captain's work: **never stage it**. Run the deletion check `git diff --cached --stat` before each commit. One PR for S0 by default. If the spike slips past 2026-12-04 and BF-1015's edit to `agentic_dispatch.py` comes close, the orchestrator may open M1 to M5 as a first PR: off by default, and honest without an engine (the worker exits 2 "not available in this build", so the tool answers `host_unavailable`).

**Section audit (the Builder ticks each before handing back):** section 1 → M1 tests; section 1b and 7b → M1b tests and the worked notes; section 2 → M2 tests; section 3 → M3 tests; sections 4a to 4e → M4 tests and checker output pasted; sections 5a to 5e → M5 tests and the 5c commands' output pasted; section 6 → M6 test and smoke output.

**Mutation rows (one at a time on the frozen candidate, each file restored byte for byte; one campaign of record per candidate):**

| # | Mutant | Must fail |
|---|---|---|
| X1 | Drop the allowlist condition from the 5b block | `test_absent_for_agent_not_on_allowlist` |
| X2 | Drop the invoke-time allowlist re-check | `test_invoke_rechecks_allowlist` |
| X3 | Drop `plan_mode_tool_ids is None` from the block | `test_absent_in_plan_mode` (the 3657 filter would still withhold it: if this mutant survives, record it as the expected defence-in-depth survivor) |
| X4 | Drop `confinement is None` | `test_absent_under_confinement` |
| X5 | Bind verdict messages of any role | `test_verdict_ignores_agent_and_system_roles` |
| X6 | Leave the count-in out of the duration cap | `test_total_seconds_counts_count_in_and_tail` |
| X7 | Skip `stop` on caller cancellation | `test_cancelled_caller_sends_stop_and_reraises` |
| X8 | Report `played` after a crash | `test_crash_mid_play_is_host_failed_and_next_call_restarts` and the e2e crash test |
| X9 | Move a third-party import to the worker's module level | `test_worker_imports_no_probos_and_only_stdlib_at_module_level` |
| X10 | Change one word of `DESCRIPTION` or the framing line | `test_description_pinned_and_honest`, `test_framing_line_and_label` |
| X11 | Set `audio_kept` true, or add an audio path field | `test_no_audio_field_and_audio_kept_false` |
| X12 | Remove the restart budget | `test_restart_budget_refuses_without_spawning` |
| X13 | Let the performer shift a joined note's onset (or change a velocity under `accent`) | `test_performer_never_changes_pitch_onset_duration_or_velocity` |
| X14 | Change one value in `RULES_V1` without bumping the version | `test_rules_sha_pinned_to_rules_version` and `test_golden_curves_per_intent` |
| X15 | Skip the initial control values at render start | `test_initial_control_values_sent_at_render_start` |
| X16 | Treat a play reply below `SILENT_DBFS` as `played` | `test_silent_render_is_not_played_and_recorded_silent` |
| X17 | Omit `rules_sha256` (or the intent) from the record | `test_record_carries_intent_rules_and_curves_summary` |
| X18 | Order a joined pair note-off first | `test_legato_join_orders_note_on_before_note_off` |

## 14. Review brief (paste to the Diff Reviewer)

> **Change:** AD-1378 S0 (#1935). Ezri plays a phrase on a synthesizer voice through an operator-installed music host (`scripts/musichost_worker.py`, run from `tools/musichost/venv`), via the new tool `play_synth_phrase`, off by default and enabled per crew member by `music.crew_allowlist`. Each take is recorded through `CreativeOutputWriter` with the Captain's next chat messages as his verdict, verbatim. No UI change.
> **Properties to verify:**
> 1. No module under `src/probos` imports `pedalboard`, `dawdreamer`, `juce`, `sounddevice`, `mido` or `rtmidi`. The worker imports only the stdlib at module level and imports nothing from `probos`.
> 2. The tool is absent from the offer when `music.enabled` is false, when the agent's `agent_type` is not on the allowlist, in plan mode, under a confinement, and in delegated or crew child runs. With the feature off, the offered tool list is unchanged for every agent.
> 3. `play_synth_phrase` is not added to `PLAN_MODE_TOOL_IDS`, `ROUTINE_TOOL_IDS`, `ELEVATED_TOOL_IDS` or `PARALLEL_SAFE_TOOL_IDS`.
> 4. A worker crash, hang or missing instrument leaves the vessel running, returns `status: not_played` with a plain sentence, and never reports `played`. The restart budget stops reload loops.
> 5. No audio bytes or audio paths are written by default. The record's `audio_kept` is false.
> 6. Verdict text comes only from `role == "captain"` thread messages inside the take's window, verbatim; the agent cannot supply it.
> 7. Every string the agent or the Captain sees says "synthesizer voice"; none says the agent plays the violin or heard the phrase.
> 8. Blocking pipe I/O never runs on the event loop or on the voice executor. `close()` is idempotent and is called at shutdown.
> 9. The protocol decoder checks exact types and the version; one bad line cannot crash the client.
> 10. The config facade counts match the expected deltas, and `music.enabled` has a profiles row.
> 11. The performer never changes a note's pitch, onset, written duration or velocity; the same phrase, intent, rules and overrides give byte-identical curves; `RULES_V1` cannot be mutated and its hash is pinned to `RULES_VERSION`.
> 12. Curves cross the boundary only as seconds, control names and floats 0.0 to 1.0; CC numbers, resolution and parameter names stay in the worker and `host.json`. Every curve's first value is sent at render start.
> 13. A render below `SILENT_DBFS` is never reported or recorded as `played`. The record carries the intent, `rules_sha256`, the control map and the state hash, and no curve points or audio.
> 14. The agent cannot supply raw controls or curves (no such tool parameter).
> **Consumers that must accept it:** `WorkItemAgenticExecutor._run_reserved`'s offer and invoke path; `RecordsStore.write_entry` (update in place); the `config_models` re-export and facade checkers; `check_config_profiles.py`; `startup/shutdown.py`'s ordering.
> **Tests that must not change:** `tests/test_ad1229_message_receipts.py`, `tests/test_ad1156_plan_execute_mode.py`, `tests/test_ad1356_s2_tool_effect_table.py`, `tests/test_ad738g_*.py`.
> **You may probe:** the candidate's tests, AST scans, and the fake worker run as a subprocess. **Out of bounds:** the live vessel, `D:\ProbOS`, `config/system.yaml`, any audio device.

## 15. The Captain's live check (about five minutes, after the merge, the installer and `host.json`)

What he runs after the merge: (1) `powershell -ExecutionPolicy Bypass -File scripts\musichost-fetch.ps1`; (2) copy `tools\musichost\host.example.json` to `host.json`, set his SWAM path, state path and output device, and paste the `controls` block B7 measured (posted on #1935); (3) add the YAML from section 8 to `config/system.yaml`; (4) **restart the vessel** (Python and config changes need one).

1. `d:\ProbOS\.venv\Scripts\python.exe scripts\musichost_smoke.py --contract`, then `--hello`: the contract passes and his instrument, controls and device are listed.
2. `... musichost_smoke.py --note`: one click and one A4, at a comfortable level in the headphones (not "silent"). Then `--controls`: expression, vibrato depth, vibrato rate and bow pressure each show an effect (or are knowingly absent). Then `--twinkle D 80 --intent '{"articulation": "legato", "shape": "crescendo", "shape_amount": "slight"}'`: he hears the rules shape the phrase before Ezri plays.
3. In the 1:1 with Ezri, by voice: "Play Twinkle in D major at 80, with a four-beat count-in, legato, with a slight crescendo and vibrato on the long notes." He hears the click and her phrase, and plays along on the violin. The take's record shows her intent and `rules: builtin/1`.
4. He says his verdict by voice, then asks her to play it again. Open `creative/Ezri/music-take-...md` (the first take): `verdict.status` is `bound` and the text is his words.
5. `... musichost_smoke.py --crash-test` while the vessel runs, then one more phrase from Ezri: it plays (the worker restarted), and the vessel log shows the crash and restart lines.

## 16. Prior art and blind spots

**Internal.** AD-525 v1 (`creative/`) is the record's home (absorbed). AD-738g (Kokoro) gives the operator-tool, worker and venv boundary (absorbed; D2 explains why its service is not reused). BF-918 and BF-280 give the process patterns (absorbed). Absence: `docs/research/` has no music or instrument study (`rg -i "music|instrument plug|VST" docs/research` finds one hit, `tts-backends-evaluation.md:71`, a TTS model's non-speech sounds; not relevant). `reference-projects.md` lists no audio project, so none is overdue for this problem (date used: 2026-11-28). The rows are "considered, none relevant"; M6 adds three rows.
**External (each decided):**
- pedalboard: absorbed as H1 (offline render plus peak cap). [README](https://raw.githubusercontent.com/spotify/pedalboard/master/README.md), [FAQ](https://spotify.github.io/pedalboard/faq.html), [instrument-detection issue #255](https://www.github.com/spotify/pedalboard/issues/255).
- DawDreamer: fallback H2. Its beat/PPQN timing model informed section 7. [repo](https://github.com/DBraun/DawDreamer); Kontakt issue #180 in [issues](https://www.Github.com/DBraun/DawDreamer/issues).
- VST3 SDK under MIT: H4, deferred. [Steinberg licensing](https://steinbergmedia.github.io/vst3_dev_portal/pages/VST+3+Licensing/VST3+License), [Sound on Sound](https://www.soundonsound.com/news/steinberg-adopt-mit-license-vst3).
- ASIO SDK GPLv3 option: recorded; WASAPI stays the default. [heise](https://heise.de/-10963451), [librearts](https://librearts.org/2025/11/steinberg-relicenses-vst3-and-asio/).
- Windows MIDI Services loopback: H3. [Windows blog 2026-02-17](https://blogs.windows.com/windowsexperience/2026/02/17/making-music-with-MIDI-just-got-a-real-boost-in-windows-11/), [microsoft/MIDI](https://github.com/microsoft/MIDI).
- sounddevice WASAPI exclusive: absorbed. [docs](https://python-sounddevice.readthedocs.io/api/platform-specific-settings.html), [PortAudio licence](https://github.com/PortAudio/portaudio/blob/master/LICENSE.txt).
- JUCE 8 AGPLv3: stays inside the worker. [JUCE forum](https://forum.juce.com/t/juce8-license-and-open-source-projects/60987).
- Considered and deferred: real-time `AudioStream` and MIDI clock sync (S4); an ASIO-enabled PortAudio (spike A4 only).

**Revision 2 (2026-11-29), each decided:**
- **Internal: BF-1012's intent rules** (P15): one shared, named rule table; the record names the rule, not an observation. Absorbed as the performer's shape (D15). `docs/research/` still has no music study (revision 1's absence check; no `docs/research` file changed between `38e5de63` and `9ae5c29a`, section 23).
- **KTH rule system for music performance** (Friberg, Bresin and Sundberg 2006, *Advances in Cognitive Psychology* 2(2-3):145-161; Director Musices): about 30 rules, each with a **rule quantity k** that sets its effect size; preference was measured by listeners adjusting each rule's amount. Absorbed: named rules with `k` (D15) and SP's "one adjustment" as one `k`. Its timing rules (phrase-arch tempo, duration contrast) are **rejected** for S0, because the performer must not change the timing Ezri wrote. [KTH intro](https://www.speech.kth.se/music/performance/performance_intro.html), [overview (DOAJ; the fetch was refused, abstract via search)](https://doaj.org/article/b9777deda14d4bfd918b6112f9f21c85), [thesis](https://www.speech.kth.se/music/publications/thesisaf/sammfa2nd.htm).
- **Audio Modeling KB:** SWAM needs an Expression controller to sound, Expression defaults to CC11, velocity alone is not enough. Absorbed (P14, G-B2 hard, D14 initial values, D17). [Expression not received](https://kb.audiomodeling.com/support/solutions/articles/206000050964-warning-expression-controller-non-received), [velocity only?](https://kb.audiomodeling.com/support/solutions/articles/206000050973-is-it-possible-to-control-swam-instruments-using-only-note-on-velocity-). SWAM Solo Strings v3 lists hi-res CC, NRPN and remapping curves: the 14-bit form (D14) is the room for it; NRPN considered, deferred. [v3 features](https://kb.audiomodeling.com/en/swam-solo-strings/swam-solo-strings-v3-main-features-improvements), [manual v3.0.0 (PDF, too large to fetch here; its MIDI mapping list is the vendor cross-check for B7)](https://static.audiomodeling.com/manuals/strings/SWAM%20Solo%20Strings%20-%20User%20Manual%20-%20v3.0.0.pdf).
- **swam-toolkit (KVR post, MIT, third party):** a factory-map extraction (Expression CC11, Vibrato Depth CC1, Vibrato Rate CC19, Volume CC7, Pan CC10, Sustain CC64, Reverb CC90) and the note that JUCE VST3 parameter ids are hashes of internal names. Used as a **cross-check only**, not a dependency (D16). [post](https://www.kvraudio.com/forum/viewtopic.php?p=9266283).
- **pedalboard API reference:** `raw_state` (bytes; invalid data may crash the process), `preset_data` (`.vstpreset`), `load_preset`, `show_editor` (main thread only), and the MIDI call form `(midi_messages, duration, sample_rate, num_channels, buffer_size, reset)` with messages as `(bytes, seconds)` tuples. Absorbed into B3, B7 and 6a. Not documented: CC-to-parameter mapping during render, so B2 and B7 measure it. [API](https://spotify.github.io/pedalboard/reference/pedalboard.html).
- **For S1 only (noted, not drafted):** pYIN via librosa (ISC) is preferred; aubio (GPL-3) stays inside the worker if used (the Captain, `_ad1378_captain_1129.md:12`).
- `docs/research/reference-projects.md` lists no audio project (`rg "pedalboard|DawDreamer|MIDI|librosa" docs/research/reference-projects.md` finds nothing at `9ae5c29a`), so none is overdue for this problem (date used: 2026-11-29). M6 adds the rows (6e), dated 2026-11-29.

**Blind spots revision 2 adds:** SWAM is silent without expression, so an unmapped or zero expression must surface as `silent`, not `played` (D17); the controller map lives in SWAM's saved state and the Captain can remap it, so it is measured after restore and its hash recorded (D16); an unauthorised SWAM may run in a demo mode rather than fail to load (B9); bow pressure may have no default CC (B3, G-B7); same-instant note ordering decides legato (B8, `order_note_events`); controllers left behind by a probe or an earlier take (D14's initial values); a rule edit that silently changes every later take (the pinned hash); an LLM writing free-text intent (closed enums, D18).
**Blind spots this contract adds:** WASAPI exclusive locks the endpoint against the browser's TTS (A3, G-A3); hearing safety (D5, and the spike's −20 dBFS rule); the plug-in may be on another PC (S-0); a scheduled or task run playing through his speakers (D12); a crash-looping plug-in reloading Kontakt (restart budget); the callsign changing between takes (records use the callsign at write time and carry `agent_type`); the verdict window catching his next request along with the verdict (kept verbatim, since they are his words); cancellation mid-phrase (`stop`); the first call's cold load exceeding a turn's patience (no prewarm in S0; a follow-up); a take left unbound at restart (`pending`, stated).

## 17. What this does NOT change

`ui/` (no HXI change; the mic path at `voiceActivity.ts` is untouched, so S1's channel selection is no harder); the TTS path and `VoiceSynthesisService`; `effect_tiers.py`, `agent_mode.py`, `agentic_loop.py`'s sets; memory, decay and dreams (BF-1018 is the main lane's); AD-1372 duty gating (a follow-up); `pyproject.toml` (no new ProbOS dependency); `config/system.yaml` (the Captain's, never staged); any listening or input capture (S1); lessons and retention (S2); per-crew performer rules, a rule-adjustment tool, feature extraction and any rendering without playback (SP); pitch bend, portamento and timing rules (the performer never changes pitch or timing); humanising randomness (if ever added, it is seeded and the seed is recorded).

## 18. Tracking

- **`PROGRESS.md`** (top, in the file's style): `**AD-1378 S0 (2026-12-..), #1935 -- Ezri plays a synthesizer voice from note events: an operator-installed music host, the play_synth_phrase tool (off by default, per crew member) and a per-take practice record with the Captain's verbatim verdict; #1935 stays open for S1 and S2.**`, followed by bullets per milestone with the test files and what the Captain runs.
- **`DECISIONS.md`** (top of Era V): `### AD-1378 S0 -- a music host behind a process boundary, a creative note-event tool enabled per crew member, and a per-take record whose verdict is the Captain's words (2026-12-.., #1935)`, carrying D1, D3, D8, D9 and D11 in two to four sentences each.
- **The ledger pair** (`docs/development/open-ads-report.md`, `ad-ledger-snapshot.json`) is regenerated by `scripts/gen_ad_ledger.py`, never edited by hand; `--check` is `tests/test_ad1184_ad_ledger.py`.
- **`docs/development/roadmap.md`**: no Bug Tracker row (this is an AD, not a BF). No roadmap edit in S0.

## 19. Timeline and risks (target 2026-12-20)

| Window | Work |
|---|---|
| Nov 30 to Dec 3 | M1, M1b, M2 to M5 (about 3.5 working days); the spike as soon as the Captain reports the SWAM install, **in parallel** |
| **Dec 4 (latest)** | **The spike reports on #1935: G-B1, B2, B3, C1, the B7 map, the B8 legato delay, the pins** |
| Dec 4 to 7 | M6, then review, gate and PR; **S0 merged about Dec 8** (revision 1: Dec 7) |
| Dec 8 to 12 | S1 (input channel, pYIN pitch and onset, the speech path picks the mic channel only, the HXI channel picker, headphones) |
| Dec 14 to 18 | S2 (four-beat loop, retention check); **needs BF-1018 merged by about Dec 14** |
| Dec 19 | Buffer (now about half a day), then the Captain's first lesson |

**Verdict:** the 2026-12-20 target **holds, with less slack**: M1b and the growth add about one day of pre-spike build, absorbed by starting M1 on Nov 30 and by the buffer. It holds only if the SWAM spike reports by Dec 4. Each day it reports later moves S0's merge a day; past Dec 6 the orchestrator opens M1 to M5 as the first PR (section 13), and S2 or the lesson date slips. **SP is not part of the Dec 20 target.**

**The ladder:** S0 (host, note events with curves, performer, take record) → S1 (listening: pitch, onsets, dynamics, vibrato features; headphones) → S2 (the lesson loop and retention) → **SP, solo practice** (Ezri renders her attempt at one of the Captain's kept phrases, compares features, makes one rule adjustment, renders again; every round logged in her notebook and in `creative/music` episodes so it survives stasis, BF-1018; the Captain's verdict stays the final measure) → S3 (crew-wide: other agent types, other SWAM instruments) → S4 (real-time duet).

**What S1 and SP can rely on from S0:** a stable phrase model in beats and seconds; curves as seconds and unit floats under control names; a deterministic `perform` with a versioned, hashed rule table, per-rule `k` with declared bounds and an `overrides` input that is already recorded; a take record whose `measured`, `round`, `session` and `practice` keys exist as `null` and whose readers treat missing fields as null; reply fields the client ignores when unknown, and the reserved ops `render` and `analyse`, so features can come from the worker without a protocol bump; the control map and state hash in each record, so a practice round compares like with like. **SP must add:** a per-crew rule store (recommended: one Ship's Records entry `creative/{callsign}/performer-rules.md`, AD-550 revisions, so the rules survive stasis), the adjustment tool (one `k` per call, Ezri's choice, no optimiser), feature extraction, and the notebook and episode logging.

**Critical path:** the SWAM install, then the spike outcome (G-B1, B2, B3, C1), then M6, then S1's listening. The main lane must deliver BF-1018 for S2. BF-932 only affects how the lessons look on video. **Risks not closed:** whether SWAM activates headless and whether CCs reach it through pedalboard's JUCE VST3 host (unknown until B1, B2 and B9; H3 covers both at the cost of offline render and the silence check); whether bow pressure is mappable (B3, B7); whether same-instant ordering gives legato (B8); the rule values are untuned starting points, so early takes may sound plain until the Captain's verdicts move them; WASAPI exclusive against browser TTS on one interface; a review cycle of 3 rounds could take 2 days per slice, which leaves little slack.

## 20. Follow-ups (the orchestrator files one consolidated issue after a duplicate search)

1. S1: the HXI mic-channel selection. `getUserMedia` cannot pick one channel of a stereo device, so the capture worklet must take the configured channel of the Babyface's `Analog (1+2)` pair (P13), plus the test that the violin never reaches STT.
2. A music settings section in `settings/section_registry.py` (HXI). Not needed for S0.
3. Optional instrument prewarm (as `tts.kokoro.prewarm`), once the spike measures the load time.
4. An audio-retention opt-in (D11, `CAPTAIN-ANSWER`): an optional take-render field in protocol v1 with a retention period.
5. AD-1372 gating (off-duty only) once it exists.
6. H2/H3 engines for other instruments, if the spike shows a split.
7. S2: explicit verdict binding at round end, and binding after a restart (re-read the thread for `pending` takes).
8. SP (solo practice, after S2): the per-crew rule store, the one-`k` adjustment tool, the worker's `render` and `analyse` ops, the round log in the notebook and `creative/music` episodes (BF-1018), practice only on recordings the Captain kept.
9. NRPN controller mapping, and portamento and pitch-bend intents (the latter need the Captain's say, since the performer must not change pitch).

## 21. PR text rules (the orchestrator applies them)

The subject has no `AD-` or `BF-` token and none of the words close, fix or resolve; for example: "Ezri plays a synthesizer voice from note events through an operator-installed music host". The body ends `Refs #1935.` It says exactly what the Captain runs (section 15, items 1 to 4) and that **a restart is needed**. It carries the review rounds and `Size findings: <n>`.

## 22. Acceptance criteria

- [ ] All six milestone gates green; the 4c checkers print the expected counts; the broad gate receipt `logs/gates/ad-1378-s0.receipt.json` is green.
- [ ] With `music.enabled` false (the default), every agent's offered tool list is unchanged (test).
- [ ] The mutation rows X1 to X12 each fail their named test (X3 may survive as recorded).
- [ ] No module under `src/probos` imports a GPL or audio package (test).
- [ ] The Captain's smoke `--contract` passes against the real worker, reported on the PR.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 23. Verified Against Codebase (2026-11-28, tree `38e5de63`)

```
git rev-parse origin/main HEAD                       -> 38e5de631fbbfdb9b66a66463f36aa6230e85e6b (both)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py -> CEILING AD-1378 (issue titles); NEXT AD-1379; git subjects AD-1359; prompt files AD-1361
gh issue view 1904 -> OPEN "BF-1015: crew can't read a whole source ..."
gh issue view 1899 -> OPEN (BF-1012);  gh issue view 1927 -> OPEN (BF-1018)
gh pr list --state open --search "agentic_dispatch OR BF-1015 OR read_record" -> []
git log origin/main -3 -- src/probos/cognitive/agentic_dispatch.py -> 8ae109e9 (2026-11-24), 2cf44298, cb9f2438
rg "receipt_ids = \[\]" src/probos/cognitive/agentic_dispatch.py      -> :3308 (block end), :3310 owned_steps_ids
rg "\*receipt_ids," agentic_dispatch.py                               -> :3641 (union :3635-3643)
rg "plan_mode_tool_ids is not None" agentic_dispatch.py               -> :3657-3659
rg "confine_calls" agentic_dispatch.py                                -> :1023, :3662
rg '"thread_id": thread_id' agentic_dispatch.py                       -> :4061 (_context update :4056-4062)
rg "_AGENTIC_EXTRA_CONTEXT_KEYS" agentic_dispatch.py                  -> :122-137 (_delegation_depth, _crew_session_id, _crew_work_item_id, _dispatched_work_item_id)
rg "def resolve_agentic_identity" agentic_dispatch.py                 -> :526 (agent_type at :540)
rg "PLAN_MODE_TOOL_IDS" src/probos/cognitive/agent_mode.py            -> :68-83
rg "ROUTINE_TOOL_IDS|ELEVATED_TOOL_IDS" src/probos/tools/effect_tiers.py -> :31-44; tool_tier :47-55
rg "PARALLEL_SAFE_TOOL_IDS: " src/probos/cognitive/swe_harness/agentic_loop.py -> :157
rg "def register\(" src/probos/tools/registry.py                      -> :158 (restricted_to :169; layer 2 :311-315)
rg "from probos.tools.protocol import" src/probos/tools/message_receipts_tool.py -> :34 ToolResult, ToolType, refuse_undeclared_params
rg "class MessageReceiptsTool" -> message_receipts_tool.py:317; invoke :361; callsign_registry :394
rg "class CreativeOutputWriter|async def publish" src/probos/creative/output_writer.py -> :33, :67
rg "_wire_creative_expression" src/probos/startup/finalize.py         -> :227-249, call :4242
rg "_close_voice_synthesis" src/probos/startup/shutdown.py            -> :109-121, call :1668
rg "async def write_entry" src/probos/knowledge/records_store.py      -> :727; update in place :811-825
rg "chat_thread_store" src/probos/routers/agents.py                   -> :2991; append_message role captain :3050-3056
rg "def list_messages|class ChatThreadMessage" src/probos/threads/__init__.py -> :1560-1567, :189-196
rg "def _conversational_agentic_will_run" src/probos/cognitive/cognitive_agent.py -> :4884-4913
rg "def _conversational_thread_id" cognitive_agent.py                 -> :980
rg "class KokoroTTSConfig|class TTSConfig|_ROLE_NAME =" src/probos/config_models/experience.py -> :639, :828, :636
rg "tts: TTSConfig" src/probos/config.py                              -> :4028; experience import list :42-58
rg "KokoroTTSConfig" src/probos/config_models/__init__.py             -> :44, :292
rg "assert counts\[" tests/test_ad1270e1_config_facade.py             -> :1531-1534 (311/298/13/229), :1584 (1888)
rg "message_receipts_enabled" docs/development/config-profiles.yaml  -> :504-514
rg "def anchor_install_path|def resolve_executable_path" src/probos/audio/tts/piper_backend.py -> :62, :70
rg "trusted_command_env" src/probos/audio/tts/resident.py             -> :47, :420
rg "def load_worker|class FakeEngine" tests/fixtures/fake_kokoro_worker.py -> :36, :54
rg "import probos" scripts/kokoro-fetch.ps1                           -> :103-107
rg "^/tools/" .gitignore                                             -> :3
rg "callsign:" config/standing_orders/crew_profiles/counselor.yaml   -> :2 "Troi"
```

### Absence Verified (2026-11-28)

```
CLAIM: no ProbOS music module, config or tool exists
RUN:   rg -i music src/probos ; rg -i music config/system.yaml
FOUND: creative/skills_registry.py:35,82,83 only; system.yaml: 0
HOLDS: yes

CLAIM: nothing in the repo imports pedalboard/dawdreamer/sounddevice/mido/rtmidi
RUN:   rg "import pedalboard|import dawdreamer|from pedalboard|from dawdreamer|sounddevice|mido|rtmidi" --glob "*.{py,toml,ps1}"
FOUND: no files
HOLDS: yes

CLAIM: no chat-thread append emits an event (so the verdict is read, not subscribed)
RUN:   rg "emit|EventType|on_append|listener|subscribe" src/probos/threads/__init__.py
FOUND: :2018 only (a comment about emitting SQL columns)
HOLDS: yes

CLAIM: CREATIVE_WORK_PUBLISHED has no runtime consumer beyond persistence
RUN:   rg CREATIVE_WORK_PUBLISHED src/probos
FOUND: event_persistence.py:209, output_writer.py:95,125,136, events.py:485
HOLDS: yes (a write per take and per binding adds persisted events only)

CLAIM: read_record is not yet in agentic_dispatch.py
RUN:   rg read_record src/probos
FOUND: routers/records.py, recreation/history.py, cognitive/diagnostic_context.py (not agentic_dispatch.py)
HOLDS: yes at 38e5de63
```

Not run (the bridge denied it): `scripts/check_config_facade.py --check`. The expected counts come from the current asserts in `tests/test_ad1270e1_config_facade.py`, and the Builder must confirm them with the checker (section 4c, stop rule).

### Re-verification (2026-11-29, tree `9ae5c29a`, revision 2)

```
git rev-parse origin/main HEAD -> 9ae5c29a779952cdf964b635ef0f0bf3176b00a4 (both)
git log --oneline 38e5de63..9ae5c29a -> 24 commits: BF-1012 (#1936, merged), Dependabot batches B, C, D (#1937-#1939)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py -> CEILING AD-1378 (issue titles, prompt filenames); NEXT AD-1379; git subjects AD-1359
git diff --stat 38e5de63 9ae5c29a -- <every file anchored in sections 1, 4, 6, 8, 11>
  -> THIRD_PARTY_LICENSES.md (cryptography entry :102-107, line count unchanged; :68-71 and :169-174 unmoved)
  -> src/probos/cognitive/cognitive_agent.py (hunks from :7122 on; :980 and :4884-4913 unmoved)
  -> src/probos/config_models/experience.py (+1 line at :663, BF-1012 docstring)
  -> pyproject.toml (dependency floors only)
  -> no change: agentic_dispatch.py, config.py, config_models/__init__.py, startup/finalize.py,
     startup/shutdown.py, test_ad1270e1_config_facade.py, config-profiles.yaml, output_writer.py,
     records_store.py, threads/__init__.py, routers/agents.py, agent_mode.py, effect_tiers.py,
     audio/tts/resident.py, scripts/kokoro_worker.py, kokoro-fetch.ps1, fake_kokoro_worker.py,
     piper_backend.py, command_env.py, .gitignore, src/probos/tools, src/probos/creative, docs/research
rg "receipt_ids = \[\]|\*receipt_ids,|read_record" agentic_dispatch.py -> :3308, :3641; no read_record
rg "assert counts\[" tests/test_ad1270e1_config_facade.py -> :1531-1534 (311/298/13/229), :1584 (1888)
rg "class TTSConfig|_paths_can_name_a_file|_keys_are_role_names|_ROLE_NAME =|class KokoroTTSConfig" experience.py
  -> :636, :639, :694 (decorator :692), :702 (decorator :700), :829
rg "AD-738f" experience.py -> :635, :678 (block :677-683)
rg "intent_rules|def intent_rule_factors|modulation_manifest.json" src/probos -> avatars/telemetry.py:63,75,259,284; kokoro_backend.py:76
rg "def describe_delivery" src/probos/audio -> audio/tts/delivery.py:158
rg "package-data|\[tool\.setuptools" pyproject.toml -> :177 [tool.setuptools.packages.find] only
gh issue view 1904 -> OPEN (BF-1015)
gh pr list --state open -> 13 PRs, all Dependabot; none touches agentic_dispatch.py or names BF-1015
```

### Absence Verified (2026-11-29)

```
CLAIM: still no ProbOS music module, audio-package import or read_record in agentic_dispatch.py
RUN:   git diff --stat 38e5de63 9ae5c29a -- src/probos/tools src/probos/creative src/probos/cognitive/agentic_dispatch.py
       (and revision 1's rg checks, whose files did not change)
FOUND: no change in those paths; `git diff --name-only --diff-filter=A 38e5de63 9ae5c29a` adds only four prompts
       (bf-1008 batches B-D, bf-1012), src/probos/audio/tts/delivery.py and three tests/test_bf1012_*.py
HOLDS: yes

CLAIM: reference-projects.md lists no audio or MIDI project
RUN:   rg "pedalboard|DawDreamer|MIDI|librosa" docs/research/reference-projects.md
FOUND: no matches
HOLDS: yes

CLAIM: pedalboard documents no CC-to-parameter mapping during render
RUN:   WebFetch https://spotify.github.io/pedalboard/reference/pedalboard.html (both halves)
FOUND: "Each MIDI message will be sent to the plugin at its timestamp"; nothing on CC mapping or automation
HOLDS: yes, as documented; B2 and B7 measure the behaviour
```

Not verified (could not fetch): the SWAM Solo Strings v3 manual's MIDI mapping list (the PDF exceeds the fetch limit) and the KTH 2006 overview's full text (HTTP 403). Neither is load-bearing: the map is measured (B7), and the rule quantity `k` is confirmed by the KTH site.
