# Hearing: what the faculty measures and does not (AD-1378 S1)

## Plain summary

A crew member can listen to one phrase of the Captain's instrument input and receive **numbers measured from it**: each note's pitch (the nearest note name and how many cents sharp or flat), when it starts and how long it lasts, and its level at the input. She receives no sound. This is **measured pitch and timing**. It is not hearing in the sense of tone, expression or music: the faculty does not perceive timbre, bow noise, vibrato detail, chords or speech, and she is told so in the tool's description and in every result.

It is off by default (`hearing.enabled: false`) and offered to no one until the Captain names the roles in `hearing.crew_allowlist`. Once enabled, hearing is **on** for an allowlisted crew member until the Captain mutes it (see the privacy model below). The design and its decisions are in the build contract, [`prompts/ad-1378-s1-hearing-the-violin.md`](https://github.com/seangalliher/ProbOS/blob/main/prompts/ad-1378-s1-hearing-the-violin.md); the faculty that plays the instrument is described in [expressive output](expressive-output.md), and hearing does not touch it.

## Architecture

Two layers, as for the expressive faculty:

- **The faculty, `probos.audio.hearing`.** General and crew-wide, and pure Python: the worker's wire protocol (`protocol`), the segmentation of frame measurements into notes and phrases (`features`), the comparison of an attempt with a model phrase (`compare`), the listener that supervises the worker process (`listener`) and the Captain's mute (`control`). It imports nothing from `probos.audio.expressive`, `probos.skills`, `probos.voice`, `probos.routers`, `probos.threads` or `probos.cognitive` (`test_hearing_faculty_imports_no_expressive_skill_voice_router_or_cognitive`), and no module under `src/probos` imports librosa, sounddevice or any other audio or DSP package (`test_no_src_module_imports_audio_or_dsp_packages`). The package, `features`, `protocol` and `compare` import only the standard library (`test_module_imports_stdlib_only`); `listener` and `control` import no numpy, scipy, librosa or sounddevice either, which was checked by reading the modules on 2026-11-30 and is not held by a test of its own.
- **The glue.** The tool `listen_to_sound` (`probos.tools.hearing_tool`), the routes under `/api/hearing` (`probos.routers.hearing`) and the `hearing` configuration (`HearingConfig`).

Capture and analysis run in a **separate operator worker**, `scripts/hearing_worker.py`, started once per listen from the operator's own venv (`tools/hearing/venv`, made by `scripts/hearing-fetch.ps1`) as `python -I scripts/hearing_worker.py --profile <hearing.json>`. The venv holds librosa 1.0.1, sounddevice and numpy, is not in `pyproject.toml`, and cannot import `probos`; `THIRD_PARTY_LICENSES.md` records the licences. The worker opens the input only while it listens. ProbOS and the worker exchange one request line in and numbers out, one JSON line each (at most 1 MiB): frame pitches, voicing probabilities, levels and onset times. No audio samples cross the pipe. In a lesson the request also names a file for the worker to write (`record_to`), and the reply then carries one more field, `recording`: on a successful write the path it wrote and four integers, still no samples (see [Recording](#recording)).

Pitch comes from librosa's pYIN (voicing and the pitch track) refined by YIN (sub-bin accuracy): where the two agree within 50 cents the frame takes YIN's value, otherwise pYIN's. Onsets come from librosa's onset detector. Analysis runs at the capture rate with no resampling: a frame of 4096 samples above 32 kHz, otherwise 2048, and a hop of an eighth of that (11.6 ms at 44.1 kHz). The notes are then built, in the vessel, by the pure functions of `features`.

The input is the operator's `tools/hearing/hearing.json`. Only the worker opens the audio input and reads the whole profile; the listener passes it the path, and `GET /api/hearing/state` (`_read_input` in `probos.routers.hearing`) reads in the vessel only the profile's `label`, its `device` or `clip` and its channel, to show the HXI, and opens nothing else. The profile holds the capture device by exact name among devices that have input channels, the host API, the channel (counted from 1), an optional exclusive mode, a label for the result, the pitch range (`fmin_hz`, `fmax_hz`) and the gate (`sound_dbfs`, `min_sound_s`, `phrase_gap_s`). The profile may name a WAV clip instead of a device, which runs the same chain from a file.

## What the faculty perceives

| Number | Meaning | Error (how known) |
|---|---|---|
| `pitch_hz`, `note`, `midi`, `cents` | The note's fundamental: the median of its refined frame pitches, excluding the first 50 ms and the last 30 ms. Named against **equal temperament with A4 = 440 Hz**. `cents` is how far it lies from the nearest named note (sharp is positive). | **±2 cents** on a steady harmonic synthetic tone; **±5 cents** on a bowed-string software instrument's tone (the SWAM violin). Reported to the nearest cent. If the player tunes to A = 442 Hz, every A reads about +8 cents; that is a fact about the tuning, not an error. |
| `pitch_spread_cents` | The interquartile range of the note's refined frame pitches: how steady the pitch was. | It is not a vibrato rate or width, and the faculty does not claim one. |
| `start_s`, `dur_s` | When the note starts and how long it sounds, in seconds from the start of capture. | One hop is 11.6 ms at 44.1 kHz. **±25 ms** for a struck or re-attacked synthetic note. On the software violin's bowed attacks typically within 25 ms, up to 60 ms. **A slurred change of note:** with a detected onset it is timed by that onset; with none it is timed by its first stable frame and lags by up to about 110 ms; `timed_by` says which. A note ends where the next one starts, or one hop after its last stable frame; at full precision notes never overlap, but the tool rounds `start_s` and `dur_s` to 0.01 s, so a note's delivered `start_s + dur_s` can pass the next note's delivered `start_s` by 0.01 s. |
| `onset` | What started the note: `energy` (a detected attack, confirmed by a rise in level), `pitch` (a change of note under one bow) or `voicing` (sound after silence). It does not say what timed the note. | |
| `timed_by` | What the note's `start_s` comes from: `onset` (a detected onset, up to `START_REACH_S` before the note's first stable frame) or `frame` (its first stable frame; no onset in reach). | A `frame`-timed note may lag its real start by up to about 110 ms (voicing confirms about 100 ms after an attack). |
| `level_dbfs`, `peak_dbfs`, `noise_floor_dbfs` | Signal level at the interface input in dBFS: the note's median frame level, the window's largest absolute sample, and the 10th percentile of the window's frame levels (-200 for an empty window). A full-scale sine has an RMS of -3 dBFS. | About ±0.5 dB. It depends on the interface's gain knob, so it compares notes within one listening sitting only. It is not loudness, bow pressure or a dynamic marking. |
| `gate_dbfs` | The gate the worker applied to this capture (the profile's `gate.sound_dbfs`), which also decides which frames count as stable. | Exact, to 0.1 dB. |
| phrases | Groups of notes separated by at least `PHRASE_GAP_S` (1.5 s) without a stable frame. | |
| `clipped`, `overflows` | Whether any sample reached 0.999 of full scale or more (at full scale, not near it), and how many capture blocks overflowed. | Counted, not estimated. |
| `refined_fraction` (worker only) | The share of voiced frames whose pitch took YIN's estimate; 0.0 when no frame is voiced. | Counted. A diagnostic in the worker's reply (`analysis.refined_fraction`, printed by `scripts/hearing_smoke.py`): the tool's result does not carry it, so she never receives it. |

These figures were measured on synthetic clips and on the software violin's rendered audio, **not** on the Captain's own signal path; the contract's live check (section 15) retakes them with his instrument.

**It does not perceive:** timbre or tone quality, bow noise, rosin, vibrato rate or width, chords and double stops (it tracks one pitch; a double stop gives one of them or noise), any channel but the profile's channel, room sound, and anything on the speech microphone. **It hears whatever reaches that channel:** if the Captain's voice or her own instrument leaked into the pickup, they would appear as notes.

**What it keeps:** nothing, outside a lesson the Captain started; inside one, see [Recording](#recording). **Credit:** the measuring is the faculty's; what she makes of it is hers.

## How notes are built

`features.segment(track, onsets_s, *, gate_dbfs, phrase_gap_s=1.5)` turns the worker's frames and onsets into phrases of notes. It is pure and uses the standard library only. `gate_dbfs` is always the reply's `window.gate_dbfs`, so the number that ended her window is the number that decides which frames are stable. Every threshold is a module constant of `probos/audio/hearing/features.py`:

| Constant | Value | What it is |
|---|---|---|
| `VOICED_P_MIN` | 0.5 | A stable frame is voiced: its pitch is not null and its `voiced_p` is at least this, and its level is at or above `gate_dbfs`. |
| `NOTE_GAP_FRAMES` | 3 | This many non-stable frames in a row end a note; a stable frame after them is a `voicing` start. |
| `PITCH_CHANGE_FRAMES` | 3 | This many consecutive stable frames off the note's pitch start a new note (a `pitch` start). |
| `PITCH_CHANGE_CENTS` | 50.0 | "Off the note's pitch" means more than this from the running median. |
| `ONSET_REACH_HOPS` | 1.0 | A stable frame is "at an onset" when it lies within this many hops of one. |
| `START_REACH_S` | 0.15 | An onset up to this long before a note's first stable frame times the note. |
| `REATTACK_RISE_DB` | 0.8 | The level rise across an onset that confirms a re-attack inside a note. |
| `REATTACK_BEFORE_S` | 0.05 | The rise's trough is the quietest frame in this long, at and before the onset. |
| `REATTACK_AFTER_S` | 0.10 | The rise's peak is the loudest frame in this long after the onset. |
| `MIN_NOTE_S` | 0.06 | A note whose stable span is shorter than this is merged into the note before it, or dropped. |
| `ONSET_TIME_SLACK_S` | 2e-4 | The worker reports times to 1e-4 s, so a reported time within this of a window edge is on it, and on it is inside. |
| `ATTACK_EXCLUDE_S`, `RELEASE_EXCLUDE_S` | 0.05, 0.03 | The first and last parts of a note, left out of its pitch. |
| `MIN_PITCH_FRAMES` | 5 | Fewer pitch frames than this after the exclusions, and the note's pitch uses all its frames. |
| `PHRASE_GAP_S` | 1.5 | A gap of at least this without a stable frame starts a new phrase. |

**What starts a note** (its `onset`): a stable frame after at least `NOTE_GAP_FRAMES` non-stable ones (`voicing`); a stable frame at a **confirmed re-attack** (`energy`); or the first of `PITCH_CHANGE_FRAMES` consecutive stable frames more than `PITCH_CHANGE_CENTS` from the running median of the current note (`pitch`). Where two could start a note on one frame, the first of voicing, energy and pitch wins.

**The split rule.** An onset never splits a note on its own: under background noise the detector fires inside steady tones. Inside a note, at a stable frame, an onset **confirms a re-attack** when it is unused, lies within `ONSET_REACH_HOPS` hops of the frame, lies inside the start window a note starting there would have, and the level rises across it by at least `REATTACK_RISE_DB` (the quietest frame in the `REATTACK_BEFORE_S` at and before it, against the loudest in the `REATTACK_AFTER_S` after it). The note is split only if the note it opens would survive the short-note rule, so two re-attacks closer together than a note can be are heard as one.

**The start rule.** A note's start window runs from the later of `START_REACH_S` before its first stable frame, one hop before the previous kept note's last stable frame and `MIN_NOTE_S` after the previous kept note's start, to `ONSET_REACH_HOPS` hops after its first stable frame. An onset qualifies when it is unused, in the window, and the loudest frame in the `REATTACK_AFTER_S` after it is at or above the gate (a noise onset before the sound does not reach it). With a qualifying onset the note's `start_s` is the earliest one and `timed_by` is `onset`; without one, `start_s` is its first stable frame and `timed_by` is `frame`. An energy start is always `timed_by: onset`.

**The end rule.** A note joined to the next (closed by the next note's start, with no gap of `NOTE_GAP_FRAMES` non-stable frames between them) ends at the next note's `start_s`; otherwise it ends one hop after its last stable frame. At full precision notes never overlap, and `dur_s` is `end_s - start_s`; the tool rounds both to 0.01 s afterwards (see the table above).

**What `timed_by` means for a reader.** `onset` says a detected onset timed the start, to within about 25 ms for a struck or re-bowed note and up to about 60 ms for a bowed one. `frame` says nothing in reach timed it: the start is the first frame the faculty was sure of, and it may be up to about 110 ms late. Rhythm judgements should leave `frame`-timed notes out or allow them that margin.

Two more figures bound the wire, not the notes: a listen is 1 to 60 seconds (`max_s`), and a reply of more than 8,000 frames is refused as `unsupported`, never truncated (about 68 kHz is the lowest rate that can reach it in 60 s).

## How to read a result

Every result of `listen_to_sound` carries `status`, `hearing` and `input_read`.

- **`hearing`** is `"on"` or `"muted"`: the state of her hearing when the result was built.
- **`input_read`** is true when the worker opened the input during this call, whatever the outcome. It is false whenever nothing was read: a mute, a busy refusal, or a worker that did not start.

| `status` | `reason` | Meaning |
|---|---|---|
| `heard` | none | At least one note. The result has `listen_id`, `input` (the profile's label), `window`, `phrases`, `measured_with` (engine, `engine_version`, method, `a4_hz`, `hop_s`), the pinned `bandwidth` sentence and `truncated`. |
| `nothing_heard` | `no_sound` | The input was read, and no qualifying pitched note was found in the window: no run of stable frames (voiced, at or above the gate) lasted long enough to be a note. Loud but unvoiced sound gives this too. |
| `not_listened` | `muted` | The Captain has muted hearing. Nothing was read. Never `nothing_heard`: a mute that looked like silence would tell her the Captain had not played. |
| `not_listened` | `muted_while_listening` | The Captain muted hearing during the listen. What was captured was discarded and no number reaches the result. |
| `not_listened` | `busy` | Her instrument is playing, or another listen is running. |
| `not_listened` | `not_enabled`, `not_in_conversation` | Hearing is not enabled for her (reported with `hearing: "muted"`), or the call is outside a conversation with the Captain. |
| `not_listened` | `host_unavailable` | The worker is not installed or did not start. The Captain can run `scripts/hearing_smoke.py --devices` to check it. |
| `not_listened` | `device_unavailable`, `device_busy`, `device_lost` | The input was not found (or has no such channel), another program is holding it, or it stopped during the listen (the partial capture is discarded). |
| `not_listened` | `analysis_failed`, `timeout`, `shutdown` | The worker failed, the listen exceeded its limit, or the vessel is stopping. `input_read` says whether the input had been opened. |
| `not_listened` | `bad_parameters` | She passed a parameter the tool does not declare (it accepts `max_seconds` and `until`). Checked before anything else, whether or not hearing is enabled for her; nothing is listened to and `input_read` is false. The `message` is the shared helper's refusal followed by the pinned `Hearing is on. Nothing was listened to.` or `Hearing is muted. Nothing was listened to.`, and `hearing` is her state at that moment. |

For the faults (`shutdown`, `timeout`, `host_unavailable`, `device_unavailable`, `device_busy`, `device_lost`, `analysis_failed`) the tool result's `error` is `"<reason>: <message>"`, because the agent sees `error` alone when it is set. `bad_parameters` is the one other reason that sets it: `error` is `"bad_parameters: <message>"` with the same message the output carries. Every remaining reason leaves `error` unset and the agent reads the output. The refusal and its two pinned sentences are held by `test_undeclared_parameters_are_refused_before_anything_else` and `test_the_agent_is_shown_the_state_with_an_undeclared_parameter_refusal` (`tests/test_ad1378_s1_hearing_tool.py`). Inside a lesson (see [lessons](lessons.md)) a `not_listened` result can also carry one of the lesson service's reasons, `lesson_elsewhere`, `hearing_muted`, `busy`, `out_of_turn` or `lesson_not_saved`, with its sentence in `message` and `input_read` false, and a result in a lesson can carry a `lesson` block.

**`truncated`** is true when the result holds only the first 8 phrases and 256 notes in all; the rest were left out.

**What the numbers are not.** Not tone, not vibrato, not chords, not speech. A pitch and a level are measured from one channel; a missing note may be a note under the gate, and an extra one may be sound that leaked into the pickup. She is told to say that she measured the pitch and timing, never that she heard the tone.

## The privacy model

- **On by default, once enabled.** For an allowlisted crew member with `hearing.enabled` true, hearing is on until the Captain mutes it. The input is opened only while a listen is running: when she calls the tool, for one phrase, and at no other time.
- **The Captain's persistent mute.** He mutes and unmutes each crew member's hearing in the HXI (the hearing block, `ui/src/components/perception/HearingStatus.tsx` with `HearingMuteButton.tsx` and `ui/src/store/useHearingStore.ts`, shipped on main with #1987; it is hidden when the vessel has no hearing route or hearing is not enabled, `hidden_on_404_from_a_vessel_without_hearing` and `hidden_on_503_hearing_unavailable` in `HearingStatus.test.tsx`), which calls `POST /api/hearing/{agent_id}/mute` and `/unmute` under the crew-scope check, as the camera binding is. The mute is stored as `PerceptionProfile.hearing_muted` in `crew_profiles.db`, so it holds across a restart and a reset until he unmutes it. It fails closed: a missing key or an exact `false` reads as on, and exactly `true` or any other present value reads as muted. A mute **kills a listen in flight and discards what it captured**, at any point until the result is built. If the mute cannot be written, the agent stays muted until restart and the route answers 503 (`mute_not_durable`); an unmute that cannot be written leaves her muted (`mute_store_write_failed`).
- **What she is told.** On every run the offered `listen_to_sound` definition carries a service-written sentence saying whether hearing is on or muted, and **every result states** `hearing` and `input_read`. A mute after the offer shows in the next result. Nothing scores her on any of it.
- **The indicator.** `HearingControl` emits `hearing_mute_changed` and `hearing_listening_changed`; `listening` is true from the moment the worker's stream is open until it is closed (before analysis), or until the process ends. `GET /api/hearing/state` returns the same fields, so a snapshot and the live events agree. `HearingStatus` shows them as the Captain's controls, and `useHearingStore` reconciles the live events with that read (`listening_indicator_on_and_off_from_event`, `listening_indicator_from_get_on_load` in `HearingStatus.test.tsx`; `load_overtaken_by_event_keeps_event_state_and_rereads` in `ui/src/store/__tests__/useHearingStore.test.ts`). Windows' own microphone-in-use icon may or may not appear for a line input, and is not relied on.
- **No audio is stored outside a lesson.** Outside a lesson the capture buffer is the worker's own memory, bounded by the window and freed when the process exits; the wire carries no samples. No take record, no file, no episode of audio. Inside a lesson the Captain started, the worker also writes the capture to a file, and committed recordings stay until the Captain deletes them (see [Recording](#recording)). The only other audio file hearing can write is `hearing_smoke.py --capture-clip`, run by the Captain himself, to the gitignored `tools/hearing/clips/`, and the vessel never reads it.
- **The tool writes nothing.** No thread message, no Ship's Records entry, no file. The tool trace keeps the call and its numbers. Inside a lesson it still writes none of these itself: it passes the lesson's recording path to the worker, which writes the file, and the lesson service writes the lesson's records (see [Recording](#recording)).
- **The operator's `--listen` command bypasses the mute, and says so.** `scripts/hearing_smoke.py --listen` runs one listen through `HearingListener`, as the tool would, but without the vessel, so it never consults the Captain's mute: the person at the keyboard is the operator, and the mute governs the vessel's agents, not this command. It prints that before it listens.

### Recording

A lesson is the one place hearing records (see [lessons](lessons.md)). When the Captain has started a lesson, the lesson service reserves a path for each of her listens in it, and `listen_to_sound` passes the path to the listener as `record_to`. Outside a lesson it never passes one. After the analysis has succeeded, and before it sends its reply, the worker writes the captured channel there as a mono 24-bit WAV (to `<path>.part`, then a rename). On a successful write the reply carries the path and four integers, never samples. A failed write is reported in the reply's `recording` as `{"error": "write_failed", "detail": ...}` and does not fail the listen.

- **What is kept.** The service commits the file, and writes its sidecar, only when the listen heard at least one note and the Captain's mute still reads unmuted when the result is settled. A listen that failed, heard nothing, was muted, or belonged to a lesson that had ended keeps nothing: the file is discarded; boot recovery after a crash can also adopt a finished file whose beat did not complete.
- **Where.** `<data dir>/lesson-recordings/<lesson id>/<recording id>.wav` by default (`lessons.recordings_dir`), with a JSON sidecar beside it. No reset tier names that directory.
- **For how long, and who deletes.** Until the Captain deletes it, in the HXI, after a confirmation. No tool an agent has can. A removal leaves the sidecar's figures, and the lesson record says "removed by the Captain on" and the date.
- **Labelled.** A recording a beat commits is labelled "The Captain's violin"; one adopted after a crash has no label of its own and is listed as "A lesson recording (its beat did not complete)".

The mute rules above hold unchanged: while hearing is muted the input is not opened, a mute during a listen kills it and the capture is discarded, and nothing in a lesson unmutes it.

## The speech path: what is enforced, what is tested, what is only documented

Hearing and speech share a room but not a device. ProbOS enforces its own half; it cannot enforce which device the browser's speech path opens.

| # | Guarantee | Enforced by | Tested | Only documented |
|---|---|---|---|---|
| S-1 | The Captain's speech reaches her as speech while he plays | Hearing never touches the speech path or the DM route; the listen runs on the tool's own executor | `test_captains_speech_reaches_ezri_as_speech_while_he_plays` (`tests/test_ad1378_s1_e2e.py`) | |
| S-2 | The instrument never appears in the transcript | The faculty writes no thread and imports neither `probos.voice` nor `probos.routers` (`test_hearing_faculty_imports_no_expressive_skill_voice_router_or_cognitive`, an AST test); the tool writes no message; in the browser the speech-mic guard refuses to arm speech capture when the opened track's label is the hearing input's device name, and the transcript filter drops a transcript that is only tags and symbols (both below) | `test_violin_never_appears_in_the_transcript` (the thread holds only the Captain's message after a listen), `test_writes_nothing`, the boundary test; in the UI, `refuses_label_equal_to_input_device` and `refuses_label_equal_even_when_muted` (`ui/src/audio/__tests__/speechMicGuard.test.ts`) and `keeps single-tag and symbol-only rules of BF-309 and BF-315` (`ui/src/audio/__tests__/transcriptFilter.test.ts`) | The guard compares the label with the profile's device name exactly, so a label the browser words differently is not matched as the hearing input; a profile that names a clip has no device name to match |
| S-3 | The quiet acoustic sound of an instrument reaching a nearby microphone is not transcribed | Only the browser's chain (echo cancellation, noise suppression, Silero VAD, Whisper and a marker filter). ProbOS cannot enforce it | The filter test pins the marker rules only (`transcriptFilter.test.ts`) | Whisper may write fluent words for music; the live check measures it |
| S-4 | An interface that shows the microphone and the instrument as one stereo device: speech takes the microphone channel alone | Not enforceable by ProbOS. The speech-mic guard refuses to arm speech capture on a device whose opened track reports two or more channels (`multichannel`) or has the hearing input's name (`hearing_input`), while hearing is enabled; a track that reports no channel count is not refused on channels | `refuses_two_channels`, `arms_label_differs_mono` and `applies_the_rules_in_order` (`speechMicGuard.test.ts`) | the guidance below |
| S-5 | Hearing never opens the speech microphone | The worker opens only the profile's named endpoint, by exact name among input devices | `test_device_lookup_exact_name_among_inputs_only` | `--devices` shows which endpoint the profile resolves to |
| S-6 | No audio samples leave the worker through the pipe, and outside a lesson it writes no audio file | The worker's reply is built from a fixed set of numeric fields with no sample array and at most 8,000 frames, and the line cap is 1 MiB; the decoder keeps only the known fields. In a lesson the worker writes a WAV at the path the request names (`record_to`), and the reply gains one field, `recording`: on a successful write that path and four integers (frames, sample rate, channels, bytes), with no samples, and on a failed write `{"error": "write_failed", "detail": ...}`. `listen_to_sound` passes `record_to` only inside a lesson | `test_reply_rounding_floor_and_caps` (`tests/test_ad1378_s1_worker.py`) pins the producer: the reply `build_reply` makes equals exactly the fields it lists, the frame cap and the line size. `test_unknown_reply_fields_never_reach_the_result` and `test_reply_carries_no_samples` (`tests/test_ad1378_s1_protocol.py`) pin the consumer: the decoded result has only the known fields, which include `recording` (a path and four integers), and sample arrays added to a reply are dropped. `test_the_hooks_pass_record_to_in_the_form_each_stand_in_takes_and_only_inside_a_lesson` (`tests/test_ad1378_s2_tool_hooks.py`) pins that the tool passes `record_to` only inside a lesson, and `test_a_listen_without_record_to_sends_s1s_request_and_gets_s1s_reply` (`tests/test_ad1378_s2_wire_hearing.py`) that without it the request and the reply are S1's own | |
| S-7 | While muted, the instrument input is never opened | `HearingControl.begin_listen` refuses while muted, before the listener is called; a mute kills a listen in flight | `test_refuses_while_muted_and_reads_nothing`, `test_mute_kills_listen_in_flight_and_ends_it_once`, `test_muting_mid_listen_kills_discards_and_tells_her` and `test_e2e_mute_route_then_offer_says_muted_and_nothing_spawns` (`tests/test_ad1378_s1_e2e.py`) | |

The speech-microphone guarantees do not depend on the mute: the speech path is the browser's whether hearing is on or muted.

### The speech-mic guard in the HXI

The guard shipped on main with the HXI lane's S1-H, #1987: `ui/src/audio/speechMicGuard.ts`, which `App.tsx` and `CompactApp.tsx` pass to `startVoiceActivity`. After the browser opens the microphone it reads the opened track's label and `getSettings().channelCount` and the hearing state from `useHearingStore`, and applies these rules in order (`applies_the_rules_in_order`):

- Hearing not enabled (the state read answers 404 or 503 `hearing_unavailable`): speech capture is armed (`arms_when_hearing_unavailable`, `arms_when_the_vessel_has_no_hearing_route`).
- No hearing state has been read yet, and the first read fails or does not answer within `GUARD_LOAD_TIMEOUT_MS` (3 s): refused as `unchecked` (`unchecked_when_get_fails`, `unchecked_on_3s_timeout`). This applies to the first check only, while the store holds no state the vessel reported. A read that fails after the store has cached a state keeps that state, and the guard applies the rules to it.
- Hearing enabled, muted or not, and the label equals the profile's device name exactly: refused as `hearing_input` (`refuses_label_equal_to_input_device`, `refuses_label_equal_even_when_muted`).
- Otherwise, a track that reports two or more channels: refused as `multichannel` (`refuses_two_channels`). A track that reports no channel count, or one channel, is armed (`arms_label_differs_mono`).

A refusal releases the microphone and leaves the loop unarmed; `HearingStatus` shows the pinned refusal text as an alert (`a_refusal_is_an_alert_with_the_pinned_text` in `HearingStatus.test.tsx`). `hearingLink.ts` re-checks an armed path when the hearing status or input changes and the new status is `ready` (the vessel answered with a state that passed validation), and stops it if that answer now refuses it (`recheck_after_load_stops_voice_activity`). A failed read is no answer: the store keeps the state it already holds, marked stale, `hearingLink.ts` re-checks nothing, and an armed path stays armed (`recheck_ignores_a_failed_load`). The guard is therefore not a live check: it refuses on a hearing state that could never be read, but it does not stop a path that is already armed because a later read failed. The transcript filter, `ui/src/audio/transcriptFilter.ts`, drops a Whisper transcript with no letter or digit once its tags are stripped, so repeated markers such as `[Music] [Music]` are dropped before any consumer sees them.

### Where the hearing block shows

- **The full HXI** shows it over the page, in the camera's corner.
- **Compact** (the tray window, or `#compact` in a browser) shows it as a strip between the title bar and the chat (BF-1133, `CompactApp.hearing.test.tsx`). The rows, the Mute and Unmute buttons, the listening indicator, the notices and the speech line are the same. It takes its height from the chat, so the chat moves down when it appears. It has no scroll box, because an indicator that is scrolled away is hidden.
- **The mobile shell** shows no hearing block. It also does not start the always-on speech loop: `startVoiceActivity` is called from `App.tsx` and `CompactApp.tsx` only.

In both places the switch "Show speech mic status" (Bridge, Environment; kept per browser) hides only the normal line `Speech mic: ...`. A refusal still shows.

### Two limits of the browser's own speech functions

**The guard does not see the browser's speech recognizer.** `ui/src/audio/speechInput.ts` uses the browser's `SpeechRecognition`, which opens its own microphone. The page gives it no device and is told of none, so the guard refuses nothing there, also while hearing is enabled. Three things use it: the wake word, the microphone button of the command bar, and press-to-talk in a chat when it uses the browser's recognizer. If the browser's default microphone is the instrument's input, the recognizer can transcribe the instrument. ProbOS does not refuse it: without knowing the device, the only possible refusal is "whenever hearing is enabled", and that would take the wake word and press-to-talk from the Captain while he plays (S-1). **Set the browser's default microphone to the speech microphone.**

**The browser's own voice can overlap the start of a listen.** While she listens, new spoken replies wait (`ui/src/audio/speechHold.ts`). For the browser's voice that wait is applied before `speechSynthesis.speak()`. Between that call and the first sound there is no hold, so a listen that begins in that moment can overlap the first sound. `cancel()` would drop the reply, and whether `pause()` holds an utterance that has not started was not verified. The vessel's own voices do not have this gap.

### If your interface shows the microphone and the instrument as one stereo device

The speech path opens the microphone as the browser gives it, and the faculty's worker opens **every input channel the endpoint has** and keeps only the profile's channel, never a mix. An interface that presents the speech microphone and the instrument as the two channels of one Windows device is therefore not supported: the browser's capture of it is not guaranteed to take the microphone channel alone (Chrome's echo cancellation appears to downmix a stereo capture to mono; this was read from older sources and is not confirmed for current Chrome), and the HXI guard refuses to arm speech capture on a device whose opened track reports two or more channels (`multichannel`, above). Route the microphone to **its own Windows input device** (a separate mono endpoint or a separate interface), name the instrument's endpoint and channel in `hearing.json`, and keep the speech microphone on the other. The supported setup is separate devices.

## Turning it on

The tool needs the worker installed, `hearing` enabled with a named role, and the conversational agentic path:

```yaml
hearing:
  enabled: true
  crew_allowlist: [counselor]
dm_agentic:
  enabled: true
```

The other `hearing` settings keep their defaults: `python_path: tools/hearing/venv/Scripts/python`, `profile_path: tools/hearing/hearing.json`, `max_listen_seconds: 30` (1 to 60). Relative paths anchor to the ProbOS install root, not the working directory. The mute is runtime state in the crew profile, not a config field.

## Operator steps, in short

1. Run `scripts/hearing-fetch.ps1`. It makes `tools/hearing/venv`, writes `tools/hearing/pins.txt` and `tools/hearing/hearing.example.json`, and never writes your `hearing.json`.
2. Copy the example to `tools/hearing/hearing.json` and name your capture device, host API, channel, pitch range and gate (`hearing_worker.py --level` measures the input's noise floor to suggest a gate).
3. Check it with `scripts/hearing_smoke.py --devices` (which endpoint the profile resolves to) before anyone listens.
4. Enable `hearing` as above and restart the vessel.

Every `hearing` setting and the profile's keys are documented with their bounds in the contract (section 6) and the configuration reference.
