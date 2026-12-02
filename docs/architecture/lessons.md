# Lessons: what a lesson measures, keeps and lets the Captain delete (AD-1378 S2)

## Plain summary

The Captain can start a lesson for a crew member in the HXI. He chooses a short phrase, for example "Twinkle, phrase 1", and starts the lesson. A lesson is a series of rounds of four beats: he plays the phrase on his instrument and she listens; she plays the whole phrase back on her synthesizer; he plays the correction and she listens; she tries again. Each beat is one use of one of her two tools, `listen_to_sound` and `play_synth_phrase`. The crew member (Ezri, in the examples) makes those calls herself. The lesson service takes no turn for either of them: it binds each call to its beat, refuses one that is out of turn, measures the beat and writes it down.

**What is measured.** Each answer of hers is compared with the phrase he played: which of her notes were wrong, which of his notes she missed, which notes she added, and how far her starts were from his in time. Her synthesizer plays exact pitches, so these figures say how closely she reproduced what she heard. They say nothing about tone, vibrato or musicality.

**What is kept.** The lesson record, a take record for each phrase she plays, and an audio file (a WAV) for each beat that was recorded: his violin as the input heard it, and her phrase as her synthesizer rendered it. The audio files stay until the Captain deletes them. Only he can delete one, in the HXI, after a confirmation, and no tool a crew member has can. Deleting removes the audio only: the lesson record and each recording's metadata have no expiry and no deletion route. A deleted recording leaves its figures behind, with the words "removed by the Captain on" and the date.

**When audio is recorded.** Only inside a lesson the Captain started. No beat begins while he has muted her hearing, and when a beat completes its audio is committed only if hearing reads unmuted then; boot recovery after a crash can also adopt a finished file whose beat did not complete (see **After a crash**). A mute pauses the lesson; it does not end it. The lesson service never unmutes hearing.

