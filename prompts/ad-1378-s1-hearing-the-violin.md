# AD-1378 S1 — hearing: the crew's faculty for non-speech sound, first used to hear the Captain's violin

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29

**One line:** A crew member can listen, during a listening session the Captain opens, to the instrument input he set up. She receives no audio. She receives numbers measured from it: each note's pitch (nearest note and cents), its onset and duration, its level, and the phrases they form. The general **hearing faculty** (`probos.audio.hearing`) does the measuring through a one-shot operator-installed worker (`scripts/hearing_worker.py`, librosa pYIN, run from `tools/hearing/venv`). The tool `listen_to_sound` is Ezri's handle on it. The violin never reaches the speech path, and the speech path never reaches the hearing faculty.

**Status:** draft, revision 1. **Owning issue:** #1935, which stays open for S2, solo practice and the live checks. Commits say `Refs #1935.` and never use a closing keyword.
**Dependencies:** H1 to H3 (section 11) depend on nothing and may be built now, on their own branch from `origin/main`. H4 to H6 need **S0 merged** (contract `prompts/ad-1378-s0-music-host-and-note-events.md`, revision 3, including M3b's `probos.audio.expressive` and `probos.skills.violin`). No BF-1018 dependency: S1 stores no lesson memory.
**Verified at:** this worktree's HEAD `9ae5c29a`, with `origin/main` at `a787a618`; the S0 code in flight was read at `D:\ProbOS-worktrees\speech-ad1378` (branch `feat/ad-1378-s0-music-host-20261129`, M1 committed `ea71ff67`, the rest uncommitted, still under `src/probos/music/`). Section 23.
**AD number:** AD-1378 (#1935). S1 allocates no AD or BF. The ceiling is AD-1378, next AD-1379 (`scripts/ad_ceiling.py`, three sources agree).
**Estimated tests:** about 120 new tests in 9 files, plus 2 fixtures (a fake worker and a frame-track fixture); the UI cases belong to the HXI lane (section 14).

Markers: `CAPTAIN-ANSWER` marks a question on #1935 (section 21); the contract uses the stated default until he answers. `MEASURE` marks a number H3 measures on the vessel PC; the contract gives the starting value and the stop rule.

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
| P7 | **The Captain's input routing.** Violin: interface input 3, which is **device channel 1 of 2** of the WASAPI input endpoint `Analog (3+4) (RME Babyface Pro)`, at 44.1 kHz by default. Speech: `Microphone (Logitech BRIO)`, a separate USB device at 48 kHz. Monitoring: headphones on outputs 3/4. Nothing has read the violin input yet (A5 waits for his go). | #1935 comments 7259393058, 7259399557; `spike-a1-devices.txt:64` (WASAPI `Analog (3+4)` in=2, 44100 Hz), `:65` (WASAPI BRIO in=2, 48000 Hz); the spike report. |
| P8 | **S0's music host cannot carry hearing without changing the expressive faculty.** `decode_reply` keeps only the fields it knows, `encode_request` refuses any op outside `OPS`, and `run_contract` requires the reserved ops `render` and `analyse` to answer `unknown_op`. The worker runs one job at a time and its hello waits for SWAM's 21-s warm-up. | `speech-ad1378:src/probos/music/protocol.py:21`, `:57-64`, `:313-337`, `:401-408`; `scripts/musichost_worker.py:688-692`, `:739-747`; S0 contract D21. |
| P9 | **`MusicHostClient` has no public way to say a phrase is playing.** Its job lock is private. | `speech-ad1378:src/probos/music/host_client.py:435` (`self._job_lock`); the public surface is `closed`, `describe`, `play`, `probe`, `health`, `exchange`, `close` (`:437-536`). |
| P10 | The Captain-order route pattern exists, and so does the sensory-route pattern. Agent tools cannot reach loopback. | `routers/agent_stop.py:52-59` (Captain order: 503, then 403 without a token); `routers/perception.py:692` (camera binding under `require_crew_scope` only); `agent_stop.py:11-12` (`security/url_guard.py` refuses loopback to agent tools). |
| P11 | The operator-tool pattern and its helpers exist. | `audio/tts/piper_backend.py:62` (`anchor_install_path`), `:70` (`resolve_executable_path`); `execution/command_env.py:134` (`trusted_command_env`); `THIRD_PARTY_LICENSES.md:178-183` (Kokoro entry) at `a787a618`. |
| P12 | **The licence policy.** Permissive and weak-copyleft (unmodified) dependencies are allowed; GPL only in a separate operator-installed process; AGPL case by case; paid licences rejected. | `THIRD_PARTY_LICENSES.md:62-73` at `a787a618`. |
| P13 | numpy is a ProbOS core dependency; scipy, numba and librosa are not. | `pyproject.toml:86` (`numpy>=2.0`). |
| P14 | **librosa's pYIN snaps its output to a pitch-bin grid** (10 bins per semitone by default, so ±5 cents), refines candidates by parabolic interpolation only before binning, and requires `sr / fmin < frame_length - 1`. Its Viterbi decoding grows with the square of the bin count. | librosa `core/pitch.py` (`f0 = freqs[states % n_pitch_bins]`, `n_bins_per_semitone = ceil(1/resolution)`, `__check_yin_params`); Torbi benchmark (librosa Viterbi, 1,440 states: 208 timesteps/s on 1 CPU). Section 16. |

## 2. Overview

**The faculty: hearing non-speech sound, `probos.audio.hearing`** (beside `audio/tts` and `audio/expressive`). It turns one listening window of one input channel into **numbers**: a frame track (pitch, voicing, level), onsets, and from them notes and phrases. It knows no instrument. The instrument input is the operator's **hearing profile** (`tools/hearing/hearing.json`).

1. **The worker, one-shot.** `scripts/hearing_worker.py` runs once per listen, from the operator venv `tools/hearing/venv` (librosa, sounddevice, numpy; it cannot import `probos`). It reads one request line, opens the profile's input, keeps device channel 1 only, ends the window when the phrase ends or `max_s` passes, **closes the device**, analyses in memory (pYIN for voicing and the pitch track, YIN to refine each frame below the bin grid, onset detection, frame RMS), prints one reply line of numbers, and exits. Its memory is the only place the audio ever exists.
2. **`HearingListener`** (`listener.py`) runs the worker: spawn, request, the `listening` and `captured` lines, the reply, a deadline, kill on cancel or session close.
3. **`HearingSessions`** (`sessions.py`) holds the Captain's listening sessions in memory and emits every session and listening event. It is the single owner of that state.
4. **Pure, stdlib-only analysis on the ProbOS side:** `features.py` segments the frame track into notes and phrases; `compare.py` lines a heard phrase up with note events and measures the errors (S2's input; built now, used by S2).
5. **The tool `listen_to_sound`** (`tools/hearing_tool.py`), offered only to an agent type on `hearing.crew_allowlist` (empty by default), only on a root conversational run, and only while the Captain's session for that agent is open.
6. **The Captain's routes** (`routers/hearing.py`) open, close and list sessions. **The HXI's toggle and indicator are the HXI lane's slice, S1-H** (section 14), which this contract specifies as an interface.

**Rejected heavier designs (one line each):**
- *Hearing inside the music host worker* (option a): it would change S0's codec, `OPS` and contract checks (P8), so the expressive faculty would carry hearing. Listening would also wait for SWAM's 21-s warm-up, and a hearing fault would restart the instrument.
- *In-process analysis* (option c): it would add numba, llvmlite, scipy, scikit-learn and soxr to `pyproject.toml` and an audio callback to the vessel process (P13). No precedent: Kokoro and the music host sit outside.
- *A persistent supervised hearing worker:* it would duplicate about 500 lines of `MusicHostClient`'s supervision, or refactor S0's client, and it would keep a capture device open between listens. A one-shot process costs about 1 to 3 s per listen (`MEASURE`) and closes the device by construction.
- *Push into perception* (hearing as an always-on sense): ambient listening is the privacy default the Captain has not granted. It would also need an always-open stream and event-driven activation.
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

**The venv** (`tools/hearing/venv`, Python 3.12, installed by `scripts/hearing-fetch.ps1`, pinned): `librosa==1.0.1` and what it requires (`numba` 0.68.1, which needs `numpy < 2.6`; `llvmlite`; `scipy`; `scikit-learn`; `joblib`; `decorator`; `soundfile`; `soxr`; `pooch`; `lazy_loader`; `msgpack`), `sounddevice==0.5.6`, `numpy==2.5.5`. The installer resolves once and **writes the resolved pins to `tools/hearing/pins.txt`** for the hand-back; H3 pastes them, and the `THIRD_PARTY_LICENSES.md` entry lists them.

**License posture** (the entry H6 writes, in the Kokoro entry's shape at `:178-183`):
- librosa ISC; numba BSD-2-Clause; llvmlite BSD-2-Clause (bundles LLVM, Apache-2.0 with LLVM exception); scipy, scikit-learn, joblib, pooch, lazy_loader BSD-3-Clause; decorator BSD-2-Clause; msgpack Apache-2.0; sounddevice MIT with PortAudio MIT-style; numpy BSD-3-Clause with its listed parts.
- **soundfile** BSD-3-Clause, bundling **libsndfile (LGPL-2.1-or-later)**; **soxr (python-soxr) LGPL-2.1-or-later**, bundling a patched libsoxr (LGPL-2.1-or-later) and PFFFT (BSD-like). Both are installed unmodified, as the policy allows for weak copyleft (`:70`). S1 never calls soxr (no resampling, D6); it is present because librosa requires it.
- Used by: `scripts/hearing_worker.py`, a ProbOS-authored worker running in a separate process. Installation: **not** in `pyproject.toml`. The worker imports only the standard library at module level; librosa, numpy, sounddevice and soundfile are imported only inside its loaders. No module under `src/probos` imports any of them (a test enforces this). The boundary carries one request line in and numbers out.

## 4. What the faculty perceives (honest bandwidth; `docs/architecture/hearing.md`, H6)

| Number | Meaning | Error (how known) |
|---|---|---|
| `pitch_hz`, `note`, `midi`, `cents` | The note's fundamental: the median of its refined frame pitches, excluding the first 50 ms and the last 30 ms. Named against **equal temperament with A4 = 440 Hz**. `cents` is how far it lies from the nearest named note (sharp is positive). | **±2 cents** on a steady harmonic tone (G-H1, synthetic); **±5 cents** on SWAM's bowed tone (G-H4). Reported to the nearest cent. If he tunes to A = 442 Hz, every A reads about +8 cents; that is a fact about the tuning, not an error. |
| `pitch_spread_cents` | The interquartile range of the note's refined frame pitches: how steady the pitch was. | It is not a vibrato rate or width, and the faculty does not claim one. |
| `start_s`, `dur_s` | When the note starts and how long it sounds, in seconds from the start of capture. | One hop is 11.6 ms at 44.1 kHz. **±25 ms** for a re-bowed or plucked attack (G-H2, synthetic; G-H4, SWAM). A slurred change of note is found from the pitch track and lags by up to about 50 ms (`MEASURE` on the SWAM Twinkle clip). |
| `onset` | What started the note: `energy` (a detected attack), `pitch` (a change of note under one bow) or `voicing` (sound after silence). | |
| `level_dbfs`, `peak_dbfs`, `noise_floor_dbfs` | Signal level at the interface input in dBFS: the note's median frame RMS, the window's peak sample, and the window's 10th-percentile frame RMS. A full-scale sine has an RMS of -3 dBFS. | About ±0.5 dB. It depends on his gain knob, so it compares notes within one session only. It is not loudness, bow pressure or a dynamic marking. |
| phrases | Groups of notes separated by at least `phrase_gap_s` (1.5 s) without a stable frame. | |
| `clipped`, `overflows` | Any sample at or above -0.1 dBFS, and how many capture blocks overflowed. | Counted, not estimated. |

**It does not perceive:** timbre or tone quality, bow noise, rosin, vibrato rate or width, chords and double stops (it tracks one pitch; a double stop gives one of them or noise), any channel but device channel 1 of the profile's input, room sound, and anything on the speech microphone. **It hears whatever reaches that channel:** if his voice or her instrument leaked into the pickup, they would appear as notes. G-H7 measures that this does not happen in his setup.

**What it keeps:** nothing (D9). **Credit:** the measuring is the faculty's; what she makes of it is hers.

## 5. Decisions

| # | Decision | Reason |
|---|---|---|
| D1 | **Capture and analysis run in a second operator worker, one-shot per listen** (`scripts/hearing_worker.py`, `tools/hearing/venv`). Ranked: (b) this; (a) the music host, rejected; (c) in-process, rejected (section 2). | P8 rules out (a) without changing the expressive faculty; P13 rules out (c). A one-shot process opens the input only while listening and needs no supervisor. |
| D2 | **librosa 1.0.1 pYIN, refined by YIN** (section 3). Per frame: if pYIN says voiced and the YIN estimate lies within **±50 cents** of pYIN's, the frame's pitch is YIN's; otherwise it is pYIN's bin value. The reply counts the refined fraction. `resolution` stays 0.1. | P14: pYIN alone gives ±5 cents of quantisation, and a finer `resolution` costs O(bins²) in Viterbi. YIN's parabolic estimate is sub-cent on a steady tone, and pYIN guards it against octave errors. |
| D3 | **Ezri pulls:** the tool `listen_to_sound`, effect tier `critical` by omission (serial), per-crew allowlist, root conversational runs only, withheld from plan mode, confinement and child runs (the S0 block's conditions). It refuses without an open session. | Auditable (each listen is a traced tool call), private (it listens only when asked, inside a session he opened), and phrase-by-phrase lessons need nothing more. Push is rejected (section 2). |
| D4 | **Module layout:** general and in-process: `audio/hearing/{__init__,protocol,features,compare,listener,sessions}.py`. Operator-side: `scripts/hearing_worker.py` (capture and pYIN), `scripts/hearing-fetch.ps1`, `scripts/hearing_smoke.py`. Glue: `tools/hearing_tool.py`, `routers/hearing.py`, `HearingConfig`, wiring. **`probos.audio.hearing` imports nothing from `probos.audio.expressive`, `probos.skills`, `probos.voice`, `probos.routers`, `probos.threads` or `probos.cognitive`** (AST test). | The Captain's two layers (#1935 comment 7259502461); the seams decision named this package. |
| D5 | **Comparison data** (`compare.py`, pure): `compare_attempt(model: HeardPhrase, attempt: Sequence[NoteRef], *, onset_window_s=0.25) -> Comparison`. `NoteRef` is a structural protocol (`pitch: int`, `start_s: float`, `dur_s: float`), which S0's `Note` satisfies without an import. Errors are **attempt minus model**: `cents_error`, `onset_error_ms` (after aligning the first matched onsets), `dur_ratio`. Unmatched model notes are `missed`; unmatched attempt notes are `extra`. `Comparison.as_record() -> dict` is what S2 writes into the take record's `measured` key. **S2 fills `measured`, not S1** (S0 section 9 said S1; S1 has no take to measure). | S2's lesson loop needs exactly this (#1935 decision 2). Built now because it is pure and small; it is the first thing to move to S2 if S1 runs short. |
| D6 | **Devices.** The profile names one capture endpoint by exact name **among devices with input channels** (a WASAPI output endpoint has the same name: S0 D23). The worker opens **every input channel the endpoint has** (2 here), and the callback keeps column `channel - 1` only; it never mixes and never asks the driver for fewer channels (shared-mode WASAPI may downmix). Shared mode by default (`exclusive: false`): capture latency does not matter offline, and shared mode coexists with the browser and TotalMix; `exclusive: true` is allowed, with **no silent fallback** (S0 D23's rule). The rate is the device's default unless the profile names one (44.1 kHz here); **analysis runs at the capture rate, with no resampling**: `frame_length` 4096 above 32 kHz, otherwise 2048, and `hop = frame_length // 8` (11.6 ms at 44.1 kHz). | P7. pYIN's check needs `sr / fmin < frame_length - 1`: at 44.1 kHz and 4096 that is any `fmin` above 10.8 Hz. |
| D7 | **Busy, absent and lost devices degrade:** not found → `device_unavailable` naming it; open refused → `device_busy`; stream error mid-capture → `device_lost` and **the partial capture is discarded**; worker missing or unstartable → `host_unavailable`. Each is a plain sentence to the agent and a WARNING log; the vessel keeps running. | Log-and-degrade, as S0. |
| D8 | **Latency budget** (call and response, not real time): spawn to `listening` ≤ 1.5 s; the phrase; `phrase_gap_s` 1.5 s; analysis ≤ 3 s plus 0.25 s per captured second, including librosa's import (`MEASURE`, G-H3). Deadline = `max_s + ANALYSIS_MARGIN_S`, with `ANALYSIS_MARGIN_S = 45.0` to start (60 s × 0.25 + 5 + 2, × 1.5 ≈ 33; rounded up until measured). If G-H3 measures worse than 0.5 s per second, stop and report. | BF-932's 19-41 s turn latency dwarfs it. |
| D9 | **Retention: S1 keeps no audio.** The capture buffer is the worker's own memory, bounded at `max_s × rate` float32 samples of one channel (60 s at 48 kHz is 11.5 MB) and freed when the process exits. The wire carries no samples (the decoder keeps only the known numeric fields, and the line is capped at 1 MiB). No take record, no file, no episode of audio. The only audio file S1 can write is `hearing_smoke.py --capture-clip`, run by the Captain himself, to `tools/hearing/clips/` (gitignored), never read by the vessel (`CAPTAIN-ANSWER` Q2). Storage under the vessel's data directory, list, play and delete are **S2**. | The Captain's retention answer (#1935 comment 7259414669) applies from the first recording, which is S2. |
| D10 | **Privacy: a session the Captain opens.** `POST /api/hearing/sessions/{agent_id}` opens one for one agent for `minutes` (default 30, at most `hearing.session_max_minutes`, 120). `POST …/close` closes it, **kills any listen in flight and discards what it captured**. Sessions live in memory: a restart closes them all. Expiry is checked on every access (no background task). The routes sit under `require_crew_scope`, as the perception and camera routes do (P10). `CAPTAIN-ANSWER` Q1. | His default stands until he answers: never ambient, only in a session he starts. The camera routes are the nearest sensory precedent. |
| D11 | **The indicator.** `HearingSessions` emits `hearing_session_changed` and `hearing_listening_changed` (Section 0). `listening: true` is emitted when the **worker** prints its `listening` line (the stream is open), and `listening: false` when it prints `captured` (the device is closed, before analysis), or when the process ends without it. `GET /api/hearing/sessions` returns the same fields (snapshot and live parity). **The HXI pill and toggle are S1-H** (the HXI lane, section 14); the live check needs them. Until then the only indicators are the tool result and, if Windows shows it for a line input, its microphone-in-use icon (to be confirmed at A5). | The single emission owner is the service, never the route or the tool. |
| D12 | **The speech-path guarantee, stated as what is enforced and what is not** (section 7). ProbOS enforces its own half: hearing opens only the profile's endpoint and channel; nothing hearing produces enters the thread store, the transcript path or STT; no audio leaves the worker. **It cannot enforce which device the browser's speech path opens** (P2, P3). S1-H adds the HXI's half: refuse to arm speech capture on the hearing input device. The supported setup is the Captain's: separate devices. | Do not claim an enforcement that does not exist. |
| D13 | **Feedback and "pause while she speaks".** Her instrument: the tool refuses `busy` while `runtime.music_host.playing` (a new public property, H5); her own play cannot start during her own listen, since tools in one run are serial. Her TTS: no server-side signal exists (P6). In S1 the capture window lies inside her tool call, so her reply to that turn is spoken after it; an earlier utterance may still be playing in the browser, and headphones plus a direct pickup keep it out (G-H7 measures). **The S2 lesson service owns the pause:** one lock over both her phrases and captures, and the HXI's TTS playback start and end (S1-H publishes them), so a capture pauses while a reply plays. | The fixed constraints of #1935 decision 3; P6. A residual race (the Captain starting her phrase in a second thread during a listen) has no supported actor but him; S2's single owner closes it. |
| D14 | **Tolerance for the first test: ±5 cents against an independent tuner**, plus the right note name. Why 5: about the smallest step a trained listener hears in this register; an open string drifts a few cents under the bow; the tracker's own error is ±2 cents (G-H1); a chromatic tuner is about ±1 cent. Synthetic clips: ±2 cents. SWAM clips: ±5 cents (its tuning and attack, not his signal path). | #1935 "Done when" S1. |
| D15 | **The recorded-clip step uses the real chain.** The profile's `input` is either a device or `{"clip": "<path>"}`. With a clip, the worker reads the WAV as its input (same gate, same analysis), so Ezri reports a clip's pitch through the whole tool path before anything listens live. The profile is read on every listen, so switching it needs no restart. | The "Done when" asks for a recorded clip first, then live. |
| D16 | **Clips.** (a) Synthetic: `hearing_worker.py --selftest` synthesises them in memory (CI-like ground truth). (b) SWAM: rendered once by the Builder from the spike's scratch pedalboard venv, **outside the repo**, into `tools/hearing/clips/` (G-H4). This tests the tracker on a bowed-string waveform, **not his real signal path**. (c) His: `--capture-clip`, recorded by him after A5 (Q2). | The issue's proposal, made honest. |

### Section 0: Event Types

Insert after `CREATIVE_SKILL_AFFINITY_QUERIED` (`src/probos/events.py:486`), as a new block:
```python
    # ── Hearing (AD-1378 S1) ───────────────────────────────────────
    HEARING_SESSION_CHANGED = "hearing_session_changed"  # AD-1378 S1
    HEARING_LISTENING_CHANGED = "hearing_listening_changed"  # AD-1378 S1
```
- `hearing_session_changed`: `{"agent_id", "session_id", "open": bool, "opened_at", "expires_at", "closed_reason": null | "captain" | "expired" | "shutdown"}`.
- `hearing_listening_changed`: `{"agent_id", "session_id", "listen_id", "listening": bool, "input_label", "channel", "started_at", "ended_by": null | "phrase_end" | "max_seconds" | "stop" | "session_closed" | "failed"}`.
Times are ISO-8601 Z. Only `HearingSessions` emits them, through `runtime.emit_event` (`runtime.py:2046`).

## 6. The worker boundary (hearing wire v1)

**Process.** `HearingListener` starts `<hearing.python_path> -I scripts/hearing_worker.py --profile <hearing.profile_path>` per listen, with `env=trusted_command_env()`, stdin and stdout as pipes and stderr to `<tempdir>/stderr.log` (BF-918). Paths are anchored as Kokoro's are (P11). `Popen` and every pipe read run on the listener's own `ThreadPoolExecutor(max_workers=2, thread_name_prefix="probos-hearing")` (BF-280), never the event loop or the voice executor.

**Lines.** One ASCII JSON object per line, at most 1 MiB.
- **Request** (exactly one): `{"v": 1, "id": <32 hex>, "op": "listen", "max_s": 1.0-60.0, "until": "phrase_end" | "window_end", "fmin_hz": number | null, "fmax_hz": number | null}`. `null` means the profile's value; a given value must lie inside the profile's range. Unknown fields, ops or types are `bad_request`.
- **Events:** `{"v": 1, "id", "event": "listening", "input_label", "channel", "channels_open", "sample_rate", "exclusive", "source": "device" | "clip", "started_ns"}` once the stream is open (for a clip, once the file is read); then `{"v": 1, "id", "event": "captured", "captured_s", "ended_by"}` once the device is closed.
- **Reply** (last line): `{"v": 1, "id", "ok": true, "engine": "librosa", "engine_version", "analysis": {"method": "pyin+yin", "frame_length", "hop_length", "sample_rate", "fmin_hz", "fmax_hz", "refined_fraction"}, "window": {"captured_s", "ended_by", "waited_s", "noise_floor_dbfs", "peak_dbfs", "clipped", "overflows"}, "frames": {"hop_s", "f0_hz": [number | null], "voiced_p": [number], "rms_dbfs": [number]}, "onsets_s": [number]}`, or `{"v": 1, "id", "ok": false, "error": <code>, "detail": <≤ 300 chars>}`.
- Rounding: `f0_hz` 0.01 Hz, `voiced_p` 0.001, `rms_dbfs` 0.1 dB (floor -200.0), times 0.0001 s. Arrays are equal in length and at most 8,000 frames (60 s at 48 kHz is 5,625).
- **Error codes:** `bad_request`, `device_unavailable`, `device_busy`, `device_lost`, `analysis_failed`, `unsupported`.
- **End of stdin during capture** ends the capture (`ended_by: "stop"`) and the worker still analyses and replies (the smoke uses it). **A kill discards everything.** The listener kills, never stops, for a session close, a cancellation or a deadline.
- **Exit codes:** 0 after a reply (a refusal included) or at end of stdin before a request; 2 cannot start (`hearing.json: <key>: <problem>`, or a failed import); 3 an unreadable line; 4 `v != 1`.

**Capture** (inside `load_capture(profile)`; numpy and sounddevice imported there): `sd.InputStream(device=<index>, channels=<the endpoint's max_input_channels>, samplerate=<rate>, dtype="float32", blocksize=1024, extra_settings=sd.WasapiSettings(exclusive=...), callback=...)`. The callback copies column `channel - 1` into a preallocated buffer, computes the block's RMS for the gate, counts `status.input_overflow`, and sets an event when the buffer is full or the gate ends the phrase. The main thread waits for that event, end of stdin, or `max_s`, then closes the stream **before** printing `captured`.

**The gate** (a pure helper, `PhraseGate`, stdlib only, tested): sound begins when block RMS ≥ `gate.sound_dbfs` for `gate.min_sound_s` (0.2 s); with `until: "phrase_end"`, the phrase ends once block RMS stays below `gate.sound_dbfs` for `gate.phrase_gap_s` (1.5 s) after sound began. No sound within `max_s` ends with `ended_by: "max_seconds"`. `waited_s` is the time before sound began.

**Analysis** (inside `load_analysis()`; librosa imported there, after the device is closed): `y` is the captured channel; `f0, voiced, p = librosa.pyin(y, fmin=, fmax=, sr=, frame_length=, hop_length=, center=True, fill_na=np.nan)`; `f0_yin = librosa.yin(y, fmin=, fmax=, sr=, frame_length=, hop_length=, center=True)`; refine per D2 (a pure numpy helper, `refine_pitch`, tested in CI because numpy is a core dependency); `rms = librosa.feature.rms(y=y, frame_length=, hop_length=, center=True)[0]`; `onsets_s = librosa.onset.onset_detect(y=y, sr=, hop_length=, backtrack=True, units="time")`. Frame k is at `k * hop / sr` for all three. Fewer samples than one frame gives empty arrays.

**CLI flags besides the protocol** (operator use only; the vessel never passes them): `--clip WAV` (analyse a file and print the reply; no events), `--selftest` (section 11, H3), `--capture-clip OUT --seconds N` (record device channel 1 to a 24-bit WAV; refuses a path outside `tools/hearing/clips/`; prints nothing else; Q2), `--devices` (list capture endpoints with index, host API, name, input channels and default rate; opens nothing).

**`tools/hearing/hearing.json` v1** (read only by the worker, on every run; unknown keys refused at every level; exit 2 naming the first bad key):
```json
{"v": 1,
 "input": {"device": "Analog (3+4) (RME Babyface Pro)", "host_api": "wasapi", "channel": 1,
           "exclusive": false, "sample_rate": null},
 "label": "the Captain's electric violin",
 "pitch": {"fmin_hz": 175.0, "fmax_hz": 1760.0},
 "gate": {"sound_dbfs": -45.0, "min_sound_s": 0.2, "phrase_gap_s": 1.5}}
```
- `input` is either the device form above or `{"clip": "<path to a WAV>"}`; `channel` counts from 1 within the Windows device.
- `label` (≤ 60 chars) is what the result calls the input. It is operator data, not faculty code.
- `pitch`: `fmin_hz` 20 to 2000 and below `fmax_hz`, `fmax_hz` up to 4200. 175 Hz is about F3, below the violin's G3 (196 Hz); 1760 Hz is A6. A narrower range is faster (P14).
- `gate.sound_dbfs` is -90 to -10; the default is replaced by the value `--level` measures at A5 (noise floor plus 15 dB).

## 7. The speech path: what is enforced, what is tested, what is only documented

| # | Guarantee | Enforced by | CI form | Live form (Captain, section 15) |
|---|---|---|---|---|
| S-1 | **The Captain's speech reaches Ezri as speech while he plays.** `test_captains_speech_reaches_ezri_as_speech_while_he_plays` | Hearing never touches the speech path or the DM route; the listen runs on the tool's own executor. | e2e (H5): while a listen is in flight (the fake worker holds the window open), a Captain message posted through the thread store is stored verbatim with `role="captain"`, and the listen still returns its result. | G-H8a: he talks to Ezri while playing; she answers what he said. |
| S-2 | **The violin never appears in the transcript.** `test_violin_never_appears_in_the_transcript` | Server: nothing from `probos.audio.hearing` writes the thread store or imports `probos.voice` or `probos.routers` (AST); the tool writes no message. Browser: S1-H refuses to arm speech capture on the hearing input device. | AST boundary test; e2e asserts the thread holds only the Captain's message after a listen. UI (S1-H): the transcript filter drops `[Music]`, `(music)`, `♪♪`, `[MUSIC PLAYING]`, `(violin playing)`. | G-H8b: with the voice loop armed, he plays for 60 s without speaking; the transcript count stays at zero. |
| S-3 | **The quiet acoustic sound of an electric violin reaching the BRIO is not transcribed.** `test_quiet_acoustic_sound_of_an_electric_violin_reaching_the_brio_is_not_transcribed` | Only the browser's chain: echo cancellation, noise suppression, Silero VAD, Whisper, the filter. **ProbOS cannot enforce it**, and CI cannot run Silero or Whisper (jsdom). Whisper may write fluent words for music (P5, section 16). | Honest CI form: the filter cases of S-2 only. That pins the markers; it does not prove music is never transcribed. | G-H8c: as G-H8b with the BRIO about 1 m from the violin, at his normal playing strength. A transcript is a defect for the HXI lane (a BF with the text and VAD scores), not for hearing. |
| S-4 | **An interface showing mic and violin as one stereo device: speech takes the mic channel alone.** (A fixed constraint; his setup does not need it.) | Not enforceable today: Chrome's echo cancellation appears to downmix a stereo capture to mono before the worklet sees it (section 16). The worklet takes channel 0 only (P4). | UI (S1-H): `pcmCaptureWorklet` forwards channel 0 of a two-channel input unchanged (pins P4); S1-H refuses to arm speech capture when the opened track reports `channelCount` 2 or the hearing input's name. | Not run: his devices are separate. `hearing.md` says such an interface must route the mic to its own Windows device. |
| S-5 | **Hearing never opens the speech mic.** | The worker opens only the profile's named endpoint, by exact name among input devices; the device lookup is a tested pure helper. | `test_device_lookup_exact_name_among_inputs_only`. | `--devices` shows which endpoint the profile resolves to. |
| S-6 | **No audio leaves the worker.** | The decoder keeps only the known numeric fields; the reply has no sample array; the line cap is 1 MiB. | `test_unknown_reply_fields_never_reach_the_result`; `test_reply_carries_no_samples`. | — |

## 8. The tool `listen_to_sound` (`src/probos/tools/hearing_tool.py`)

- `tool_id` `"listen_to_sound"`, `name` `"Listen to sound"`, `ToolType.UTILITY_AGENT`, following S0's `SynthPhraseTool` shape (AD-423a protocol). `invoke` never raises except `CancelledError`.
- **Imports:** `probos.audio.hearing.listener` (`HearingListener`, `ListenOutcome`), `probos.audio.hearing.features` (`segment`, `HearingResult`), `probos.audio.hearing.sessions` (`HearingSessions`). It reads `runtime.music_host.playing` and nothing else of S0.
- **Description (pinned verbatim as `DESCRIPTION`):**
  > Listen to the instrument input the Captain set up, for one phrase, during a listening session he has opened. You do not receive sound. You receive numbers measured from it: each note's pitch (the nearest note name and how many cents sharp or flat, against A4 = 440 Hz), when it starts and how long it lasts, and its level at the input. You do not receive tone, bow noise, vibrato detail, chords, or anything from his speech microphone, so say that you measured the pitch and timing, not that you heard the tone. Listening ends when the phrase ends, or after max_seconds. If the result says nothing was heard or that you could not listen, tell the Captain plainly.
- **Schema:** `max_seconds` (number, 1 to `hearing.max_listen_seconds`, default 15), `until` (`"phrase_end"` default, or `"window_end"`). Nothing else: the agent cannot choose the device, the channel, the range or the gate.
- **Invoke order:**
  1. `refuse_undeclared_params`.
  2. Allowlist re-check (BF-965) → `not_enabled`.
  3. The thread check (S0's D12: the context's `thread_id` names a chat thread whose participants include the agent) → `not_in_conversation`. **Reuse S0's check; do not copy it.** If S0's helper is private or bound to `music.crew_allowlist`, move the participant check into a public function `probos.tools.conversation_scope.agent_in_chat_thread(runtime, agent_id, thread_id) -> bool` and make S0's tool call it, behaviour unchanged (S0's tests must pass unchanged).
  4. `sessions.session_for(agent_id)` → `no_session` when none is open or it has expired.
  5. `runtime.music_host.playing` → `busy` ("your instrument is playing"); `sessions.listening(agent_id)` or a listen anywhere in flight → `busy`.
  6. `sessions.begin_listen(agent_id) -> listen_id`; `listener.listen(max_s, until, on_listening=…, on_captured=…)`; the two callbacks call `sessions.mark_listening(listen_id)` and `sessions.end_listen(listen_id, ended_by)`. `end_listen` also runs in a `finally`, with `"failed"` when the process ended without `captured`.
  7. Map the `ListenOutcome`; on `ok`, run `features.segment(...)` and build the result.
- **Statuses → result:**

| `ListenOutcome.status` | Tool `status` / `reason` | `ToolResult.error` |
|---|---|---|
| `ok`, at least one note | `heard` | `None` |
| `ok`, no note | `nothing_heard` / `no_sound` | `None` |
| `session_closed` (the Captain closed it mid-listen) | `not_listened` / `session_closed` | `None` |
| `cancelled` (the caller) | re-raise after the kill | — |
| `timeout` | `not_listened` / `timeout` | `"timeout"` |
| `host_unavailable` | `not_listened` / `host_unavailable` | `"host_unavailable"` |
| `device_unavailable`, `device_busy`, `device_lost` | `not_listened` / the same code | the same code |
| `analysis_failed`, `failed` (crash, protocol violation) | `not_listened` / `analysis_failed` | `"analysis_failed"` |

- **The `heard` result** (at most 8 phrases and 256 notes; beyond that `truncated: true`):
  ```json
  {"status": "heard", "listen_id": "…", "input": "the Captain's electric violin",
   "window": {"captured_s": 5.2, "ended_by": "phrase_end", "waited_s": 1.1, "noise_floor_dbfs": -71.3,
              "peak_dbfs": -9.8, "clipped": false, "overflows": 0, "sample_rate": 44100},
   "phrases": [{"start_s": 1.10, "end_s": 4.05,
                "notes": [{"note": "A4", "midi": 69, "cents": -3, "pitch_hz": 439.24, "pitch_spread_cents": 4,
                           "start_s": 1.10, "dur_s": 2.95, "level_dbfs": -19.2, "onset": "energy"}]}],
   "measured_with": {"engine": "librosa", "engine_version": "1.0.1", "method": "pyin+yin", "a4_hz": 440.0, "hop_s": 0.0116},
   "bandwidth": "Measured numbers only: pitch to about 2 cents on a steady note, onsets to about 25 ms, level at the input in dBFS. No tone, bow noise, vibrato detail, chords or speech.",
   "truncated": false}
  ```
  The `bandwidth` sentence is pinned. If G-H1, G-H2 or G-H4 measures worse than the figures it states, the Builder stops and reports.
- `not_listened` and `nothing_heard` carry `{"status", "reason", "message"}` with pinned messages: `no_session`: "The Captain has not opened a listening session for you, so nothing was listened to. He can open one in the HXI."; `busy`: "Your instrument is playing or another listen is running, so nothing was listened to."; `host_unavailable`: "The hearing worker is not installed or did not start, so nothing was listened to. The Captain can run scripts/hearing_smoke.py --devices to check it."; `no_sound`: "Nothing sounded on the input above its gate during the window."
- **The tool writes nothing:** no thread message, no Ship's Records entry, no file. The tool trace keeps the call and its numbers (AD-1203).
- **Enabling it:** `hearing: {enabled: true, crew_allowlist: [counselor]}` in `config/system.yaml`, with `dm_agentic.enabled` true. The session is opened in the HXI (S1-H).

## 9. Segmentation and comparison (pure, stdlib only)

**`features.py`:**
- Types (frozen dataclasses): `FrameTrack(hop_s, f0_hz: tuple[float | None, ...], voiced_p, rms_dbfs)`, `HeardNote(note, midi, cents, pitch_hz, pitch_spread_cents, start_s, dur_s, level_dbfs, onset)`, `HeardPhrase(start_s, end_s, notes)`, `HearingResult(window, phrases, measured_with, truncated)`.
- `A4_HZ = 440.0`; `note_name(midi) -> str` (sharps, C4 = 60, the same names S0's `pitch_number` reads); `cents_from(hz) -> tuple[int, float]` (nearest MIDI, cents; sharp positive).
- `segment(track, onsets_s, *, gate_dbfs, phrase_gap_s=1.5) -> tuple[HeardPhrase, ...]`:
  - a **stable frame** is voiced (`f0` not null, `voiced_p ≥ 0.5`) with `rms_dbfs ≥ gate_dbfs`;
  - a note **starts** at a stable frame after at least 3 non-stable frames (`voicing`), at a stable frame within one hop of an onset (`energy`), or at the first of at least 3 consecutive stable frames more than 50 cents from the running median of the current note (`pitch`);
  - a note **ends** at its last stable frame before at least 3 non-stable frames, or the frame before the next note starts;
  - a note shorter than `MIN_NOTE_S = 0.06` is dropped if isolated, otherwise merged into the preceding note;
  - the note's pitch is the median of its frames excluding the first 50 ms and the last 30 ms (all frames if fewer than 5 remain); `pitch_spread_cents` is their interquartile range in cents; `level_dbfs` is the median RMS;
  - a gap of at least `phrase_gap_s` without a stable frame starts a new phrase.
- Every threshold is a module constant, named in `hearing.md`.

**`compare.py`:**
- `compare_attempt(model, attempt, *, onset_window_s=0.25) -> Comparison`.
- Alignment: shift the attempt so that its first note's onset sits on the model's first note's onset (`offset_s` is recorded), then a Needleman-Wunsch alignment in order, with gap cost 1.0 and match cost `min(1.0, |Δt| / onset_window_s) + (0.5 if attempt.pitch != model.midi else 0.0)`. A pair with `|Δt| > onset_window_s` cannot match. Ties go to the earlier index. Deterministic.
- `Comparison(offset_s, matched: tuple[Match, ...], missed: tuple[int, ...], extra: tuple[int, ...], summary)`, with `Match(model_index, attempt_index, cents_error, onset_error_ms, dur_ratio)`. `cents_error = 100 * (attempt.pitch - (model.midi + model.cents / 100))`; `onset_error_ms = 1000 * (attempt.start_s + offset_s - model.start_s)`; `dur_ratio = attempt.dur_s / model.dur_s`. `summary`: `n_model`, `n_attempt`, `n_matched`, `median_abs_cents`, `median_abs_onset_ms`, `max_abs_onset_ms`.
- No tempo warping: a different tempo shows as growing onset errors, which is the honest reading. `as_record()` returns plain JSON types.

## 10. Files and placement

| File | New or changed | Milestone | Collides with S0? |
|---|---|---|---|
| `src/probos/audio/hearing/__init__.py` (docstring pointing to `docs/architecture/hearing.md`), `protocol.py`, `features.py`, `compare.py`; `tests/test_ad1378_s1_protocol.py`, `tests/test_ad1378_s1_features.py`, `tests/test_ad1378_s1_compare.py`, `tests/fixtures/ad1378_hearing_tracks.json` | new | H1 | no (S0 never touches `audio/hearing/`; M3b only edits `audio/__init__.py`'s docstring) |
| `scripts/hearing_worker.py`, `tests/fixtures/fake_hearing_worker.py`, `tests/test_ad1378_s1_worker.py` | new | H2 | no |
| `scripts/hearing-fetch.ps1` (modelled on `kokoro-fetch.ps1`), `scripts/hearing_smoke.py` | new | H3 | no |
| `src/probos/audio/hearing/listener.py`, `sessions.py`; `src/probos/routers/hearing.py`; `src/probos/api.py` (two lines, after `agent_stop`, `:302` and `:348`); `src/probos/events.py` (Section 0); `config_models/experience.py` (`HearingConfig` after S0's `MusicConfig`), `config_models/__init__.py`, `config.py` (`SystemConfig.hearing` after `music`), `docs/development/config-profiles.yaml`, the regenerated baselines; `tests/test_ad1378_s1_listener.py`, `tests/test_ad1378_s1_sessions.py` | new or changed | H4 | **yes, after S0**: the config files (S0 M4) |
| `src/probos/tools/hearing_tool.py`; `src/probos/tools/conversation_scope.py` (only if step 3 of section 8 needs it); `cognitive/agentic_dispatch.py` (own block after S0's synth block, `*hearing_ids,` after `*synth_ids,`); `startup/finalize.py` (`_wire_hearing` after `_wire_music`); `startup/shutdown.py` (`_close_hearing` after `_close_music_host`); `src/probos/audio/expressive/host_client.py` (the `playing` property); `tests/test_ad1378_s1_hearing_tool.py`, `tests/test_ad1378_s1_e2e.py`, `tests/test_ad1378_s1_boundaries.py` | new or changed | H5 | **yes, after S0** |
| `THIRD_PARTY_LICENSES.md` (entry, section 3), `docs/architecture/hearing.md`, `mkdocs.yml` (nav line after S0's Expressive Output line), `docs/research/reference-projects.md` (rows), `PROGRESS.md`, `DECISIONS.md` | changed or new | H6 | **yes, after S0** (S0 M6 edits the same files) |

Files that may hold unrelated Captain work: `config/system.yaml` (never staged), anything under `tools/` (gitignored). Stage explicit paths only, never `git add -A`, and run `git diff --cached --stat` before each commit.

## 11. Implementation sections

### Section 1 (H1, about 130 tool calls; may start now): the pure faculty
- `protocol.py`: `PROTOCOL_VERSION = 1`, `ERROR_CODES` (section 6), `MAX_LINE_BYTES = 1 << 20`, `MAX_FRAMES = 8000`, `encode_listen(*, max_s, until, fmin_hz=None, fmax_hz=None) -> tuple[str, bytes]`, and `decode_line(raw, expected_id) -> ListeningEvent | CapturedEvent | ListenReply | ListenRefusal`. The decoder is a hostile-wire boundary as S0's is: exact types (a bool is not a number; numbers finite; `null` only where section 6 allows it), the version, the id, equal-length frame arrays of at most `MAX_FRAMES`, `onsets_s` sorted and inside the window, and **only the known fields are kept**.
- `features.py` and `compare.py` per section 9.
- The fixture `ad1378_hearing_tracks.json`: hand-made frame tracks (an open A held for 3 s at +3 cents; four re-bowed notes; a slurred pair with no onset; a blip of 40 ms; two phrases with a 2-s gap; silence), each with its expected notes. Generate them with a small script kept in the test file as a helper, not as a checked-in generator.
- Exit: `pytest tests/test_ad1378_s1_protocol.py tests/test_ad1378_s1_features.py tests/test_ad1378_s1_compare.py -q -n 0`.

### Section 2 (H2, about 150 tool calls; may start now): the worker and its double
- `scripts/hearing_worker.py` per section 6. Standard library only at module level; `load_capture` and `load_analysis` hold the third-party imports. **Pure helpers, tested in the ProbOS venv:** `load_profile(path)` with `ProfileError(key, problem)`; `find_input_device(devices, name, host_api) -> int` over a list of plain dicts; `select_channel(block_rows, channel, n_channels)` on nested lists; `PhraseGate` (block RMS in, `begun`/`ended` out); `frame_params(sample_rate) -> (frame_length, hop)`; `parse_request(raw)`; `build_reply(...)` (rounding, the -200 floor, the caps). **numpy helpers, tested in CI** (numpy is a ProbOS core dependency, P13): `refine_pitch(f0_pyin, voiced, f0_yin, max_cents=50.0)`, `rms_dbfs(...)`.
- `tests/fixtures/fake_hearing_worker.py`: stdlib only; flags `--frames FILE` (a reply to send), `--fail CODE`, `--crash-after listening|captured`, `--hang`, `--slow-listening S`, `--record FILE` (writes the request it got). It prints `listening`, waits `--hold S` or until stdin closes, prints `captured`, then the reply.
- Tests that need librosa use `pytest.importorskip("librosa")`; in the ProbOS venv they skip with that reason, and H3's self-test is their evidence of record.
- Exit: `pytest tests/test_ad1378_s1_worker.py -q -n 0`.

### Section 3 (H3, about 120 tool calls; on the vessel PC; offline until the Captain's A5 go): installer, smoke, measurements
- `scripts/hearing-fetch.ps1`: `param([switch]$Force, [string]$DestDir = "tools/hearing")`; a uv venv on Python 3.12; `uv pip install librosa==1.0.1 sounddevice==0.5.6 numpy==2.5.5`; `uv pip freeze` to `pins.txt`; the "cannot import probos" check; write `hearing.example.json` (section 6) if absent; never write `hearing.json`; create `clips/`; **run `--selftest` once**, which also fills numba's cache; print the next steps (section 15).
- `scripts/hearing_smoke.py` (ProbOS venv; `--python` and `--profile` default to `tools/hearing/venv/Scripts/python.exe` and `tools/hearing/hearing.json`). Flags: `--devices`; `--selftest` (runs the worker's `--selftest`, then `features.segment` on each case's frames, and prints a PASS/FAIL table against ground truth: this crosses the worker-to-faculty seam); `--clip WAV`; `--level --seconds N` (per-channel block RMS printed twice a second, then the noise floor and a suggested `gate.sound_dbfs`; **after A5**); `--capture-clip OUT --seconds N` (**after A5 and Q2**); `--listen [--max S]` (one listen through `HearingListener`, as the tool would, printing the result). It writes nothing except through `--capture-clip`, and never runs the vessel.
- **The worker's `--selftest`:** harmonic tones (fundamental plus 8 harmonics at 1/k, a 50-ms attack, 3 s) at MIDI 55, 62, 69 and 76, and at A4 detuned by +7 and -13 cents, with white noise 30 dB down; a four-note re-attacked sequence with known onsets; a 2-s silence. It prints frames and ground truth per case and writes nothing.
- **Gates (measured here; numbers pasted in the hand-back and on #1935):**
  - **G-H1** pitch, synthetic: every case within ±2 cents, no octave error.
  - **G-H2** onsets, synthetic: every re-attack within ±25 ms; no extra note.
  - **G-H3** timing: spawn to `listening` (expect ≤ 1.5 s); analysis time per captured second (expect ≤ 0.25 s, stop if > 0.5 s); the first and the second run (numba cache cold and warm). Set `ANALYSIS_MARGIN_S` from these: 60 × (measured per-second cost) + measured import time + measured spawn, × 1.5, rounded up to 5 s.
  - **G-H4** SWAM clips: from the spike's scratch pedalboard venv, **outside the repo**, render SWAM Violin 3 with vibrato depth 0: held G3, D4, A4 and E5 (3 s each) and the first Twinkle phrase at D major, 80 bpm, detached. Save them to `tools/hearing/clips/swam-*.wav`. Pass: each held note within ±5 cents and named right; the Twinkle phrase gives 14 notes (repeated notes re-bowed), every onset within ±25 ms of the score after aligning the first. Measure and report the slurred-onset lag on one legato pair. **Plays nothing aloud.**
  - **G-H5** (after A5): `--devices` resolves the profile to the WASAPI input `Analog (3+4) (RME Babyface Pro)` with 2 channels at 44100 Hz; `--level` shows channel 1 moving when he plays and channel 2 still.
- Exit: `pytest tests/test_ad1378_s1_worker.py -q -n 0` with librosa importable in a throwaway run (`PYTHONPATH` to `src`, the hearing venv's python, only for the importorskip tests), the gate table pasted, and `pins.txt` pasted.

### Section 4 (H4, about 150 tool calls; after S0 merges): listener, sessions, routes, config, events
- **4a, `HearingConfig`** (`config_models/experience.py`, after S0's `MusicConfig`; docstring `"""AD-1378 (#1935) S1 -- the hearing faculty's worker and the listen_to_sound tool, off by default. ..."""`): `enabled: bool = False`; `crew_allowlist: list[str] = Field(default_factory=list)`; `python_path: str = "tools/hearing/venv/Scripts/python.exe"`; `profile_path: str = "tools/hearing/hearing.json"`; `max_listen_seconds: float = 30.0` (validator 1 to 60); `session_default_minutes: int = 30` and `session_max_minutes: int = 120` (validators 1 to 240, default ≤ max). Re-exports; `SystemConfig.hearing` after `music`. **Facade counts:** S0's post-M4 numbers plus 1 public name, 1 owned, 1 own model and 7 field definitions; update the asserts in `tests/test_ad1270e1_config_facade.py` with a comment. **Stop and report if the checker prints another delta.** One `hearing.enabled` row in `docs/development/config-profiles.yaml`.
- **4b, `listener.py`:** `HearingListener(*, python_path, profile_path, worker_script="scripts/hearing_worker.py")`; `async listen(*, max_s, until, on_listening, on_captured) -> ListenOutcome`; `listening: bool` (a public property); `kill(reason) -> None` (used by a session close); `close()` (synchronous, idempotent, never raises; kills a run in flight and removes its tempdir). One listen at a time: a second call answers `busy` at once. Deadline per D8. A protocol violation (an unparsable line, a wrong id, a failed decode, an event out of order) kills the worker and answers `failed`, with a bounded `repr` in a WARNING. The stderr tail (≤ 500 bytes) goes to the log only. `ListenOutcome(status, reply: ListenReply | None, ended_by, detail)`, with `LISTEN_STATUSES = ("ok", "busy", "cancelled", "session_closed", "timeout", "host_unavailable", "device_unavailable", "device_busy", "device_lost", "analysis_failed", "failed")`.
- **4c, `sessions.py`:** `HearingSessions(emit, *, clock=time.time, default_minutes, max_minutes)`. `open(agent_id, minutes=None) -> Session` (replaces an open session with a new expiry; emits once); `close(agent_id, reason) -> bool` (emits; if a listen is in flight for that agent, calls the registered killer first); `session_for(agent_id) -> Session | None` (expires lazily, emitting `expired` once); `begin_listen`, `mark_listening`, `end_listen` (each emits at most once per transition; `end_listen` is idempotent); `snapshot() -> dict` (the GET body); `close_all(reason)`. It never touches the listener except through the killer callback the tool registers for the duration of a listen.
- **4d, `routers/hearing.py`** (prefix `/api/hearing`, every route `dependencies=[Depends(require_crew_scope)]`): `GET /sessions`; `POST /sessions/{agent_id}` (body `{"minutes": int | null}`, `extra="forbid"`); `POST /sessions/{agent_id}/close`. 503 `hearing_unavailable` when `runtime.hearing_sessions` is absent (hearing disabled); 404 `agent_not_found` (resolve slot ids as `agent_stop._slot_id` does: through `identity_registry.resolve_slot_id`); 422 `not_enabled_for_agent` when the agent's type is not on `hearing.crew_allowlist`; 422 for bad minutes. The routes emit nothing themselves. `GET` also returns `input: {"label", "device" | "clip", "channel"}`, read from the profile without opening anything (S1-H uses `device` for the speech-mic guard); a missing or invalid profile gives `input: null` and `input_problem`.
- **4e, `api.py`:** import `hearing as hearing_router` after `agent_stop as agent_stop_router` (`:302`) and add `hearing_router` to the loop after `:348`.
- **4f, events:** Section 0.
- Exit: `pytest tests/test_ad1378_s1_listener.py tests/test_ad1378_s1_sessions.py tests/test_ad1270e1_config_facade.py tests/test_ad1185_config_profiles.py -q -n 0`, plus the facade checkers.

### Section 5 (H5, about 160 tool calls; after S0 merges): the tool, wiring, the seam tests
- **5a.** `tools/hearing_tool.py` per section 8. Export `HEARING_TOOL_ID` and `HEARING_WITHHELD_CONTEXT_KEYS`.
- **5b, `cognitive/agentic_dispatch.py`:** its own block after S0's `synth_ids` block, armed only when `hearing.enabled`, the agent's type is allowlisted, the run is a root conversational run, `plan_mode_tool_ids is None`, `confinement is None` and the hearing service is wired; registers idempotently. `*hearing_ids,` after `*synth_ids,`. Never in `PLAN_MODE_TOOL_IDS`, `ROUTINE_TOOL_IDS`, `ELEVATED_TOOL_IDS` or `PARALLEL_SAFE_TOOL_IDS`. **Collision re-check first**, exactly as S0's 5c (`git fetch origin`; `git log --oneline HEAD..origin/main -- src/probos/cognitive/agentic_dispatch.py`; open PRs touching it; BF-1015's status); re-anchor if needed and record the base SHA in the commit message.
- **5c, `startup/finalize.py`:** `_wire_hearing(*, runtime, config)` right after `_wire_music`'s call. When `hearing.enabled`: build `HearingListener` and `HearingSessions` (its `emit` is `runtime.emit_event`), set `runtime.hearing_listener` and `runtime.hearing_sessions`; one INFO line naming each allowlisted type with its callsign. When disabled, both are `None`. It starts nothing.
- **5d, `startup/shutdown.py`:** `_close_hearing(runtime)` on the line after `_close_music_host(runtime)`: `close_all("shutdown")`, then `listener.close()`.
- **5e, `audio/expressive/host_client.py`:** `@property def playing(self) -> bool` returning `self._job_lock.locked()`, with a docstring ("True while a play or probe holds the host; never blocks, never spawns"). Nothing else in S0's files changes.
- Exit: `pytest tests/test_ad1378_s1_hearing_tool.py tests/test_ad1378_s1_e2e.py tests/test_ad1378_s1_boundaries.py tests/test_ad1378_s0_synth_tool.py tests/test_ad1378_s0_host_client.py tests/test_ad1229_message_receipts.py tests/test_ad1156_plan_execute_mode.py tests/test_ad1356_s2_tool_effect_table.py -q -n 0`.

### Section 6 (H6, about 70 tool calls; after S0 merges): licences, the faculty page, trackers
- `THIRD_PARTY_LICENSES.md`: the entry "Hearing worker: librosa and its dependencies, sounddevice, PortAudio, numpy (AD-1378 S1)", in the Kokoro entry's shape, with section 3's posture and `pins.txt`'s versions.
- `docs/architecture/hearing.md`: section 4's table and lists, the segmentation constants, section 7's table, the stereo-device guidance, the privacy model (sessions, indicator, no storage), and how to read a result. Modelled on `docs/architecture/self-perception-framing.md` and S0's `expressive-output.md`. `mkdocs.yml`: `- Hearing: architecture/hearing.md` after S0's Expressive Output line.
- `docs/research/reference-projects.md`: rows for librosa (`checked`), libf0 (`considered`), aubio (`rejected`), Last reviewed 2026-11-29.
- Trackers: section 18.

## 12. Tests (no hardware in CI)

| File | Named tests (at minimum) |
|---|---|
| `test_ad1378_s1_protocol.py` (H1) | `test_encode_listen_bounds_and_nulls`, `test_decode_events_then_reply_in_order`, `test_decode_refuses_wrong_id_version_or_types`, `test_bool_is_not_a_number`, `test_frame_arrays_equal_length_and_capped`, `test_unknown_reply_fields_never_reach_the_result`, `test_reply_carries_no_samples`, `test_refusal_needs_code_and_detail`, `test_line_over_one_mib_refused` |
| `test_ad1378_s1_features.py` (H1) | `test_open_string_is_one_note_with_its_cents`, `test_cents_sign_sharp_is_positive`, `test_note_names_match_pitch_number`, `test_rebowed_notes_split_on_energy_onsets`, `test_slurred_change_splits_on_pitch`, `test_short_blips_are_not_notes`, `test_note_pitch_ignores_attack_and_release`, `test_gap_starts_a_new_phrase`, `test_silence_gives_no_phrase`, `test_level_is_median_rms`, `test_module_imports_stdlib_only` |
| `test_ad1378_s1_compare.py` (H1) | `test_identical_phrase_matches_with_zero_errors`, `test_errors_are_attempt_minus_model`, `test_alignment_uses_first_onsets`, `test_onset_window_bounds_matches`, `test_missed_and_extra_notes_listed`, `test_wrong_pitch_still_matches_in_time`, `test_deterministic_tie_break`, `test_s0_note_satisfies_noteref` (a dataclass with S0's three fields, no S0 import), `test_as_record_is_plain_json` |
| `test_ad1378_s1_worker.py` (H2; H3 adds the importorskip set) | `test_worker_imports_no_probos_and_only_stdlib_at_module_level` (AST), `test_profile_refuses_unknown_keys_and_names_the_key`, `test_profile_clip_or_device_form`, `test_device_lookup_exact_name_among_inputs_only`, `test_channel_one_only_never_a_mix`, `test_stream_opens_every_endpoint_channel`, `test_phrase_gate_needs_sound_first`, `test_phrase_gate_ends_after_the_gap`, `test_frame_params_by_rate`, `test_refine_pitch_accepts_within_50_cents_only`, `test_reply_rounding_floor_and_caps`, `test_capture_clip_refuses_a_path_outside_clips`; importorskip: `test_pyin_selftest_tones_within_two_cents`, `test_onsets_selftest_within_25_ms` |
| `test_ad1378_s1_listener.py` (H4) | `test_listening_callback_comes_from_the_worker_line`, `test_captured_callback_before_the_reply`, `test_deadline_kills_and_answers_timeout`, `test_crash_before_captured_is_failed_and_end_listen_runs`, `test_kill_discards_the_capture`, `test_second_listen_is_busy`, `test_cancelled_caller_kills_and_reraises`, `test_stderr_tail_only_in_the_log`, `test_runs_off_the_event_loop_and_voice_executor`, `test_close_is_idempotent`, `test_missing_python_is_host_unavailable` |
| `test_ad1378_s1_sessions.py` (H4) | `test_open_emits_once_and_snapshot_matches`, `test_close_kills_listen_in_flight`, `test_expired_session_refuses_and_emits_once`, `test_single_emission_owner` (the routes emit nothing; count events), `test_listening_true_then_false_once_each`, `test_close_all_on_shutdown`, `test_routes_require_crew_scope`, `test_route_404_422_503`, `test_get_reports_input_without_opening_it` |
| `test_ad1378_s1_hearing_tool.py` (H5) | `test_absent_when_disabled_or_not_allowlisted`, `test_absent_in_plan_mode_confinement_and_child_runs`, `test_invoke_rechecks_allowlist`, `test_refuses_outside_a_chat_thread`, `test_refuses_without_an_open_session`, `test_refuses_busy_while_the_instrument_plays`, `test_status_maps_to_result` (parametrised over section 8), `test_description_and_bandwidth_pinned`, `test_result_caps_and_truncated`, `test_writes_nothing`, `test_music_host_playing_property_tracks_the_job_lock` (S0's fake music-host worker) |
| `test_ad1378_s1_e2e.py` (H5; crosses the seams) | `test_e2e_captain_opens_session_then_ezri_hears_an_open_a` (route → offer → tool → fake worker with the open-A track → result `A4`, `-3` cents → events `listening` true then false in order → `GET` matches the last event); **`test_captains_speech_reaches_ezri_as_speech_while_he_plays`**; **`test_violin_never_appears_in_the_transcript`** (server form: the thread holds only the Captain's message after a listen; nothing in the transcript path); `test_closing_the_session_kills_the_listen_and_discards`; `test_e2e_worker_crash_leaves_runtime_running_and_agent_told` |
| `test_ad1378_s1_boundaries.py` (H5) | `test_hearing_faculty_imports_no_expressive_skill_voice_router_or_cognitive` (AST), `test_no_src_module_imports_audio_or_dsp_packages` (librosa, numba, llvmlite, scipy.signal, soundfile, soxr, sounddevice, aubio, essentia, pedalboard), `test_expressive_faculty_imports_no_hearing` |

**Tests that must not change:** every `tests/test_ad1378_s0_*.py` (S0's tool tests pass unchanged even if section 8 step 3 moves the thread check), `test_ad1229_message_receipts.py`, `test_ad1156_plan_execute_mode.py`, `test_ad1356_s2_tool_effect_table.py`, every `tests/test_ad738g_*.py`. Only the counts in `test_ad1270e1_config_facade.py` change, with a comment.

**The Captain's third test, `test_quiet_acoustic_sound_of_an_electric_violin_reaching_the_brio_is_not_transcribed`, has no honest CI form** (section 7, S-3); it is G-H8c. Its UI filter cases are S1-H's.

**Focused gates (`-n 0`; set `PYTHONPATH` to the worktree's `src`, since the venv's editable install maps `probos` to `D:\ProbOS\src`):** per section 11. **The broad gate runs once** for S1, by the orchestrator: `scripts/run_test_gate.py --label ad-1378-s1 --receipt logs/gates/ad-1378-s1.receipt.json`.

## 13. Milestones, budgets and the review plan

| M | Content | Budget (tool calls) | Needs | Exit |
|---|---|---|---|---|
| H1 | pure faculty: protocol, features, compare | 130 | nothing | H1 gate |
| H2 | worker, fake worker | 150 | nothing | H2 gate |
| H3 | installer, smoke, G-H1 to G-H4 (G-H5 after A5) | 120 | the vessel PC; the spike's scratch pedalboard venv for G-H4 | gate table, `pins.txt`, `ANALYSIS_MARGIN_S` |
| H4 | listener, sessions, routes, config, events | 150 | S0 merged (config files) | H4 gate, checker counts |
| H5 | tool, dispatch block, wiring, `playing`, e2e | 160 | S0 merged; H4 | H5 gate, 5b re-check output |
| H6 | licences, `hearing.md`, rows, trackers | 70 | S0 merged; H3's pins | link check of the new page |

**Total about 780 tool calls.** **Order (a DAG):** H1 ∥ H2 → H3 (needs H1's `features` and H2's worker) → [S0 merges; merge `origin/main` into the S1 branch] → H4 → H5 → H6. H1 to H3 live on `feat/ad-1378-s1-hearing-<date>`, branched from `origin/main`, and touch only new files, so they cannot collide with S0's branch. One PR for S1.

**Review plan** (the GPT-6.1 Sol Diff Reviewer, delegated by the orchestrator):

| Candidate | Content | Kind |
|---|---|---|
| K1 | H1 + H2 | Round 1 (the wire contract both sides share), then deltas |
| K2 | H3 | Round 1; property: nothing writes audio except `--capture-clip`, and nothing plays sound |
| K3 | H4 | Round 1 (consumers: the facade checkers, `require_crew_scope`, `emit_event`) |
| K4 | H5 | Round 1, **high risk** (privacy, the offer conditions, S0's surfaces); also run the Copilot Diff Reviewer if the main session is Claude |
| K5 | H6 | Delta-sized; docs and licences |

**Section audit (the Builder ticks each):** sections 6 and 9 → H1 and H2 tests; section 3 and G-H1 to G-H5 → H3's table and pins; D10, D11 and Section 0 → H4 tests; sections 7 and 8, D3, D12 and D13 → H5 tests; section 4 → `hearing.md` and the pinned `bandwidth` sentence.

**Mutation rows** (one at a time on the frozen candidate, each restored byte for byte; one campaign of record per candidate):

| # | Mutant | Must fail |
|---|---|---|
| Y1 | Drop the session check from the tool | `test_refuses_without_an_open_session` |
| Y2 | Drop the allowlist condition from the 5b block | `test_absent_when_disabled_or_not_allowlisted` |
| Y3 | Drop the invoke-time allowlist re-check | `test_invoke_rechecks_allowlist` |
| Y4 | Drop the `music_host.playing` check | `test_refuses_busy_while_the_instrument_plays` |
| Y5 | Emit `listening: true` at spawn instead of on the worker's line | `test_listening_callback_comes_from_the_worker_line` |
| Y6 | Close a session without killing the listen | `test_close_kills_listen_in_flight`, `test_closing_the_session_kills_the_listen_and_discards` |
| Y7 | Keep column 1 (device channel 2) | `test_channel_one_only_never_a_mix` |
| Y8 | Average the two channels | `test_channel_one_only_never_a_mix` |
| Y9 | Open only `channel` channels | `test_stream_opens_every_endpoint_channel` |
| Y10 | Set `MIN_NOTE_S` to 0 | `test_short_blips_are_not_notes` |
| Y11 | Include attack frames in the note's pitch | `test_note_pitch_ignores_attack_and_release` |
| Y12 | Flip the cents sign | `test_cents_sign_sharp_is_positive` |
| Y13 | Let `compare_attempt` match beyond the onset window | `test_onset_window_bounds_matches` |
| Y14 | Compute errors as model minus attempt | `test_errors_are_attempt_minus_model` |
| Y15 | Pass unknown reply fields through to the result | `test_unknown_reply_fields_never_reach_the_result` |
| Y16 | Write the result into the thread | `test_writes_nothing`, `test_violin_never_appears_in_the_transcript` |
| Y17 | Change one word of `DESCRIPTION` or the `bandwidth` sentence | `test_description_and_bandwidth_pinned` |
| Y18 | Import librosa at the worker's module level | `test_worker_imports_no_probos_and_only_stdlib_at_module_level` |
| Y19 | Import `probos.voice` from `probos.audio.hearing` | `test_hearing_faculty_imports_no_expressive_skill_voice_router_or_cognitive` |
| Y20 | Skip lazy expiry | `test_expired_session_refuses_and_emits_once` |
| Y21 | Emit from the route as well | `test_single_emission_owner` |
| Y22 | Drop the deadline | `test_deadline_kills_and_answers_timeout` |
| Y23 | Accept YIN within 500 cents | `test_refine_pitch_accepts_within_50_cents_only` |
| Y24 | End the phrase before any sound | `test_phrase_gate_needs_sound_first` |
| Y25 | Match the device name among output devices too | `test_device_lookup_exact_name_among_inputs_only` |

## 14. S1-H, the HXI lane's part (an interface for the lane's own slice; `ui/` only)

Needed **before the live check** (section 15, steps 5 onward). This contract does not build it; it fixes what the backend gives it.
1. **Session toggle:** in Ezri's profile or the voice controls, open (`POST /api/hearing/sessions/{agent_id}` with `minutes`) and close; disabled when `GET` answers 503 or 422.
2. **Listening indicator:** visible app-wide while `hearing_listening_changed.listening` is true, naming the agent and the input label; reconciled with `GET /api/hearing/sessions` on load and on reconnect (snapshot and live parity). A separate, quieter session pill shows the time left, computed from `expires_at`.
3. **Speech-mic guard (S-2, S-4):** after `getUserMedia`, read the opened track's `label` and `getSettings().channelCount`. If the label equals `GET`'s `input.device`, or `channelCount` is 2 while a hearing session is open, do not arm speech capture, and say which device the speech path opened. Show the opened device's label in the voice controls in any case.
4. **TTS playback signal for S2 (D13):** expose the start and end of each spoken reply's playback (from `voice.ts`) in a form S2's lesson service can consume; the backend route is S2's.
5. **UI tests:** the transcript-filter cases of S-2 in `transformersWorker`'s tests; a `pcmCaptureWorklet` test that a two-channel input forwards channel 0 unchanged; the guard of item 3 with a stubbed track.

## 15. The Captain's live check (after S0's live check, S1's merge and S1-H)

**What he provides:** the A5 go (his violin input read for the first time); Q2 (may `--capture-clip` record his open string); a chromatic tuner (clip-on or phone) for D14; headphones on, as for S0.

1. `powershell -ExecutionPolicy Bypass -File scripts\hearing-fetch.ps1` (it runs the self-test; expect G-H1 and G-H2 PASS). Copy `tools\hearing\hearing.example.json` to `hearing.json`.
2. `d:\ProbOS\.venv\Scripts\python.exe scripts\hearing_smoke.py --devices`: the profile resolves to the WASAPI input `Analog (3+4) (RME Babyface Pro)`, 2 channels, 44100 Hz. Nothing is opened.
3. **A5 go.** `--level --seconds 15`: play, then stop. Channel 1 moves, channel 2 stays still. Put the suggested `sound_dbfs` into `hearing.json`. **G-H7, bleed:** run `--level` again while `musichost_smoke.py --note` plays in his headphones, and while Ezri speaks a sentence: channel 1 stays below the gate.
4. **Q2 yes:** `--capture-clip tools\hearing\clips\open-a.wav --seconds 8` while he bows the open A, then `--clip tools\hearing\clips\open-a.wav`. **G-H6:** the note is A4 and the cents agree with his tuner within ±5. Repeat for G, D and E if he likes.
5. Set `"input": {"clip": "tools/hearing/clips/open-a.wav"}`. Add `hearing: {enabled: true, crew_allowlist: [counselor]}` to `config/system.yaml`. **Restart the vessel.** Open a session for Ezri in the HXI. Say: "Ezri, listen to the recording of my open A." She reports A4 and the same cents as step 4 (**the recorded-clip test**).
6. Set the device form back (no restart needed). "Ezri, listen: I'll bow my open A." The indicator lights; he bows for about 3 s and stops; the indicator goes off about 1.5 s later; she reports A4 and its cents. **Done when (S1): within ±5 cents of his tuner, the note named right.** Then the other three strings.
7. **G-H8a:** during step 6 he talks to her while playing; she answers what he said. **G-H8b:** with the voice loop armed, he plays for 60 s without speaking: no transcript appears. **G-H8c:** the same with the BRIO about 1 m away at normal playing strength.
8. He closes the session in the HXI; the pill goes off. "Ezri, listen again": she says no session is open.

## 16. Prior art and blind spots

**Internal.**
- The issue's own facts (P2, the Kokoro pattern, BF-932's latency) and S0's seams (section 3b of the S0 contract: `probos.audio.hearing` named, honest-bandwidth pages, the scope guard).
- AD-733c-7's privacy invariant ("audio bytes never leave the browser") is the model for D9's: audio never leaves the hearing worker.
- AD-705a's single PCM tap and BF-309/BF-315's transcript filter (P4, P5) define what S1-H can and cannot add.
- AD-1343's Captain-order routes and the camera-binding routes (P10) set D10's pattern.
- `docs/research/` has no study of hearing or pitch tracking (only one line about "hearing conversations", `agent-situation-awareness-architecture.md:223`). `reference-projects.md` has no audio rows, so none is overdue (date used: 2026-11-29); S0's M6 adds pedalboard, DawDreamer and Windows MIDI Services, and H6 adds librosa, libf0 and aubio.

**External, each decided.**
- **librosa's pYIN source** ([pitch.py](https://librosa.org/doc/main/_modules/librosa/core/pitch.html)): the output is snapped to bins, the frame-length check, parabolic interpolation before binning. **Absorbed:** YIN refinement within ±50 cents (D2), `frame_length` by rate (D6), a narrow default range.
- **Viterbi cost** ([Torbi](https://pypi.org/project/torbi/): librosa's Viterbi decodes 208 timesteps/s at 1,440 states on one CPU). **Absorbed:** the profile's 175 to 1,760 Hz range gives about 800 states, about 0.3 of that cost; G-H3 measures it. **Rejected:** GPU Viterbi.
- **librosa 1.0.1** ([PyPI](https://pypi.org/pypi/librosa/json): ISC, 2026-11-12, numba ≥ 0.61) and **numba 0.68.1** ([PyPI](https://pypi.org/pypi/numba/json): numpy < 2.6), **soxr** ([PyPI](https://pypi.org/pypi/soxr/json): LGPL-2.1-or-later, bundles libsoxr). **Absorbed** into section 3.
- **libf0** ([PyPI](https://pypi.org/project/libf0/), [docs](https://groupmm.github.io/libf0/build/html/index_pyin.html)): MIT per the listing, "other" per GitHub metadata; the original pYIN plug-in is GPL-2.0-or-later ([c4dm/pyin](https://github.com/c4dm/pyin)). **Considered, deferred** as the fallback.
- **Chrome's echo cancellation downmixes stereo capture to mono** ([discuss-webrtc](https://groups.google.com/g/discuss-webrtc/c/dwA_mGq0Ey8), [W3C public-audio](https://lists.w3.org/Archives/Public/public-audio/2016JanMar/0000.html), [addpipe](https://blog.addpipe.com/recording-true-stereo-audio-using-getusermedia/); older sources, not confirmed for current Chrome). **Absorbed:** S-4 is documented as unsupported and guarded in S1-H, not claimed.
- **Whisper writes fluent text for non-speech** ([Barański et al., 2025](https://arxiv.org/abs/2501.11378); [Calm-Whisper](https://arxiv.org/html/2505.12969v1)). **Absorbed:** S-3's evidence is the live test; the CI filter cases are labelled as pinning markers only. **Considered, deferred:** a fine-tuned non-speech-robust model (the HXI lane's call).

**Blind spots this contract adds:**
- a shared-mode WASAPI open with fewer channels than the endpoint has may be downmixed by the driver (D6: open all, select one);
- the input and output endpoints share a name (D6);
- pYIN's 5-cent quantisation hiding his intonation (D2);
- his tuning reference not being 440 Hz (section 4: a fact, not an error);
- his speech or her instrument leaking into the pickup and being "heard" as notes (G-H7; section 4);
- TotalMix loopback on outputs 3/4 feeding SWAM into input 3 (G-H7 catches it);
- clipping at the interface (`clipped`, reported);
- a capture overflow under load (`overflows`, reported);
- numba's first-run compile making the first listen slow (the installer warms the cache; G-H3 measures cold and warm);
- a session closed mid-listen: the capture is discarded, not returned (D10);
- a restart during a listen: the process dies with the vessel's pipes, and sessions are in memory only;
- the qualification blind spot from S0 (her own render is always in tune) does not arise in S1, which hears only the Captain;
- the slurred-onset lag (`MEASURE`, G-H4), which S2's rhythm figures must allow for;
- Windows's microphone-in-use icon may or may not appear for a line input (checked at A5, not claimed).

## 17. What this does NOT change

- `ui/` (S1-H is the HXI lane's slice, section 14); the speech path, its device choice and its STT.
- The music host's protocol, worker, contract checks and reserved ops; S0's tool (except, if needed, calling the shared thread check, behaviour unchanged); S0's record format (`measured` stays null until S2).
- Memory, decay, dreams, episodes (no lesson memory in S1); BF-1018.
- Recordings, their storage under the vessel's data directory, list, play and delete (S2).
- The lesson loop, the TTS pause and skill registration (S2).
- `effect_tiers.py`, `agent_mode.py`, `agentic_loop.py`'s sets; `pyproject.toml`; `config/system.yaml`; `tests/test_layer_boundaries.py`.
- Any second consumer of hearing, any feature beyond section 4, any instrument knowledge in the faculty.

## 18. Tracking

- **`PROGRESS.md`** (top, at merge): `**AD-1378 S1 (2026-12-..), #1935 -- hearing: the crew's faculty for non-speech sound (probos.audio.hearing), a one-shot operator-installed worker (librosa pYIN, tools/hearing/), Captain-opened listening sessions with an indicator event, and the listen_to_sound tool (off by default, per crew member); no audio kept; #1935 stays open for S2.**`, then a bullet per milestone.
- **`DECISIONS.md`** (top of Era V, at merge): `### AD-1378 S1 -- hearing as a general faculty: numbers, not audio; a one-shot worker outside the vessel; listening only in a session the Captain opens (2026-12-.., #1935)`, carrying D1, D2, D9, D10, D12 and D13 in two to four sentences each.
- **No tracker edit in this revision.** The ledger pair is regenerated by `scripts/gen_ad_ledger.py`. There is no roadmap row.

## 19. Timeline (target: S0 to S2 by about 2026-12-20)

| Window | Work |
|---|---|
| Nov 30 to Dec 5 | **H1, H2, H3 on their own branch, in parallel with S0's M3b to M6.** H3's offline gates need the vessel PC, which S0's M6 also uses (Dec 4-5): run H3 on Dec 2-3. The Captain's **A5 go** any time after H3 (G-H5). |
| Dec 6 | S0 merges (S0 contract, section 19). Merge `origin/main` into the S1 branch. |
| Dec 7 to 9 | H4, H5, H6; K3 to K5 reviews. **S1-H** in the HXI lane in the same window. |
| Dec 10 | Broad gate, PR, **S1 merged about Dec 10**; the Captain's live check (section 15) on Dec 10-11. |
| Dec 11 to 18 | S2 (needs BF-1018 merged by about Dec 13, unchanged). |

**Verdict: holds only if H1 to H3 run beside S0, not after it.** Run one after the other, S1 is about 780 calls on top of S0's remaining 755, which puts S1's merge near Dec 13 and squeezes S2 to five days with BF-1018 still open. **Levers, in order:** (1) move `compare.py` to S2 (about 25 calls); (2) let S1-H's TTS signal (item 4) slip to S2; (3) drop `--capture-clip` if Q2 is no (the SWAM and synthetic clips stand in). None touches privacy or the speech-path guarantees.

**Risks not closed:** G-H3 (pYIN's speed on his machine); G-H4's slurred-onset lag; whether Windows shows a microphone icon for a line input; S-3 rests on the browser chain; A3 (where Ezri's voice plays) affects G-H7.

## 20. Follow-ups (the orchestrator files one consolidated issue after a duplicate search)

1. S2: the lesson service as the single owner of phrases and captures, with the TTS-playback pause (D13).
2. S2: write `Comparison.as_record()` into the take's `measured`.
3. HXI: an explicit speech-mic selection (`deviceId: {exact}`) in voice settings.
4. A persistent hearing worker, only if G-H3 shows the one-shot cost matters in lessons.
5. Tempo-scaled alignment in `compare.py`, if S2's rhythm figures need it.
6. The libf0 fallback, only if librosa fails a gate.
7. A non-speech-robust STT model, if G-H8 finds transcripts of playing.

## 21. Questions for the Captain (one batch; a recommendation for each)

1. **Q1, when hearing may listen** (his open question 3). *Recommend:* only during a session he opens in the HXI, for 30 minutes by default and at most 120, ended by him, by expiry or by a restart, with an indicator whenever the input is open. Never ambient. *Blocks:* nothing; this is the default.
2. **Q2, his own clip.** May `hearing_smoke.py --capture-clip` record about 8 s of his open string to `tools\hearing\clips\` (outside the repo and the vessel's data; nothing reads it but the smoke and the clip input; he deletes it when he wants)? *Recommend:* yes. *Blocks:* step 4 of section 15, and his clip in step 5 (the SWAM clip can stand in).
3. **Q3, a tuner.** Does he have a chromatic tuner (clip-on, or a phone app) to read the same open strings? *Recommend:* any one. *Blocks:* the ±5-cent check (D14).
4. **Q4, A5 go** (already asked in S0's spike). Read input 3 for the first time: `--level` (numbers only) and then, with Q2, the clip. *Blocks:* G-H5, G-H6 and everything live.
5. **Q5, A3** (already asked in S0): where Ezri's voice plays during a lesson. *Recommend:* the headphones. *Blocks:* G-H7's meaning.

## 22. Acceptance criteria

- [ ] Every milestone gate is green (H1 to H6). The facade checkers print the expected delta. The broad gate receipt `logs/gates/ad-1378-s1.receipt.json` is green.
- [ ] With `hearing.enabled` false (the default), every agent's offered tool list is unchanged, and `/api/hearing/*` answers 503 (tests).
- [ ] G-H1 to G-H4 pass and their numbers, `pins.txt` and `ANALYSIS_MARGIN_S` are on #1935.
- [ ] The mutation rows Y1 to Y25 each fail their named test.
- [ ] No module under `src/probos` imports an audio or DSP package; `probos.audio.hearing` imports none of the layers D4 names; the worker imports only the standard library at module level (tests).
- [ ] No audio is written by the vessel, the tool or the worker's protocol path; `--capture-clip` writes only under `tools/hearing/clips/` (tests).
- [ ] The Captain's live check (section 15) is reported on #1935: the open strings within ±5 cents of his tuner, and G-H8a to G-H8c.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 23. Verified Against Codebase (2026-11-29)

This worktree HEAD `9ae5c29a`; `origin/main` `a787a618`; S0 code read in `D:\ProbOS-worktrees\speech-ad1378`.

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
HOLDS: yes (so the session opener is the HXI, S1-H, not a script)
```

**Not verified in this pass:** how the HXI receives runtime events over its socket (the lane confirms; `GET /api/hearing/sessions` is the snapshot either way); `security/url_guard.py` itself (cited through `agent_stop.py`'s docstring); libf0's LICENSE file (404); current Chrome's stereo behaviour; whether Windows shows a microphone-in-use icon for a line input; S0's `synth_phrase_tool.py`, `MusicConfig` and the post-M3b paths, which do not exist yet (H4 and H5 re-anchor on the merged S0).