It is off by default (`lessons.enabled: false`), and a lesson can be started only for a crew member whose role is on the `lessons`, `music` and `hearing` allowlists. The design and its decisions are in the build contract, [`prompts/ad-1378-s2-the-lesson-loop.md`](https://github.com/seangalliher/ProbOS/blob/main/prompts/ad-1378-s2-the-lesson-loop.md). The faculties underneath are described in [expressive output](expressive-output.md) (her phrases) and [hearing](hearing.md) (his instrument).

## Architecture

| Piece | Module | What it does |
|---|---|---|
| The state machine | `probos.skills.violin.lesson_state` (`LessonMachine`) | Holds the order of the beats and the sentence for each state. Pure: it reads no clock, no mute and no file, and imports only the standard library. |
| The pure helpers | `probos.skills.violin.lesson_record`, `progress` and `lesson_beats` | Render and read a lesson record (a recording is referred to by ids and figures, never a path); turn an answer into figures and compare one crew's lessons on one phrase; make the block a beat becomes. Pure functions. |
| The service | `probos.skills.violin.lesson` (`LessonService`) | Starts, ends and advances the one open lesson; binds her tool calls to beats; measures; writes `lesson.json` and the Ship's Records entry; removes recordings at the Captain's word; settles lessons a restart left open. |
| The two tool hooks | `probos.tools.hearing_tool` (`listen_to_sound`) and `probos.tools.synth_phrase_tool` (`play_synth_phrase`), with `probos.tools.lesson_hook` and `probos.tools.lesson_port` | Each tool asks the service for a beat, holds the audio floor, passes the recording's path to its worker and gives the ticket back. |
| The workers | `scripts/hearing_worker.py` (his violin) and `scripts/musichost_worker.py` (her phrase) | Each writes its WAV itself, at the path the vessel names. Audio never crosses the pipe. |
| The audio floor | `probos.audio.floor` (`AudioFloor`) | One lock over her phrases, the captures and the HXI's speech playback. Standard library only. |
| The recording store | `probos.audio.recordings` (`FilesystemRecordingStore`) | Reserves, commits and discards recordings; lists, serves and removes them; reads and writes each `lesson.json`; reconciles at boot. Standard library only. |
| The Captain's routes | `probos.routers.lessons` (`/api/lessons`) and `probos.routers.audio` (`/api/audio`) | The routes in [The Captain's controls](#the-captains-controls). |
| The HXI | `ui/src/components/profile/ProfileLessonsTab.tsx` and `ui/src/components/profile/lessons/`; the speech signal in `ui/src/audio/ttsPlaybackSignal.ts` and `ui/src/audio/speechHold.ts` | The Lessons tab of a crew member's profile, and the two things the HXI does about her speech. |
| The wiring and the config | `_wire_audio_floor` and `_wire_lessons` in `probos.startup.finalize`; `LessonsConfig` in `probos.config_models.experience` | Built once at boot. |

**Where the data lives.**

- **The recordings directory**, `<data dir>/lesson-recordings` by default (`lessons.recordings_dir`). One directory per lesson, named by the lesson's id (`lesson-<UTC stamp>-<8 hex>`), holding `lesson.json` and, for each recording, `<recording id>.wav` and `<recording id>.json` (the sidecar, format `probos.audio.recording` v1). A recording id is `rec-<UTC stamp>-<8 hex>`.
- **Ship's Records**: one entry for each lesson, published through the creative output writer with the medium `music` and the skill `violin_by_ear`, under the slug `music-lesson-<UTC stamp>-<8 hex>`. Every change of the lesson rewrites the same entry.
- **Take records**: S0's, one for each phrase she plays, with the fields a lesson fills in (see [The records](#the-records)).
- **Events**: `lesson_changed` and `lesson_recordings_removed`. The service is the only emitter; the routes emit nothing. The payloads hold ids, labels, states and times, never audio and never a path.

## The loop

### One round

A round is four beats. The beat names are the ones the records use.

| Beat | Who | Tool | What it is |
|---|---|---|---|
| `phrase` | the Captain plays, she listens | `listen_to_sound` | The phrase. |
| `attempt` | she plays | `play_synth_phrase` | Her answer to the whole phrase, measured against what she heard. |
| `model` | the Captain plays the correction, she listens | `listen_to_sound` | The correction. Her listen result carries the comparison of her attempt with it. |
| `retry` | she plays | `play_synth_phrase` | Her second answer, measured against the correction. |

Before round 1 there can be a retention check (below), a fifth beat named `retention`, which belongs to no round (the records call it round 0).

### The states

The machine has six states. In each open state, only some calls are the next beat; any other call that reaches the machine's turn check is refused with the code `out_of_turn` and the state's sentence, and nothing is reserved or recorded for it (the refusals that come before that check are named under **Another conversation, another agent**). The sentences are pinned in `lesson_state.NEXT_SENTENCES` (`test_next_sentences_pinned`).

| State | Her next call | When it completes | The sentence she is given (`lesson.next`) |
|---|---|---|---|
| `retention_check` | `play_synth_phrase`: the retention beat | Measured against the previous lesson's last model she heard (else its last phrase). Next state `awaiting_phrase`, round 1. | "First play '<label>' from memory, as you learned it last time (the retention check). The Captain can skip it." |
| `awaiting_phrase` | `listen_to_sound`: the phrase beat | A listen that heard at least one note is the beat. Next state `awaiting_attempt`. | "It's the Captain's turn to play the phrase. Listen first." |
| `awaiting_attempt` | `play_synth_phrase`: the attempt beat | Measured against the phrase she heard. Next state `awaiting_model`. | "The Captain has played the phrase. Now play the whole phrase back, as you heard it." |
| `awaiting_model` | `listen_to_sound`: the model beat | The comparison of her attempt with the model goes into her listen result. Next state `awaiting_retry`. | "The Captain plays the correction next. Listen first." |
| `awaiting_retry` | `play_synth_phrase`: the retry beat | Measured against the model. The round is complete. Next state `awaiting_phrase`, next round. | "The Captain has played the correction. Now play the whole phrase again, with his correction." |
| `closed` | none | A call that begins after the close is not part of any lesson. A listen that was already running when the Captain ended the lesson is not kept. | "This lesson has ended, so nothing more is recorded in it." |

`<label>` is the phrase label in single quotes; a lesson with no label says "the phrase".

**When he repeats himself.** A `listen_to_sound` in `awaiting_attempt` or `awaiting_retry` is the Captain playing the phrase or the correction again. The new capture replaces the beat; the earlier one is kept in the beat's `earlier` list, `repeats` counts them, and the earlier recording stays in the store (`test_he_repeats_the_phrase_and_each_earlier_capture_is_kept_in_one_flat_earlier_list`). The state does not change.

**When a call fails.** A listen that fails or hears nothing, and a play that fails, take no beat and do not advance the state; a pending End or expiry can still close the lesson. When the call holds a ticket that is still the lesson's when the call completes, the machine appends `{at, beat, status, reason, recording}` to the round's `events` once the move is saved (the retention check's go to `retention.events`), and the tool answers as it did before lessons, with the `lesson` block added; a call refused before it holds a ticket appends nothing, and neither does one that completes after its lesson has ended (the Captain's End, or an expiry). Where a failure sets the result's `error`, the agent sees the error alone, and the block stays in the result's `output`.

**Another conversation, another agent.** A lesson is bound to one agent and one conversation (a thread). A call from her in another conversation is refused with `lesson_elsewhere`. A second beat while one is under way is refused with `busy`. Another agent's call is not recorded, and the audio floor still applies to it; but it passes through the lesson's step, where it can close an expired lesson or record a first pause, and it is refused with `lesson_not_saved` if that cannot be saved. After the tools' own checks (S0's and S1's), a call refused for more than one reason gets the first of these: another conversation, then the mute, then a beat under way, then out of turn.

### The retention check

When this crew has an earlier lesson on the same phrase and the Captain leaves "Check retention first" on, the lesson opens in `retention_check`. She plays the phrase from memory, given only its label, and the play is measured against the last model she heard in the previous lesson, or its last phrase when no model was heard. The retention block of the record is `null` when the Captain turned the check off, `skipped` when he skipped it, and `not_applicable` with a reason when there was nothing to check. Two labels are the same phrase when their keys are the same: the label with its accents and other marks removed (NFKD) and case-folded, with its runs of letters and digits joined by `-` (so "Twinkle, phrase 1" and "twinkle phrase 1" are one phrase, and "AB" and "A-B" are two).

### The Captain's words as the verdict

The round's verdict is what the Captain says about her retry. S0's mechanism reads his next messages in the conversation from the thread store and copies up to three of them into the retry's take record, each cut at 2,000 characters and marked when it is cut, when her next take is requested in that conversation. The lesson record's `verdict` holds the take's id and a status, `pending`, `bound` or `none`, and no words; the words are in the take record. The status is refreshed from the take's own record whenever the lesson record is rewritten. A verdict that is still pending when a restart closes the lesson becomes `none`, because S0 keeps pending takes in memory only.

### The Captain's controls during a lesson

All three are allowed while the lesson is paused.

- **Next round** closes the open round early (`completed: false`, `closed_by: "captain"`) and opens the next, with the state `awaiting_phrase`. During the retention check it moves on without the check.
- **Skip retention check** marks the retention block `skipped` and moves to `awaiting_phrase`. With no check to skip it is refused with `not_allowed_now`.
- **End lesson** closes the lesson (`ended_by: "captain"`) and its open round (`closed_by: "lesson_end"`).

While she is listening or playing, Next round and Skip are refused with `beat_in_progress`. End during a listen closes the lesson at once, and the listen's recording is then not kept. End during a play is held back until the play completes; the lesson stays open and the answer is the lesson as it stands.

### While hearing is muted

A mute pauses the lesson. The pause is not a state: the service reads the mute from the hearing control (it never keeps a copy and never changes it), so the state, the round and the beat stay as they were.

- In the lesson's conversation a `play_synth_phrase` call is refused with `hearing_muted` and "The Captain has muted hearing, so the lesson is paused: nothing is listened to or recorded until he unmutes it. The lesson resumes where it stopped." No file is reserved.
- A `listen_to_sound` call that S1's own mute check refuses gets S1's `not_listened` / `muted` answer, as it does without a lesson; when her lesson is open in that conversation, the result also carries a `lesson` block from a fresh reading of the mute: it says the lesson is paused or, if he has unmuted since, gives the next sentence. A mute that the lesson service sees first, when the beat begins, is refused with `hearing_muted` instead, with the same keys and no `lesson` block. The listener is not called in either case.
- A mute during a listen kills the listen and the capture is discarded. The beat is not taken, the round's `events` gains an entry with the status `muted_while_listening` (on the conditions under **When a call fails**), and, while the lesson is still open, the same beat can be retried after he unmutes it. A mute during a play does not stop it: the recording is discarded if hearing reads muted when the play completes, and may be kept if it reads unmuted again by then.
- The record's `pauses` holds one entry, `{seen_at, beat, seen_by}`, for the first time a call saw each mute. An unmute that a call saw makes the next mute a new entry. The exact times of a mute are in S1's `hearing_mute_changed` events.
- **Start is refused while she is muted**: the route answers 409 `hearing_muted` with "Hearing is muted for <callsign>. Unmute it in the HXI to start a lesson; the lesson service never unmutes it." (`test_start_refused_while_muted_and_never_unmutes`). Nothing is written for that start, and when the mute is already on at the first check nothing is read either.
- The Captain's controls and the idle and maximum limits keep working while paused.

### How a lesson ends

| `ended_by` | When |
|---|---|
| `captain` | He pressed End lesson. |
| `expired` | The idle or the maximum limit ran out. |
| `restart` | The vessel stopped with the lesson open, and the next boot closed it. |

- **Idle.** `lessons.idle_minutes` (default 20) after the last beat began or completed, a failed completion included. The start counts as the first beat, and the Captain's controls are not activity.
- **Maximum.** `lessons.max_minutes` (default 90) after the start.
- Neither limit runs on a timer. Each is checked when the lesson is next touched: a tool call, a route call or a status read. An expired lesson closes at the moment it ran out, so its `ended_at` is that moment and not the time of the check (a play that is let finish is the exception, below).
- A play that began no more than `idle_minutes` ago is let finish, and the lesson closes when it completes, so its `ended_at` is that completion's time. A listen is left to end on its own and the lesson closes at once. A beat that began more than `idle_minutes` ago is treated as abandoned and ignored.
- Nothing is written at shutdown. The next boot's reconcile closes any lesson record still `open` as `restart`; its `ended_at` stays null, because no time is made up.

## What is measured and what is not

**What a beat is compared with.** Each answer is compared with the phrase it answers: the attempt with the phrase she heard, the retry with the model, and the retention play with the previous lesson's last model (else its last phrase). The comparison is S1's, `probos.audio.hearing.compare`. It first shifts her phrase so that its first onset sits on his first onset, then aligns her notes with his in order, so each note matches at most one note on the other side, and only within 0.25 s of his onset (`ONSET_WINDOW_S`) after that shift; the onset errors it reports are measured after the shift. The notes of his that have no partner are `missed` and the notes of hers that have none are `extra`; the rest are `matched`. It compares the note events she chose, not the audio her synthesizer made.

**The figures of one answer** (`progress.lesson_stats`; the same object goes into the lesson record and the take record, as the `measured` block's `stats`):

| Figure | Meaning |
|---|---|
| `wrong_notes` | Matched notes whose pitch is not the pitch he played. |
| `missed`, `extra` | Notes of his with no partner, and notes of hers with no partner. |
| `note_errors` | `wrong_notes + missed + extra`. This is the headline measure. |
| `note_accuracy` | `(n_model - wrong_notes - missed) / n_model`. |
| `median_abs_onset_ms`, `max_abs_onset_ms` | The median and the largest absolute onset error, as S1's comparison summarises them. |
| `tempo_ratio` | The span from her first to her last matched onset, over his. |
| `median_abs_ioi_error_pct` | A rhythm figure that ignores a steady change of tempo: each phrase's gaps between successive matched onsets are divided by that phrase's own mean gap, and the median absolute difference is given in percent. |
| `median_abs_cents_incl_captain_intonation` | S1's median cents figure. Its name says what it includes. |

With no notes in the model every figure is null. A `measured` block also says what it was measured against and carries the note: "Her notes are exact pitches. A cents figure on a right note is the Captain's intonation, not her error." A cents figure never makes a note wrong.

**Progress across lessons** (`progress.progress`, per agent, per phrase, per crew timeline). One row for each lesson, oldest first: the local date, the `first_attempt` figures, the `retention` figures, `rounds_completed`, `clean_retries` (retries with no note errors) and `stasis_before`. The `direction` of three series is given as one word, `note_errors`, `median_abs_onset_ms` and `retention_note_errors`:

- `fell` or `rose`: the last value is lower or higher than the first.
- `unchanged`: equal, or for onsets within `ONSET_SAME_MS` (25 ms, S1's onset error on a re-bowed attack).
- `insufficient`: fewer than two values.

The word compares the first value of the series with the last. It is not a fit and not a trend, and the answer says so in a sentence that is pinned in `progress.CAVEAT` (`test_caveat_pinned`): "Each row is one lesson. With three lessons this is a direction, not a trend; the figures are as measured, not adjusted." Nothing is stored: progress is computed from the lesson records each time it is asked for.

**Why the figures are first-attempt figures.** A lesson's progress figure is its round 1 attempt (`test_progress_uses_first_attempt`): her answer before any correction, though he may have played the phrase more than once first. Later attempts may follow a correction, and retries follow the model. Both stay in the record, and retries are counted in `clean_retries`, but neither makes the direction words. The retention check is the second series, from the second lesson on.

**What the numbers do not mean.** They are counts of notes and timings. They do not measure tone, vibrato, dynamics or musicality, and a right note's cents figure is his intonation, not hers. Three lessons give a direction, not a trend. A figure is not adjusted for anything, including a stasis between lessons (`stasis_before` says that one lies between).

**Honest labels.** The labels never call her synthesizer a violin (`test_labels_pinned` pins the label constants and the HXI's fixture). The recordings a beat commits carry the label "The Captain's violin" or "<callsign>, playing a synthesizer voice"; one adopted after a crash has no label of its own and is listed as "A lesson recording (its beat did not complete)"; the lesson's heading, in the Ship's Records entry and in the HXI, is "<callsign>, playing a synthesizer voice: lesson <date>, <phrase label>".

## The records

**`lesson.json`** is the lesson's record and its authority. It is written to `<recordings directory>/<lesson id>/lesson.json` (a temporary file, a sync, then a rename) before the Ship's Records entry is rewritten, so the history survives whatever happens to the entry. It holds the format `probos.music.lesson` v1; the lesson, agent and conversation ids, the callsign and the agent type; `phrase_key` and `phrase_label`; `started_at`, `ended_at`, `status`, `ended_by` and `state`; `timeline_id`; `pauses`; `tts_signal`; `start_check`; `retention`; `rounds`; and a `summary` (`rounds_completed`, `first_attempt` (the earliest round's measured attempt, not always round 1's), and `best_retry`: the retry with the fewest note errors, then the smallest median onset error). Each round holds its beats (what was heard or played, its measurement and its recording), its `events` and its `verdict`.

**A recording reference never holds the path of an audio file.** A recording enters a record only as a reference: its id, kind, seconds, sha256, status and removal fields. When the worker's write error is kept as the reason a recording was not kept, every path its four patterns recognise is replaced with `<path>` and the text is cut to 300 characters. A lesson record that cannot be read (not JSON, a wrong format or version, a required field missing) is left out of lists and progress, named in `unreadable`, and never changed.

**The Ship's Records entry** is rendered from the same state and published after `lesson.json`. It has the heading, a line that says it is a lesson record of the crew of a timeline, "a record, not a memory", a table of rounds and one fenced `json` block, which is the same object as `lesson.json` for a record the service wrote. If the entry cannot be published, `lesson.json` stays written and the entry stays as it was.

**The take record** is S0's. Inside a lesson its `round` is `{lesson_id, round, beat}` (the retention check is round 0, beat `retention`), its `session` is the lesson id, and its `measured` and `recording` hold the same blocks the lesson record holds. Outside a lesson those four fields are null.

**`timeline_id` and earlier crews.** Every lesson record carries `timeline_id`, the vessel's instance id when the lesson started, and so does every sidecar a normal commit writes (one adopted after a crash has no timeline, agent or label). An empty or missing id, or "unknown", is stored as null, with a WARNING, and the lesson is "crew not attributed". A lesson whose `timeline_id` differs from the current one, or is null, is an earlier crew's: the routes label it `earlier` or `not_attributed`, and the HXI lists it, among the newest 100 lessons the tab lists, under "Earlier crews' lessons (records, not her memories)". Progress and the retention check measure only the current timeline's lessons (the start check also reads earlier crews' records for its findings), and an earlier crew's lessons are never joined to this crew's series (`test_progress_never_mixes_timelines`).

**The start check** is computed before anything is opened. It reads the lesson records and the store and reports: records that could not be read; recordings a record names whose sidecar is missing, or whose audio file is missing without the Captain's removal, or whose byte count differs from the sidecar's; the previous lesson of this crew on the phrase and whether it has anything to measure retention against; how many earlier crews' lessons there are on the phrase; whether the vessel woke from a stasis (`stasis_s_at_boot` above zero) and the previous lesson began before this boot (`stasis_before`); and what the boot reconcile settled. It repairs nothing, adopts nothing and blocks nothing: the lesson starts, `start_check` in the record carries `ok` and `findings`, one log line says so (a WARNING when there is a finding), and the HXI shows the findings.

## Recordings and deletion

**What is kept.** For each beat that was recorded, one WAV (24-bit PCM) and its sidecar.

- His violin (`kind: captain_instrument`): the one channel the profile names, at the capture rate. The hearing worker writes it after the analysis has succeeded and before it sends its reply.
- Her phrase (`kind: agent_synth`): the stereo buffer the music host rendered, which includes the click, at the host's sample rate. A cancellation that comes late can leave a finished file, which the service then discards.
- The WAV holds the rendered buffer only. In WASAPI shared mode (the default of `host.example.json`) the browser's spoken voice can share the output with the phrase, and the WAV does not include it.

Each worker writes to `<path>.part` and renames it, so the named file is whole or absent. A failed write is reported as `{"error": "write_failed", "detail": ...}` and never fails the job. The `recording` of a reply, when it has one, is that object or, on a successful write, the path and four integers (frames, sample rate, channels, bytes), never samples (`test_both_workers_write_identical_pcm24` holds the two workers to one encoding). A music-host phrase cancelled after its file was written is answered `cancelled` with no `recording`, and the lesson service discards the file.

**When a file becomes a recording.** When the service commits it, which writes the sidecar. The service commits a file only when the beat counted, the mute still reads unmuted when the completion runs, and the worker reported a file at the reserved path. Otherwise it discards the file: a failed beat, a nothing-heard listen, a mute, and a lesson that had already ended keep nothing; boot recovery after a crash can also adopt a finished file whose beat did not complete (see **After a crash**). A beat that counted but whose file could not be kept stands, with a `not_kept` reference and the reason. The recording's commit comes before the lesson's write, so a failed write leaves the file and its sidecar kept, the beat not stored and the state unchanged. `recorded` in the `lesson` block of a result is true only when the file was committed.

**After a crash.** The next boot's reconcile adopts a WAV that has no sidecar and no marker as a kept recording whose beat did not complete, and removes partial files (`.wav.part`, `.json.tmp`, `.discard.tmp` and `lesson.json.tmp`). It reports a sidecar whose audio is missing with no removal by the Captain, and repairs nothing (`test_reconcile_adopts_orphans_and_removes_partials`).

**For how long.** Until the Captain deletes it. A recording is removed only at his word (`remove_by_captain`), and the reconcile never starts the removal of one (`test_reconcile_never_removes_a_committed_or_named_recording`), though it completes an unlink he asked for. The only files removed without his word are captures that were never committed and partial files.

**Who can delete.** Only the Captain, through `POST /api/lessons/recordings/delete`. The one call of `remove_by_captain` in the source tree is in `remove_recordings` in the lesson service's module, and the only callers of `remove_recordings` are the service's own facade and the route's `delete_recordings` handler, so no tool of any agent can reach it (`test_only_the_route_removes_recordings`). The route is a Captain order: a crew-scope token must be configured (403 `lesson_delete_requires_crew_scope_token` without one), and the body must say `confirmed: true`. The HXI asks first: "Delete N recording(s)? The audio is deleted. The lesson record keeps the figures and will say 'removed by the Captain on <date>'."

**What a removal does.** For each id, in order: the sidecar is tombstoned, then the WAV is unlinked (`test_tombstone_written_before_unlink`). If the system will not release the file, the outcome is `pending_unlink` and the next listing or reconcile retries it (`test_locked_file_is_pending_unlink_then_completed`). The removal is then announced as `lesson_recordings_removed`, in events of at most 25 ids, and after that the lesson record's references to it, and the take record's `recording` field, are marked `removed`, with `removed_note` "removed by the Captain on <local date>" and the figures untouched. The audio route answers 410 `recording_removed` to a request that sees the tombstone; a response already admitted is not revoked, and a removal that races a response can end in a 500. A removal is not transactional: it stops at a failure, earlier removals stand, and a retry completes the rest.

## The audio floor and speech playback

Her phrases, the captures and the HXI's speech playback share the Captain's headphones, so one floor covers them (`AudioFloor`). It is built whenever `music` or `hearing` is enabled, with lessons or not, and both tools hold it around the audio of a call.

- **One hold at a time.** `hold("play")` and `hold("capture")` claim the floor at once; a second hold anywhere is refused at once as `busy`. There is no queue.
- **Speech first.** The HXI posts when each spoken reply starts and stops. A hold waits while a speech lease is active, for at most `lessons.tts_wait_seconds` (default 20 s), and then goes ahead. The grant records what the wait found: `idle`, `lease_timed_out`, or `no_signal`. A speech start during a hold sets `tts_started_during` on the grant.
- **A lease** runs from a `start` until the matching `end`, or until `expected_s` plus 2 s (30 s when the length is not known, and never more than 90 s), so a lost `end` cannot hold the floor for long. A repeated `start` for the same utterance id renews the lease (`test_a_repeated_start_renews_the_lease`).
- **If the HXI never signals** (an old HXI, a closed tab), a hold proceeds at once and says `no_signal`; the floor never waits for a signal that has never come. The lesson record's `tts_signal` is `seen` or `none_seen` according to whether the HXI had posted a speech start since the vessel started, as read when the lesson started.
- **The HXI's side.** `ttsPlaybackSignal.ts` posts `{agent_id, utterance_id, state, expected_s}` to `/api/audio/tts-playback` for the start of each sentence of a reply and for the end of the reply; a failed post is dropped, and posting stops after a 404 or a 503 until the stream restarts or repairs. While any hearing capture is listening, lesson or not, `speechHold.ts` holds back the start of new utterances (they wait in the queue and are not dropped); a hold that is not released ends itself 65 s after its latest renewal, and an utterance that is already playing is not stopped.

**A vessel with lessons off** still gets the floor when `music` or `hearing` is on. Her phrases and his captures are refused as `busy` while the other holds the floor, and each waits for speech that the HXI has announced, for at most `lessons.tts_wait_seconds`, a key that applies to the floor even when `lessons.enabled` is false.

## What she is told

Her situation is stated by the service, not left to inference.

- **The offer notes.** While a lesson is open for her in the run's conversation, both `listen_to_sound` and `play_synth_phrase` carry, when they are offered at all, this sentence added to their descriptions (`LESSON_OPEN_NOTE`): "A lesson the Captain started is open in this conversation. During it, his instrument input that you listen to and the phrases you play are recorded, and the recordings are kept until the Captain deletes them; the lesson record keeps the measured figures." While the lesson is paused it is replaced by `LESSON_PAUSED_NOTE`, which says that the lesson is paused because he muted hearing and that nothing is listened to or recorded until he unmutes it. With no lesson open for her in the conversation, or one that has run out, there is no note.
- **The `lesson` block of a result.** A call that is bound to a beat, and a listen that is answered `muted` while her lesson is open, add a `lesson` block to the result: `next` (the sentence for the state the lesson is in, or the pause sentence), `records_audio` (always true), `recorded` (whether this call's file was committed), `recording_note` (always `LESSON_OPEN_NOTE`, the offer sentence above, in a paused block too) and, for a call that measures something, `measured`. A call the service refuses answers with the refusal's code and sentence.
- **The `hearing` and `input_read` fields** that every `listen_to_sound` result carries (see [hearing](hearing.md)).
- **An earlier crew's lessons.** When this crew has had no lesson on the phrase, an earlier crew has, and the lesson holds no beat yet, her first `lesson.next` is preceded by: "An earlier crew's <callsign> had N lessons on '<label>', the last on <date>. Those are records of an earlier crew, not your memories; this is your first lesson on it." If retention is requested it is then `not_applicable`; otherwise it stays null.
- **Nothing in a lesson unmutes her hearing.** The service reads the mute and has no way to change it. The mute is the Captain's, set with the HXI's mute control.

## Retention guards

What can remove lesson data, and what S2 does about it:

| Path | What it reaches | What keeps lessons out of it |
|---|---|---|
| Reset tier 1 (`--soft`) | `scheduled_tasks.db`, `events.db`, `checkpoints/` | It names no `lesson-` directory. |
| Reset tier 2 (the default) | The cognition and identity databases (including `skills.db`), `semantic/`, the ChromaDB UUID directories, the JSON and Python files of the knowledge store's subdirectories, and `ontology/instance_id` | It names no `lesson-` directory. |
| Reset tier 3 (`--full`) | `ward_room.db`, `workforce.db`, `ship-records/`, `scout_reports/` | It names no `lesson-` directory. The Ship's Records entries of lessons go with `ship-records/`; each `lesson.json` and the recordings stay. |
| `--clean-slate` | `procedures/` | It names no `lesson-` directory. |
| The attachment store's reaper and the browser-recording reaper | Their own roots, `attachments.attachments_dir` (default `data/attachments`) and the browser tool's `recording_dir` (default `data/browser-sessions`) | The recordings are written only under `<data dir>/<lessons.recordings_dir>`; with the default settings that is neither of those roots (`test_recordings_are_outside_every_reaper_root`). |

`lessons.recordings_dir` accepts one directory name in the `lesson-` namespace (`lesson-` followed by a lowercase letter or digit and then lowercase letters, digits, `-` and `_`, at most 64 characters), and `test_no_reset_target_is_in_the_lesson_namespace` pins that the reset's named targets are outside it. No reset tier names the recordings directory, and `test_no_reset_tier_touches_lesson_recordings` runs the real reset at all three tiers over two recordings directories and finds both unchanged. Once a reset has deleted the instance id and the vessel has a different one, lessons recorded before it are an earlier crew's (`test_lesson_history_survives_a_full_reset_as_culture` simulates a full reset and checks this).

The lesson service writes no notebook entry and no episode: `lesson.py`, `lesson_beats.py`, `lesson_record.py` and `lesson_state.py` mention neither (`test_lesson_writes_nothing_under_notebooks` checks the notebooks after a full round and an End). Lessons make no exemption for her memory; what happens to a conversation's own episodes is the memory system's rule.

## The Captain's controls

### The routes

Every route is under the crew-scope check (`require_crew_scope`).

| Method and path | What it does |
|---|---|
| `GET /api/lessons/status` | `enabled` (the service and the store are wired), `agents` (the crew members a lesson can start for: `agent_id`, `callsign`, `slot_id`, and `hearing` as `on` or `muted`), `timeline_id`, `lesson` (the open lesson's snapshot, with `paused`, `phrase_label`, `started_at` and `last_measured`, or null), `floor` (`held` and `signal_seen`) and `recordings_bytes` (the size of the WAV files). With lessons unavailable it still answers 200, with `enabled: false`. It is the one lessons route that does. |
| `POST /api/lessons/{agent_id}/start` | Starts a lesson for the agent (a slot id, a certificate UUID or a `did:probos` DID). Body `{thread_id, phrase_label, retention_check}`; `retention_check` defaults to true. Answers the snapshot plus `start_check`. |
| `POST /api/lessons/{lesson_id}/next-round`, `/skip-retention`, `/end` | The three controls. No body. Each answers the snapshot. |
| `GET /api/lessons?agent_id=&limit=` | The lessons that are written, newest first, at most 100 (the default). Each row has `lesson_id`, `agent_id`, `phrase_key`, `phrase_label`, `started_at`, `ended_at`, `status`, `timeline_id`, `crew` (`current`, `earlier` or `not_attributed`) and `rounds_completed`. Files that cannot be read are named in `unreadable`. |
| `GET /api/lessons/progress?agent_id=&phrase_key=&timeline=` | One agent's progress on one phrase. `timeline=current` (the default) answers one series; `all` answers `{phrase_key, series}`, one series for each timeline, never joined. |
| `GET /api/lessons/recordings?agent_id=&lesson_id=` | The recordings the lessons kept, grouped by lesson (a lesson with none has no group), removed ones included, with `status` `kept`, `removed` or `pending_unlink`. It lists the recordings of the newest 100 lessons, so the HXI shows no older one, though the API removes an older recording whose id is known. No path or file name is given. |
| `GET /api/lessons/recordings/{recording_id}/audio` | The WAV, as `audio/wav` with `Cache-Control: no-store`. 410 `recording_removed` when the request sees the tombstone; 404 `recording_not_found` for no such recording, an unreadable sidecar or no audio file. |
| `POST /api/lessons/recordings/delete` | The Captain's removal. Body `{recording_ids, confirmed}`: one to 50 ids, and `confirmed` as the JSON value `true`. Answers `{"results": {<id>: removed, already_removed, pending_unlink or not_found}}`, or 503 `recordings_remove_failed`, with no results, when a removal fails part-way. |
| `POST /api/audio/tts-playback` | The HXI's speech signal. Body `{agent_id, utterance_id, state, expected_s}`: `state` is `start` or `end`, `expected_s` is a number from 0 to 600 or null, and the four keys are all there is. Answers 204, or 503 `audio_floor_unavailable` while the vessel has no floor. |

### The order a request is refused in

Behind the crew-scope check a request is checked in this order: 503 `lessons_unavailable` (every lessons route but `status`) while the service or its store is not wired; then the resource or the token (for `start`, 404 `agent_not_found` or 422 `not_enabled_for_agent`; for the removal, 403 `lesson_delete_requires_crew_scope_token` while no crew-scope token is configured); then the schema of the body or the query; then the service. A body sent as JSON to a route that declares one is read and decoded by FastAPI before it solves the route's dependencies, the crew-scope check included: text that decodes but is not JSON is refused 422 (`json_invalid`, a list `detail`) and bytes it cannot decode are refused 400 (`There was an error parsing the body`), with or without the token. `start`, the removal and `/api/audio/tts-playback` declare a body; the three action routes declare none, so their crew-scope check comes first. On `/api/audio/tts-playback` the 503 comes before the schema.

**The refusals of the service** answer through one table of statuses (`test_every_refusal_code_has_a_status`): `lesson_in_progress`, `hearing_muted`, `not_allowed_now`, `beat_in_progress`, `lesson_elsewhere`, `busy` and `out_of_turn` are 409; `lesson_not_found` and `recording_not_found` are 404; `thread_not_with_agent`, `bad_label` and `bad_recording_ids` are 422; `recording_removed` is 410; `lesson_not_saved` and `recordings_remove_failed` are 503. The answer is `{"detail": "<code>"}`, or for `hearing_muted` `{"detail": {"code": "hearing_muted", "message": "<the sentence>"}}`, which the HXI shows as it is. A phrase label is 1 to 60 characters after trimming and its key is 1 to 256 characters (a label with no letter or digit has none); the route's schema accepts up to 256 so that this one rule, with its own code `bad_label`, is the service's.

### The bodies

- **The three action routes take no body.** `next-round`, `skip-retention` and `end` refuse a body, 422 `body_not_allowed`, right after the 503, so that an ignored body cannot drop a flag a client thinks it sent (`test_the_action_routes_refuse_a_body_and_change_nothing`). The HXI sends none. An empty body passes.
- **The bodies that exist are strict.** `start` and `delete` forbid keys they do not declare and take no coerced types: `confirmed: 1` is refused, and so is a missing `confirmed`. An id in `recording_ids` is 1 to 64 characters.
- **A schema's 422 is a list.** A body or a query that fails its schema, and a body an action route refuses, answer 422 with a list `detail`, each item the `type`, `loc` and `msg` FastAPI gives, without the `input` it echoes. The refusals above are the exception to that shape: they answer a code.

### The HXI's Lessons tab

A `Lessons` tab in the crew member's profile (`AgentProfilePanel.tsx`), shown only for a crew member `GET /api/lessons/status` lists while lessons are enabled. Top to bottom:

- A banner, "Paused: hearing is muted. Nothing is listened to or recorded until you unmute.", while the lesson's agent is muted.
- The start check, shown only for a lesson this mounted tab started: "Start check: no findings.", or the findings in an alert.
- The open lesson, or the start form. The form has the phrase (with this crew's recent labels offered) and "Check retention first" (on), and a "Start lesson" button that is disabled while she is muted, beside "Hearing is muted for <callsign>. Unmute it to start a lesson." The tab never unmutes by itself; its paused banner and start form carry the ordinary Unmute control. The open lesson shows its state and round, a line of the HXI's own about what comes next (not the sentence she is given), the last figures as the vessel gave them, "Listening and recording" while her input is open, and the buttons "Skip retention check" (in the retention check only), "Next round" and "End lesson".
- The recordings, by lesson. Each row shows the vessel's label and the recording's round and beat, and says when a recording was removed ("removed by the Captain on <date>") or is waiting to be deleted. Play fetches the file with the page's token and plays it; Delete takes a selection and asks for the confirmation above.
- Progress, for each phrase of this crew among the newest 100 lessons the tab lists, with the direction words and the caveat as the vessel gave them, and below it "Earlier crews' lessons (records, not her memories)".

## Turning it on

Lessons need `music` and `hearing` enabled, with the same role on each allowlist, and `creative_expression` and the conversational agentic path, which the two tools need already:

```yaml
lessons:
  enabled: true
  crew_allowlist: [counselor]
music:
  enabled: true
  crew_allowlist: [counselor]
hearing:
  enabled: true
  crew_allowlist: [counselor]
dm_agentic:
  enabled: true
creative_expression:
  enabled: true   # already the default
```

The `lessons` keys (`LessonsConfig`), with their defaults (`test_c1_the_lessons_config_is_off_and_empty_by_default`):

| Key | Default | What it does |
|---|---|---|
| `enabled` | `false` | The master switch. Off builds no lesson service, so no lesson can start. |
| `crew_allowlist` | `[]` | The roles (an `agent_type`, for example `counselor`) a lesson can be started for. Empty names no one. A misspelt role matches no one. |
| `recordings_dir` | `lesson-recordings` | The directory, under the data directory, that holds each lesson's recordings and its `lesson.json`. One name in the `lesson-` namespace, never a path. |
| `idle_minutes` | `20` (5 to 120) | A lesson with no beat for this long ends. |
| `max_minutes` | `90` (10 to 240) | The longest a lesson runs, from its start. |
| `tts_wait_seconds` | `20.0` (0 to 60) | How long a phrase or a listen waits for an active speech lease. It applies to the audio floor even when `enabled` is false. |

A bool is not accepted for a number. The route that starts a lesson refuses a crew member whose role is not on all three allowlists (422 `not_enabled_for_agent`).

Lessons are wired once at boot, so a change to `lessons`, `music` or `hearing` needs a restart. At boot the vessel builds the floor (when `music` or `hearing` is enabled), then, when `lessons.enabled` is true, the recording store and the lesson service, and then runs the service's reconcile:

- It finishes the unlinks and discards the last boot left pending, adopts the captures that have no sidecar (on the conditions under **After a crash**), removes the partial files and reports a recording whose audio is missing (see above).
- It closes any lesson record still `open` as `restart`, except one the running service holds (`test_lesson_records_and_recordings_survive_a_restart`); a closure that fails is reported and leaves that record open for the next boot, and lessons stay on.
- It must finish within 30 seconds (`LESSON_RECONCILE_S`, `test_the_boot_reconcile_deadline_is_30_seconds`). If it raises, or is still running then, it is cancelled, the store is closed and lessons stay off for this boot, with one WARNING. A call into the store that cannot be cancelled runs to its end first.
- If the runtime lacks a part lessons need, lessons stay off, with one WARNING for each part.
- Only after the reconcile does the service become visible to the routes and the tools. One INFO line for each allowlisted role names its callsign.

## What this is not

- **Not a teacher that takes her turns.** The service binds, orders, measures and records. She and the Captain are the actors.
- **Not a judgement of how it sounds.** The figures are note counts and timings.
- **Not ambient recording.** Nothing is recorded outside a lesson the Captain started, and nothing is kept when hearing reads muted as a beat completes.
- **Not a way for the crew to delete audio.** No tool of any agent reaches `remove_by_captain`.
- **Not everything the contract plans.** The skill machinery (S2b, where a proven skill carries across a reset), solo practice, lessons for the whole crew and real-time playing are later.

## Why we wrote this down

A lesson records a person's playing, so what is kept, where it lives, how long it lasts and who can delete it are stated here and not left to be inferred. The figures are counts and timings, not musicality.
