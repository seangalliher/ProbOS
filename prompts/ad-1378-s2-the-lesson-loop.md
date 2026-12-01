# AD-1378 S2 — the lesson loop: four-beat Suzuki rounds, the lesson record, recordings the Captain keeps, and progress across sessions

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-11-29, revision 2 (the Captain's answers of 2026-11-29 ~12:05 MST, #1935 comment 7261028188: hearing listens by default and he mutes it, Ezri is told the state, the violin skill becomes nature once proven, lesson history is culture; S1 revision 2; S0 revision 3a)
**Amended by:** the HXI-lane orchestrator, 2026-11-29 ~14:50 MST, **revision 2a**: the Architect's decision on the `srp-size` failures and four L1/L2 readings (answer `arch-srp-answer.txt`, `claude-architect` session `02872b5d-2bda-4e8f-8a63-e1cbb2c69953`), applied as decided. The wording of the amended passages is the orchestrator's; the decisions are the Architect's. Changes A1 to A6 below.
**Amended by:** the HXI-lane orchestrator, 2026-11-29 ~16:35 MST, **revision 2b**: the Architect's decision on the discard marker's write and on the double fault, after K1's first review of L2 (answer `arch-l2-answer.txt`, `claude-architect` session `75c3c578-c262-4c95-aa7a-1dfeaf30971e`), applied as decided. Changes A7 to A10 below.
**Amended by:** the HXI-lane orchestrator, 2026-11-29 ~17:15 MST, **revision 2c**: the HXI lane's amendment requests S2-A1 to S2-A10 (`prompts/ad-1378-hxi-hearing-and-lessons-ui.md` section 12, drafted by `claude-architect`), applied as requested; the wording of the applied passages is the orchestrator's. Changes A11 to A20 below. Text only: no decision changes, and **L1 and L2 are untouched**.
**Amended by:** the HXI-lane orchestrator, 2026-11-29 ~21:00 MST, **revision 2d**: the Architect's D9 decision at S0's M4b (`arch-m4b-d9-answer.txt`, `claude-architect` session `44768344-83a1-4f3b-a0ad-aea386f243b2`), applied as decided. Change A21 below. Text only.
**Amended by:** the HXI-lane orchestrator, 2026-11-30 ~09:55 MST, **revision 2e**: the Architect's cite check of L3a against the merged S0 (`arch-h4cites-answer.txt`, `claude-architect` session `ed783128-e718-4031-9e94-21788b3b3c64`, `Design: holds`), applied as decided. Changes A22 to A30 below. Text only: L1 and L2 are untouched, and D6's design stands (D-L3a-1: `record_to` is optional and omitted when None; D-L3a-2: the recording is the rendered stereo mix at the host's sample rate).
**Amended by:** the HXI-lane orchestrator, 2026-11-30 ~17:08 MST, **revision 2f**: the Architect's cite check of L3b, L4 and L5 against S1's final code (`arch-s2cites-answer.txt`, `claude-architect` session `2bd1781a-6f95-4f67-a885-ca46dc9c6700`, `Design: holds`), applied as decided. Changes A31 to A53 below; decisions D-L3b-1, D-L3b-2, D-L4-1 and D-L4-2 in section 3. Text only: the three real defects are A38 (the hook types cannot live in `probos.skills.violin`), A40 (`compare_attempt` needs `HeardPhrase` objects) and A41 (S1's ticket latch already discards after `captured`); the rest is cite drift and counts.

**One line:** The Captain starts a lesson for Ezri in the HXI. The lesson service then runs the four-beat Suzuki round over the two tools she already has: he plays a phrase and she listens (`listen_to_sound`), she answers the whole phrase (`play_synth_phrase`), he plays the correction and she listens, and she tries again. One floor lock covers her phrases, the captures and the HXI's speech playback. Every beat is measured and recorded: the heard notes, her notes, `Comparison.as_record()` and the Captain's words, verbatim. His violin and her rendered phrase are kept as WAV files under the vessel's data directory, indefinitely. Only he can delete one, in the HXI, with a confirmation, and the lesson record keeps the figures, marked "removed by the Captain on <date>". Progress across sessions is computed from those recorded figures (first-attempt note errors and median onset error, first lesson against last), and the demo reads it without editing anything.

**Status:** draft, **revision 2d**. **Owning issue:** #1935, which stays open for solo practice (SP), S3, S4 and the live checks. Commits say `Refs #1935.` and never use a closing keyword.
**Slices:** **S2a**, the lesson loop, records, recordings, management and retention guards (L1 to L5, L7), is the 2026-12-20 target. **S2b**, the skill machinery, is two more PRs off the critical path: **L6a** (the skill and its qualification) and **L6b** (the proven skill as nature across a reset). They may land after the first lessons, because S2a's records already hold every figure and lineage field they need (D21).
**Dependencies:** L1 and L2 depend on nothing and may start now, on their own branch from `origin/main` (new files only). L3a needs **S0 merged** (contract `prompts/ad-1378-s0-music-host-and-note-events.md` rev 3 plus 3a and 3b). L3b, L4 and L5 need **S1 merged** (`prompts/ad-1378-s1-hearing-the-violin.md` **rev 2**, R1 to R10). **BF-1018 (#1927, OPEN)** is needed for one test only (section 12, G3); if it has not merged when S2a is ready, that test ships marked as waiting on it. S2 never works around the decay.
**Verified at:** this worktree's HEAD `9ae5c29a`, with `origin/main` at `a787a618`. `9ae5c29a..a787a618` touches no `src/probos` file (S1 section 23). S0's code in flight was read in `D:\ProbOS-worktrees\speech-ad1378` (still under `src/probos/music/`, not yet moved by M3b). S1 has no code on disk yet: `speech-ad1378-s1` holds no `audio/hearing/` file, so S1 is cited from its contract. Section 27.
**AD number:** AD-1378 (#1935). S2 allocates no AD or BF. Ceiling **AD-1385** (GitHub issue titles; git subjects and prompt files say AD-1378), next AD-1386 (`scripts/ad_ceiling.py`, re-run for revision 2). Two follow-up BFs are proposed in section 24 for the orchestrator to number and file.
**Estimated tests:** about 175 new tests in 13 files, plus fixtures. Counts change in 3 existing files. The UI cases belong to S2-H (section 11).

Markers: `CAPTAIN-ANSWER` marks a question in section 25; the contract uses the stated default until he answers. `WAITS-BF1018` marks the one test that waits on BF-1018. `MEASURE` marks a number the first live lesson measures.

### Changes in revision 2 (2026-11-29)

| # | Change | Where | Source |
|---|---|---|---|
| V1 | **No listening session.** S1 has none: hearing is on for an enabled, allowlisted crew member unless the Captain mutes it. Starting a lesson opens nothing and ending it closes nothing. **Start is refused (409 `hearing_muted`) while her hearing is muted**; the service never unmutes. `ended_by: "hearing_closed"` is gone; `max_minutes` is the lesson's own cap, no longer clamped to a session. | D2, §4, §10, §11, §15 (L4), §16 | S1 rev 2 R1, D10; Captain answer 3 |
| V2 | **A mute pauses the lesson.** While her hearing is muted, every beat is refused (`hearing_muted`), so nothing is listened to or recorded; the lesson state and round are unchanged and resume at the same beat on unmute. **A listen that does not complete unmuted is never a beat and never a recording**: a mute mid-capture kills the worker before it writes (S1 D10), and a mute that lands after the capture but before the result is checked at completion, and the reserved file is discarded. The record lists each pause the service saw. | D2, D7, new D20, §4, §5, §9 | S1 D10, 4c; the orchestrator |
| V3 | **Ezri is told that lessons are recorded** (S1's disclosure rule): a service-written offer note on both lesson tools while a lesson is open in that conversation, a pinned recording sentence in every `lesson` block, and the pause stated as such. | new D22, §9, §15 (L4) | #1123 rule 1; S1 D17, table 5b, P18 |
| V4 | **Lesson history is culture.** Each lesson record carries the crew's `timeline_id` (the vessel instance id the Ship's Archive uses for generations). An earlier crew's lessons are shown and labelled, never presented as her memories; progress and the retention check never mix crews. **The lesson's JSON also lives beside its recordings** (`<root>/<lesson_id>/lesson.json`), so the history survives `--full` as the recordings do; it is the authority, and the Ship's Records entry is its publication. | new D21, D1, D14, §5, §6, §7, §11, §12 | Captain answer 2; `archive_store.py:400-440`; `stand_down.py:471-474` |
| V5 | **The proven skill becomes nature (L6b).** No skill proficiency crosses a reset today (`skills.db` is a tier-2 file; nature is `procedures/` only). L6b adds a small append-only nature ledger outside every reset tier, cleared by `--clean-slate`, written when the by-ear qualification passes, read when a successor is commissioned, and re-qualified when her model differs. | §13, new D23, §14, §15, §16, §17 | Captain answer 1; AD-1341 S6 |
| V6 | **New events are declared** in `event_persistence.DECLARATIONS` (revision 1 missed it; S1 R3 found the rule). | Section 0 | `event_persistence.py:44-82` |
| V7 | **Shared-mode headphones** (S0 rev 3a): her voice and her instrument share `Analog (3+4)`. The WAV is what the music host rendered, which is what played; the floor's speech wait now also keeps her voice from playing over her phrase in his ears. Q2 stands. | D6, D10, D11, §19 | S0 rev 3a R16-R17 |
| V8 | `runtime.records_store` is the public records accessor (an open point of revision 1, closed). | D1, §15 (L4) | `runtime.py:2243` |
| V9 | The amendments of revision 1's section 23 are applied (S0 rev 3b R18; S1 R10). Budgets, reviews, mutation rows, the timeline and the Captain's questions restated. | §17, §22, §23, §25 | |

### Changes in revision 2a (2026-11-29, after L1 and L2 were built and before their review)

| # | Change | Where | Source |
|---|---|---|---|
| A1 | `LessonMachine(lesson_id, *, retention, phrase_label: str \| None = None)`. The `<phrase>` slot of the retention sentence reads `'<label>'` (quoted) with a label and `the phrase` (no quotes) without one; **no sentence a call can return carries an unfilled `<...>` slot** (a test over every state). | §4 | Architect, Q2 (L1 sent the agent the literal `<phrase>`) |
| A2 | The six `NEXT_SENTENCES` are pinned in §4. `closed` becomes "This lesson has ended, so nothing more is recorded in it." (a play that finishes after his End lesson is recorded, so "nothing from this call" was false; whether a call was recorded is the per-call `recorded` field, D22-2). `awaiting_retry` ends "with his correction". | §4 | Q3 |
| A3 | A `recording` ref never holds a path: a fourth scrub rule, applied last, replaces any whitespace-delimited token containing `\` or `/` with `<path>`. Tests: a drive path containing a space, a relative path, a UNC path (Z20). | §5 | Q4 (the drive-path rule stopped at the first space) |
| A4 | `commit` takes `timeline_id` as a **required** keyword. `discard_uncommitted` answers `"discarded"`, `"discard_pending"` or `"committed"`: a file that cannot be unlinked (a Windows lock) gets a `<recording_id>.discard` marker, which `reconcile` and `list_recordings` complete and which `commit` refuses; **a marked file is never adopted** (a muted or declined capture could otherwise become a kept recording: a D20 breach). New row Z48. | §7, D7, §17 | Q5 |
| A5 | `recordings.py` is four classes in one module (a 13-method facade, `_RecordingLayout`, `_RecordingFiles`, `_RecordingRecovery`), so none passes the 15-method `srp-size` limit of `scripts/check_architecture_principles.py`. The public API is unchanged apart from A4. | §15 | Q1, option C |
| A6 | S0's `MusicHostClient` (24 methods) and `_Worker` (17) are accepted as two `srp-size` debt rows (owner AD-1378) until decomposed; a follow-up records the removal condition. | §24 | Q1 |

### Changes in revision 2b (2026-11-29, after K1's first review of L2; text only)

| # | Change | Where | Source |
|---|---|---|---|
| A7 | **The discard marker is created under its final name**: `open(<recording_id>.discard, "w")`, one small JSON payload, flush, fsync as a best effort; no temporary file and no `os.replace`. Only the marker's existence counts, so an interrupted write can never leave a capture unmarked (K1's F1: a fully written `.discard.tmp` whose rename failed left no final marker, and a restart adopted the declined WAV). If the write raises **after** the file exists, nothing is unlinked and the discard is still pending (one WARNING); if the file **cannot be created at all**, that is the double fault (A8). `.discard.tmp` stays a recognised partial name; nothing writes it any more. | §7, D7 | the Architect, K1 F1 |
| A8 | **The double fault is a stated limit (option a).** If the capture cannot be removed **and** no discard marker can be created (a read-only or full data volume), `discard_uncommitted` logs at ERROR, naming the recording id and saying it may be adopted after a restart, and raises; the id stays in the open set, so this process's `reconcile` leaves the file alone; a later process adopts it as "kept; its beat did not complete". The Captain sees it in the unfiltered list and can delete it. Default-deny adoption (option b) was rejected: it would trade D7's crash-recovery guarantee for a fault that needs two failures on the volume. Revisit it, as a gate on adopted recordings only, if a later leg sends adopted orphans to the crew automatically. New test row (the double fault pinned). | D7, D20, §7, §15, §17 | the Architect, question 2 |
| A9 | **The leg that wires `discard_uncommitted` (L4, the lesson service) reports an exception from it to the Captain at the time it happens**, naming the recording id, and not only in a log. (There is no production caller of `discard_uncommitted` yet.) | §7, §8 | the Architect |
| A10 | **`finish_discard` lives in `_RecordingFiles`**, called by `_RecordingRecovery.reconcile` and by `list_recordings`; §15 said "Recovery". | §15 | L2's reading, confirmed |

### Changes in revision 2c (2026-11-29, the HXI lane's amendment requests; text only)

The HXI lane's UI prompt (`prompts/ad-1378-hxi-hearing-and-lessons-ui.md`, section 12) asked for these so that the server's answers and the HXI's fixtures agree. They pin shapes that revision 2 left open and change no decision. The fixtures are `ui/src/__tests__/fixtures/ad1378/lessons-*.json`, built on the HXI branch (UH2). The request's own numbers (S2-A1 to S2-A10) are in the Source column.

| # | Change | Where | Source |
|---|---|---|---|
| A11 | **`GET /status` is pinned:** `{"enabled", "agents": [{"agent_id", "callsign", "slot_id", "hearing": "on" \| "muted"}], "timeline_id", "lesson": <snapshot> \| null, "floor", "recordings_bytes"}`. With lessons disabled it answers 200 with `"enabled": false` and `"agents": []`. | §10 | HXI prompt S2-A1 |
| A12 | **The lesson snapshot** (in `/status`, the start answer and the three action answers) is the `lesson_changed` payload (Section 0) plus `phrase_label`, `started_at` and `last_measured: null \| {"round", "beat", "stats"}` (the lesson's last `measured.stats`). | §10, Section 0 | S2-A2 |
| A13 | **`start_check` carries `ok: bool` and `findings: [str]`** (each finding is a sentence for the Captain; `ok` is true when `findings` is empty); its other fields are free. | §12 | S2-A3 |
| A14 | **`GET /recordings` answers** `{"lessons": [{"lesson_id", "phrase_label", "started_at", "timeline_id", "crew", "callsign", "recordings": [{"recording_id", "label", "kind", "round", "beat", "seconds", "bytes", "created_at", "status": "kept" \| "removed" \| "pending_unlink", "removed_by_captain_at", "removed_note"}]}]}`, newest lesson first; `status` is derived from the sidecar; never a path. | §10 | S2-A4 |
| A15 | **`GET ?agent_id=` answers** `{"lessons": [...]}`; each summary carries `lesson_id`, `agent_id`, `phrase_key`, `phrase_label`, `started_at`, `ended_at`, `status`, `timeline_id`, `crew`, `rounds_completed`. | §10 | S2-A5 |
| A16 | **The error body** is S1's R17: `{"detail": "<code>"}`, or `{"detail": {"code": "<code>", ...}}` when it carries fields. **409 `hearing_muted` answers `{"detail": {"code": "hearing_muted", "message": "<the D2 sentence>"}}`**, which S2-H shows verbatim. Row Z53. | §10 | S2-A6 |
| A17 | **`/progress`:** `timeline=current` answers one series `{"timeline_id", "crew", "phrase_key", "rows", "direction", "caveat"}`; `timeline=all` answers `{"phrase_key", "series": [<series>, ...]}`, each series carrying its `crew`. `progress()` still returns one series. | §6, §10 | S2-A7 |
| A18 | **A repeated `start` for an active `utterance_id` renews its lease** with the new `expected_s` (the HXI posts each sentence's start under AD-1071 pipelining). The floor already replaces the lease, so this pins what exists: L5 adds the test, row Z51. **`POST /recordings/delete` results** are `removed`, `already_removed`, `pending_unlink` or `not_found` per id. | §8, §10 | S2-A8 |
| A19 | **The speech deferral** (D11, S2-H item 6) holds while **any hearing capture** is listening (`hearing_listening_changed.listening` is true), lesson or not, instead of "while a lesson capture is listening". It needs no app-wide lesson state, and it protects S1's captures the same way. | D11, §11 | S2-A9 |
| A20 | **A route-shape test:** L5's `test_ad1378_s2_routes.py` adds `test_route_shapes_match_the_hxi_fixtures`: the key sets of a real `/status` answer, the snapshot, `/recordings`, the lesson list, both `/progress` forms and the delete answer equal those of `ui/src/__tests__/fixtures/ad1378/lessons-*.json`. The fixtures are built on the HXI branch, so **the orchestrator briefs L5 after UH2 has merged**; if the merge order differs, the orchestrator decides how the test finds them, **never reading outside the repository and never skipping silently**. New row Z52. | §15, §16, §17 | S2-A10 |

### Changes in revision 2d (2026-11-29, the Architect's D9 decision at S0's M4b; text only)

| # | Change | Where | Source |
|---|---|---|---|
| A21 | **The verdict is the Captain's own thread messages.** S0's D9 (revision 3e, change R22) narrows what counts: a message is bound only when `role == "captain"` and its `metadata.source` is absent or in `CAPTAIN_SOURCES` (`inline_callsign`, `multi_agent_chat`, `captain_chat_vision`); every other `role="captain"` row is skipped, notably AD-839's work-item dispatch, whose title and description are agent-authored. S2 reads no thread of its own (D13: the verdict stays S0's mechanism), so this changes only the premise P1; no S2 code changes. If the speech HXI ever adds a `source` to spoken posts, that value joins `CAPTAIN_SOURCES` in S0. | §1 (P1), D13 | the Architect, S0 M4b, option B of four |

### Changes in revision 2e (2026-11-30, the Architect's cite check of L3a against the merged S0; text only)

S0 merged as `46b1b1eb`. Every S0 surface L3a depends on exists and takes the change additively; the defects are in section 7's text.

| # | Change | Where | Source |
|---|---|---|---|
| A22 | **Before L3a, merge `origin/main` (`46b1b1eb`) into the S2 branch.** Section 3's exit named S1 tests that do not exist on this branch yet. L3a's exit becomes `pytest tests/test_ad1378_s2_wire_synth.py tests/test_ad1378_s0_worker.py tests/test_ad1378_s0_host_client.py tests/test_ad1378_s0_smoke.py tests/test_ad1378_s0_e2e.py tests/test_ad1270b_architecture_fitness.py -q -n 0`; **L3b keeps the S1 files.** | §15 (Section 3) | the Architect |
| A23 | **`record_to` is optional on S0's `play` and omitted when None** (D-L3a-1), so "`run_contract` is unchanged" holds: the worker accepts it through a new `_OP_OPTIONAL = {"play": ("record_to",)}` (accepted at `musichost_worker.py:1673`, not required at `:1675`; every `_OP_FIELDS` key is required today, `:139-146`), and the client omits the field when `record_to is None`, so S0's request is byte-identical (`test_record_to_absent_is_byte_identical_request`). | §7 | D-L3a-1 |
| A24 | **The decoder drops unknown fields** (`protocol.py:313-337`), so "`decode_reply` keeps it" was false: add `"recording": _recording_field` to `_REPLY_FIELDS` (`:286-310`); it checks types and shape only. `decode_reply(raw, expected_id)` never sees the request, so "`path` equal to the request's" is checked in the client: `_play_outcome` (`host_client.py:383-393`) gains `record_to`. | §7 | the Architect |
| A25 | **"`channels` equals the output's channel count" is changed:** `hello` reports no channel count (`protocol.py:346-360`; `HostDescription`, `host_client.py:69-85`), and the engine renders stereo offline (`RENDER_CHANNELS = 2`, `musichost_worker.py:119`; `render`, `:1203-1238`) and only then maps to device channels (`:1133-1142`). The recording is the rendered mix after the click and the peak cap: `channels == 2` and `sample_rate == hello.sample_rate` (D-L3a-2). | §7, D6 | D-L3a-2 |
| A26 | **Where the WAV is written:** `Engine.play` (`musichost_worker.py:195`) gains `record_to: str \| None = None`; the real engine writes from `rendered.audio` after `self._output.play` returns (`:1240-1251`); the loop validates `record_to` before the job starts (the play branch of `_serve_op`, `:1697-1699`). The fake (`tests/fixtures/fake_musichost_worker.py`, the real loop with a stand-in engine) implements `--write-wav` in its engine. | §7 | the Architect |
| A27 | **`_pcm24_bytes(np, samples)`**, not `_pcm24_bytes(samples)`: non-stdlib imports must stay inside `load_pedalboard_engine` (`test_ad1378_s0_worker.py:2328-2335`, `:2695-2715`), so numpy is passed in (the engine's `self._np`); the identical-bytes test feeds both copies the same numpy array. | §7 | the Architect |
| A28 | **The client:** `play(phrase, performance, *, record_to: Path \| None = None)` (`host_client.py:450-465`, then `_play` at `:563-586`). `PlayOutcome` (`:96-105`) gains `recording: RecordingInfo \| None = None` as its last field: a frozen dataclass rather than a dict, and the positional construction at `:386-388` is unchanged. | §7 | the Architect |
| A29 | **SRP:** `MusicHostClient` is at 24 methods and 467 lines, a debt row whose `review_by` is "before S3 or S4 next edits `host_client.py`"; L3a and S1's H5e are neither S3 nor S4. Keep the recording check in module functions; stop if the class goes over 500 lines (with H5e it is at about 472). | §7, §24 (item 11) | the Architect |
| A30 | **Note for L3b:** S1's worker requires every key in `_REQUEST_KEYS` (`hearing_worker.py:144`, `:506-511`), so section 7's `"record_to": null \| path` contradicts S2's own byte-identical test; L3b uses the same omit-when-None rule. | §7 | the Architect |

**Holds in section 7 (the Architect verified):** the refusal list; "written only after a complete `played`" (the reply follows `_output.play`); `-I` blocking sibling imports (fake fixture `:67`); and `close_take`'s keyword-only shape for L4 (`practice_record.py:358-368`; `recording: None` at `:191`).

### Changes in revision 2f (2026-11-30, the Architect's cite check of L3b, L4 and L5 against S1's final code; text only)

S1 merged as `7fa2938d`, the merge of PR #1995, and is merged into this branch as `7a729bf9`. Every S1 surface S2 depends on exists and takes the change additively; the three real defects are A38, A40 and A41, and the rest is cite drift and counts. Writing the recording in the hearing worker keeps S1's guarantee that no audio crosses the pipe: the reply line carries only a path and four integers, the G-rule (`test_ad1378_s1_boundaries.py:86-99`) scans `src/` only, and the worker is `scripts/`, using stdlib `wave` plus a numpy import inside a function. S1 tests that must change: `test_reply_carries_no_samples` (`test_ad1378_s1_protocol.py:383-385`), `test_writes_nothing` (`test_ad1378_s1_hearing_tool.py:922`), and the count-pin files in A45 and A46.

| # | Change | Where | Source |
|---|---|---|---|
| A31 | **Worker (L3b).** Add `_OPTIONAL_REQUEST_KEYS = ("record_to",)` after `_REQUEST_KEYS` (`hearing_worker.py:144`). Old `:507` `if key not in _REQUEST_KEYS:` → new `if key not in _REQUEST_KEYS and key not in _OPTIONAL_REQUEST_KEYS:`. `parse_request` adds `"record_to"` to its returned dict **only when the request has it**, checked by a new `check_record_to(value, request_id)` that raises `RequestError` for each refusal §7 lists. `test_request_parses_exactly_one_listen` (`test_ad1378_s1_worker.py:899-903`) pins the dict exactly, so the key must not appear when absent. In `listen()` (`:1507`): old `line = encode_line(build_reply(` → new `body = build_reply(` … `line = encode_line(body)`. In the `else:` at `:1522`, before `writer.send_line(line)`: if `request.get("record_to")`, set `body["recording"] = write_recording(request["record_to"], recording.samples, recording.sample_rate)` and re-encode. If that encode raises, unlink the file and send the refusal. The device is already closed in the `finally` at `:1477-1478`, and the samples are `recording.samples` (`:1004`). | §7 | the Architect |
| A32 | **WAV helper in the hearing worker.** `write_recording` uses stdlib `wave` with `_pcm24_bytes(np, samples)` (A27), importing numpy inside the function. Sequence: `.part` opened `"xb"`, fsync, `os.replace`. It returns `{"path","frames","sample_rate","channels":1,"bytes"}`, or `{"error":"write_failed","detail":≤300}` after unlinking the `.part`. **Do not reuse `write_clip`** (`:1304-1308`, soundfile), so that Z26 compares two copies of one helper. `test_worker_imports_no_probos_and_only_stdlib_at_module_level` (`:367-377`) still holds. | §7 | D-L3b-2 |
| A33 | **Protocol (L3b).** `encode_listen(*, max_s, until, fmin_hz=None, fmax_hz=None, record_to: str \| None = None)`. When the value is not None it must be a `str` path of at most 1024 characters, and it is added after `**limits` (`protocol.py:142`). Omitted otherwise, so the request is byte-identical. Add frozen `RecordingWritten(path, frames, sample_rate, channels, bytes)` and `RecordingFailed(error, detail)`. `ListenReply` (`:88-100`) gains `recording: RecordingWritten \| RecordingFailed \| None = None` as its **last** field. `_reply` (`:315-332`) decodes it only when present, using exact types: `path` `_text` with a 1024 limit, `frames` `_whole(low=0)` (an empty capture is a valid WAV), `sample_rate` `_whole` and `== analysis.sample_rate`, `channels == 1`, `bytes` `_whole(low=1)`. Or `error` `_choice(("write_failed",))` plus `detail` up to 300. Refusals keep ignoring it (`_answer`, `:341-344`). Old §7 "`decode_reply` keeps it" → new "`decode_line` keeps it (`protocol.py:347`)". | §7 | the Architect |
| A34 | **Listener (L3b).** `listen(self, *, max_s, until, on_listening, on_captured, record_to: str \| None = None)` (`listener.py:199-206`) passes it to `encode_listen`. `_Run` (`:83-98`) gains `record_to: str \| None = None` as its last field. The final branch of `_on_line` (`:364-365`) calls `_violate(run, "a recording that does not match the request", raw)` in three cases: a recording when none was requested, none when one was, or a `RecordingWritten.path != run.record_to`. A `RecordingFailed` is accepted. The deadline `max_s + ANALYSIS_MARGIN_S` (`:47`, `:266`) covers the write. A kill after the reply still returns `_killed` (`:271-272`), so the service sees `muted`/`shutdown` and discards. | §7 | the Architect |
| A35 | **The one S1 protocol pin L3b moves.** `test_reply_carries_no_samples` (`test_ad1378_s1_protocol.py:383-385`): add `"recording"` to the `ListenReply` field set, with the comment `# AD-1378 S2 L3b: a file report (path and four integers), never samples`. Add the assertion that `RecordingWritten`'s fields are exactly those five. §16, "Tests that must not change", gains the exception: "…except S1's `test_reply_carries_no_samples` (A35) and `test_writes_nothing` (A42), each with a comment." | §16 | D-L3b-1 |
| A36 | **Fake worker.** `tests/fixtures/fake_hearing_worker.py` is a stand-in, not the real loop (`:1-8`). Add `--write-wav` and `--write-fail` to `parse_options` (`:92-103`). After `captured` and before the reply, write a short stdlib-`wave` mono 24-bit WAV at the request's `record_to` (`.part`, then `os.replace`). Set `sample_rate` to the reply's `analysis.sample_rate`. `--record` (`:27`) already captures the request line for the byte-identical test. `hearing_stub_worker.py` is smoke-only and is not touched. | §7, §14 | the Architect |
| A37 | **The S2 branch merge (L3b's first step).** `test_ad1346_admission_file_write_census.py:167-190` conflicts. Resolve to `len(found) == 76`, `System: 71`, `unlink 71`, `rmtree 16`, `replace 26`, `open 21`; other names unchanged. This is S1's listener (rmtree +1, open +1) plus S2's L2 store (unlink +4, replace +1, open +2) over S0's base. The effect census (`test_ad1346_admission_effect_census.py:220`) is unchanged: S2 launches no process. | §15 | the Architect |
| A38 | **The hook types cannot live in `probos.skills.violin`.** `TOOL_MUST_NOT_IMPORT` includes `probos.skills.violin` for `hearing_tool.py` (`test_ad1378_s1_boundaries.py:16`, `:102-109`). New file `src/probos/tools/lesson_port.py` (L4), stdlib plus `probos.audio.recordings.Reservation`, holds: frozen `BeatTicket(lesson_id, round, beat, reservation)`; `LessonRefusal(code, message)`; `LessonFeedback` with `as_result()`; a `LessonPort` Protocol over `begin_beat`, `observe_muted`, `offer_note`, `complete_listen`, `complete_play`. `skills/violin/lesson.py` imports them. Add to `test_ad1378_s2_boundaries.py`: `test_lesson_port_imports_no_skill`. | §9, §14 | D-L4-1 |
| A39 | **§9 step 3 for both tools.** Old "`play(..., record_to=ticket.reservation.path if ticket else None)`" → new "`play(...)` with `record_to=str(ticket.reservation.path)` passed **only when there is a ticket**; likewise `listener.listen(..., record_to=…)`". S0's double is `play(self, phrase, performance)` (`test_ad1378_s0_synth_tool.py:244`) and S1's is `listen(self, *, max_s, until, on_listening, on_captured)` (`test_ad1378_s1_hearing_tool.py:199-201`). Passing `record_to=None` would break both. | §9 | the Architect |
| A40 | **The listen hook needs the heard phrases.** `compare_attempt(model: HeardPhrase, attempt: Sequence[NoteRef])` (`compare.py:105-110`), but the tool's output holds rounded dicts (`hearing_tool.py:298-301`). `_Call` (`:221-230`) gains `outcome: ListenOutcome \| None = None` and `phrases: tuple[HeardPhrase, ...] = ()`, set in `_listen`/`settle` (`:405-407`, `:274`). Old "`feedback = await lessons.complete_listen(ticket, outcome, result)`" → new "`feedback = await lessons.complete_listen(ticket, outcome=call.outcome, phrases=call.phrases, result=output)`". The recording is `call.outcome.reply.recording` (A33). | §9 | the Architect |
| A41 | **S1's ticket latch already discards after `captured`.** A mute at any point before `finish_listen` sets the latch, and an unmute never clears it (`control.py:13-15`, `:208-216`). `settle` then answers `muted_while_listening` (`hearing_tool.py:269-270`). In D20, old "**A mute after `captured` and before completion:** `complete_listen` reads muted, discards the reservation, and does not take the beat, even though S1 returns her the numbers (S1's choice; the lesson only refuses to keep or use them)." → new "**A mute after `captured`:** S1's latch discards the numbers (`muted_while_listening`). A mute landing after `finish_listen` and before `complete_listen` takes its lock is caught by the re-read; her result already holds the numbers, and the lesson neither keeps nor uses them." In D7, old "On `muted`, `cancelled`, `timeout` or `shutdown`, **or when**…" → new "**On every result other than `heard` with an `ok` outcome reporting a `RecordingWritten` at the reserved path** (all refusals, `muted_while_listening`, `failed`, `nothing_heard`), **or when**…". A `nothing_heard` result does not take the beat. | D7, D20 | the Architect |
| A42 | **The second S1 pin L4 moves.** `test_writes_nothing` (`test_ad1378_s1_hearing_tool.py:921-922`) spies on runtime reads (`:233-236`). Add `"lessons", "audio_floor"` to the allowed set, with the comment `# AD-1378 S2 L4: the lesson hook and the floor are read on every call; neither writes from the tool`. | §9, §16 | D-L4-2 |
| A43 | **Offer note mechanics.** Hearing: in S1's block, after `hearing_note = hearing_state_note(...)` (`agentic_dispatch.py:3437`), add `hearing_note += note` when `runtime.lessons` returns one. The existing append (`:3915-3923`) and the `keep_full` clause (`:3931`) then carry it unchanged. Synth: a new `synth_note`, set in S0's block (`:3361-3376`), with an `_append_offer_note` call beside `:3915`, and the `keep_full` clause `or (synth_note is not None and tid in synth_ids)`. **Add no method to `WorkItemAgenticExecutor`**: its srp row triggers on `lines` only (`architecture-baseline.yaml:365-372`), so a method count over 15 would be TRIGGER DRIFT. Old "`agentic_dispatch.py:2767`" → new "`:2893`". | §9 | the Architect |
| A44 | §10, old "`conversation_scope.agent_in_chat_thread`" → new "`await conversation_scope.in_conversation_thread(runtime, agent_id, thread_id)` (`tools/conversation_scope.py:17`)". | §10 | absence below |
| A45 | **Config counts (L4).** `LessonsConfig` has **6** fields, plus `SystemConfig.lessons`, which makes **7** field definitions, not 6. Stop rule: `public_names 314`, `owned 301`, `incidental 13`, `own_models 232`, baseline `models 233`, `field_definitions 1907` (`test_ad1270e1_config_facade.py:1535-1538`, `:1590`, `:1596-1597`; `names=314` at `:1837`). Also: `test_ad1152_agentic_correlation.py:368-371` gains `assert config.pop("lessons") == {...}` with the six defaults; the `config-profiles.yaml` census `:21-25` becomes 450 / 229 / 221 / 85 / 144; place `LessonsConfig` after `HearingConfig` (`experience.py:888-945`), before `TTSConfig` (`:948`); give `crew_allowlist` the same role validator as `:926-945`, with the prefix `lessons.`. | §15 (Section 4) | the Architect |
| A46 | **Event counts (L4).** Insert after `events.py:490`, and the declarations after `event_persistence.py:85`. `test_ad1195_durable_event_seam.py:331-335`: 392→**394**, routed 32→**34**, `(34, 360)`, durable 40→**42**. `test_ad1195_durable_producers.py`: add two rows to `_PRODUCER_FILES` after `:72`, `"LESSON_CHANGED": ("skills/violin/lesson.py",)` and `"LESSON_RECORDINGS_REMOVED": ("skills/violin/lesson.py",)`; `:166` →34, `:176` →42. The service's injected `self._emit(EventType.X, …)` satisfies PROD-1 (`:148-158`: callee contains "emit"). `test_ad1195_eventlog_pair_freeze.py:515` →34. `test_ad1195_event_persistence_contract.py:465` → `(394, 46, 348)`, `:523` →34, `:601` →394. The numbers at `:623` and `:1256-1258` are queue counts, not event counts. Leave them. | §3 Section 0 | the Architect |
| A47 | **SRP: `LessonService` as listed has 14 public methods plus `__init__`, which is 15**, so any private helper crosses the limit and becomes a NEW VIOLATION. Decompose it as L2 did: a `LessonService` facade, `_LessonBeats` (begin, complete, observe, offer) and `_LessonHistory` (list, progress, reconcile, remove). Each must stay at or under 15 direct methods and 500 lines. **srp-size stays 93** (`test_ad1270b_architecture_fitness.py:1166-1170`). The EventType row already exists (`test_ad1324_srp_layout.py:37-40`), so the baseline sha `200a0198…` does not change. Stop on any delta. | §15 (Section 4) | the Architect |
| A48 | **Shutdown.** The store owns a `ThreadPoolExecutor` (§7). Add `_close_lessons(runtime)` to `startup/shutdown.py` after `_close_hearing` (`:1704`). It closes the store's executor only and writes nothing, so D18 holds. `_wire_lessons` and `_wire_audio_floor` set `runtime.lessons = None` and `runtime.audio_floor = None` first, as `_wire_hearing` does (`finalize.py:299-300`). Both are called after `:4337`. | §14, §15 | the Architect |
| A49 | Cites. Old "`finalize.py:4178` already reads it" → new "`finalize.py:4269` reads `runtime._stasis_duration` (set at `runtime.py:3096`)". Old "`runtime.py:2046`" → new "`:2051`". Old `stand_down.py:472-473` → `src/probos/stand_down.py:472`. `api.py`: the import goes after `:303`, the loop entry after `:350`. | §12, Section 0, §10, §15 | the Architect |
| A50 | **The play/capture double gate is harmless; the test for Z4 must reach past it.** S1 refuses `busy` on a point read of `music_host.playing` (`hearing_tool.py:394`; `host_client.py:442-444`, `_job_lock.locked()`). That read cannot see a play holding the floor during its speech wait, before `play()` takes the lock. `test_capture_never_starts_while_her_phrase_plays` must hold the floor through the play hook with `playing == False`. Otherwise Z4 survives. | §16, §17 | the Architect |
| A51 | **Cancellation.** In both hooks, wrap the job in `try/except asyncio.CancelledError`: `await asyncio.shield(lessons.complete_listen(ticket, outcome=ListenOutcome("cancelled"), phrases=(), result=None))` (and the play equivalent), then re-raise. Otherwise a cancelled beat leaves a reserved file that a later reconcile would adopt. | §9 | the Architect |
| A52 | **L5 e2e reuse.** Import `HearingVessel`, `HearingLLM`, `_stand_in_listener` and the `_spawns` fixture from `tests/test_ad1378_s1_e2e.py:57-137`; S1 does the same with S0's `Vessel` (`:39`). Compose music + hearing + lessons on one runtime. **S1 ships no Twinkle track**: `ad1378_hearing_tracks.json` holds `open_a`, `rebowed`, `slurred`, `blip`, `two_phrases`, `silence`. L5 adds `tests/fixtures/ad1378_s2_twinkle_reply.json`, a `--frames` reply. | §16 | the Architect |
| A53 | **Refusal output from the hooks.** S2's codes are not in S1's `MESSAGES` (`hearing_tool.py:74-96`), so the hook builds `{"status":"not_listened","reason":code,"message":refusal.message,"hearing":call.hearing(),"input_read":False}`. `FloorBusy` reuses `call.not_listened("busy")`. | §9 | the Architect |

**Holds (verified):** the mute surfaces, mute writes, phrase length, the hearing and input-read fields, the tool step order, the hearing router pattern, `_append_offer_note`, the shared helpers, `Comparison`'s fields and the launch census are as section 27's revision 2f subsection lists; D20 names only `muted()`, S2 never calls `set_muted`, and the effect census at `:220` is unchanged. Not re-verified: the AD-1346 store-family censuses for L2's store (the S2a broad gate decides them).

---

## 1. Problem (premises; each verified in section 27)

| # | Premise | Evidence |
|---|---|---|
| P1 | S0 records one take per phrase and reserves `measured`, `round`, `session`, `practice` and `"recording": null`. The verdict is the Captain's own thread messages after the take, verbatim (`role="captain"` with a `metadata.source` that is absent or in `CAPTAIN_SOURCES`: S0 D9, revision 3e). | S0 contract §9 (`:343-381`), D9; `routers/agents.py:2991` (S0 P10). |
| P2 | S1 measures what the Captain plays as numbers (`HeardPhrase`). `compare_attempt(model, attempt)` returns a `Comparison` whose `as_record()` is meant for the take's `measured`. S1 keeps no audio: the capture buffer lives only in the one-shot worker's memory. | S1 contract D5, D9, §9 (`:214-232`). |
| P3 | **No server-side signal says when the browser plays speech.** The browser already has one: `onSpeechEvent` fires `start` and `end` for every utterance. | Absence: S1 §23. `ui/src/audio/voice.ts:59` (`SpeechEventType`), `:92` (`onSpeechEvent`), `:801`, `:804`. |
| P4 | **Dream Step 7g consolidates and archives notes under `notebooks/` only.** It merges entries by Jaccard similarity and moves the rest to `_archived/`. Lesson rounds written to a notebook would look alike and be merged away. | `cognitive/dreaming.py:955` (`list_entries("notebooks/")`), `:1083-1086` (`_archived`, `rename`). |
| P5 | **Nothing removes or archives an entry under `creative/`.** The only rename of a records file is Step 7g's. Archive promotion copies; it never promotes creative work. `RecordsStore` has no delete method. | Section 27, Absence A1. `knowledge/archive_promotion.py:81`. |
| P6 | **Resets.** The default tier (Recommissioning) clears named cognition and identity files. `--full` clears `ship-records`, after snapshotting it into the archive. No tier names an unknown data subdirectory. A tier also clears UUID-named top-level directories. | `__main__.py:2737-2773` (`RESET_TIERS`), `:2759` (`skills.db`), `:2770` (`ship-records`), `:2876-2887` (UUID directories), `:3224-3233` (directory clear), `:3657-3681` (`_snapshot_ship_records`). |
| P7 | **Other deletion paths that could reach audio:** the AttachmentStore reaper sweeps by age and by size cap (only `agent_artifact` is never evicted, and unknown origins become `chat_attachment`); the browser recording reaper deletes `*.webm` under `browser_tool.recording_dir`; erasure unlinks the attachments its episodes name. | `attachments/store.py:16-24`; `attachments/reaper.py:148-228`; `tools/browser/recording_reaper.py:89-119`, `config.py:1463-1471`; `knowledge/erasure.py:222-228`. |
| P8 | **Episodes carry no label or tag field,** and Step 12 archives episodes by activation with no exemption. BF-1018 is the fix for stasis counting as neglect. | `types.py:692-861` (`Episode`: no `tags`, `labels` or `category`); `dreaming.py:1669-1698`; #1927. |
| P9 | **The skill machinery exists.** `SkillRegistry.register_skill` is an upsert. `acquire_skill(agent_id, skill_id, source, proficiency)`, `record_exercise` and `update_proficiency` exist. | `skill_framework.py:613-629`, `:633-644`, `:1178-1194`, `:1374-1419`, `:1457-1512`. |
| P10 | **Skill decay is never run.** `check_decay` has no caller, so `decay_rate_days` does nothing today. | Absence A2. `skill_framework.py:1514-1560`. |
| P11 | **The qualification → proficiency chain is inert.** `QualificationSkillBridge.process_qualification` has no caller. The harness emits `qualification_test_complete`, which nothing consumes. `drill_calendar.py:94` says the chain "fires automatically"; it does not. Both are private on the runtime. | Absence A3. `cognitive/qual_skill_bridge.py:67-143`; `cognitive/qualification.py:404-473`; `runtime.py:1212-1213`, `:3514-3530`. |
| P12 | **The Captain-order route pattern:** `require_crew_scope`, then 403 while no crew-scope token is configured. The HXI sends its bearer token from the page's `token` query parameter. | `routers/agent_stop.py:7-11`, `:52-59`; `credential_store.py:501`; `ui/src/components/sidebar/threadApi.ts:101-104`. |
| P13 | `runtime.data_dir` is the public accessor for the vessel's data directory (`%LOCALAPPDATA%\ProbOS\data` on the Captain's machine). | `runtime.py:2256-2259`; `runtime.py:240`. |
| P14 | The stasis duration is held privately on the runtime; startup already reads it there. | `runtime.py:1598`, `:3096` (revision 2f, A49: was `:3091`); `startup/finalize.py:4269` (was `:4178`). |
| P15 | Startup wiring is `_wire_*` functions called from the async `finalize_startup`. Shutdown is async. | `startup/finalize.py:227-249`, `:4199`, `:4242`; `startup/shutdown.py:874`. |
| P16 | **S1 rev 2 has no sessions.** `HearingControl.muted(agent_id)` is the public mute read (fail closed); a mute kills a listen in flight, which ends at the worker's `captured` line (`end_listen` runs from the `on_captured` callback), and discards its capture. The tool refuses `muted` at its step 4, before any listen. | S1 contract D10, 4c, §8 steps 4-6, table 5b. |
| P17 | **A new `EventType` member must be declared** in `event_persistence.DECLARATIONS` or `probos.events` refuses to import. | `event_persistence.py:44` (`_DURABLE`), `:47` (`DECLARATIONS`), `:82` (`"CONFIG_CHANGED": _DURABLE`); S1 P16. |
| P18 | **What identifies a crew generation:** the vessel instance id, read as `runtime.ontology.get_vessel_identity().instance_id` (`"unknown"` when none is loaded), is the Ship's Archive's `timeline_id`; a tier-2 reset clears it (`ontology_instance_id`). The archive labels an entry from another timeline "not your own memory". The generation numbers are private (`ArchiveStore._generation_numbers`). Agent ids are deployment slot ids, kept across a reset. | `stand_down.py:471-474`; `__main__.py:2763`; `knowledge/archive_store.py:31-36`, `:400`, `:403`, `:427-440`, `:785`; `identity.py:804-812`. |
| P19 | **Nature today is the procedure store only.** `--clean-slate` clears `procedures/`; the skill catalog and the Captain's grants are never cleared; `skills.db` (AD-428 proficiency) is a tier-2 file; AD-1287's execution profiles are not wired in production. **No skill proficiency crosses a reset today**, and nothing re-qualifies a skill when a model changes. | `__main__.py:2759`, `:2890-2907`, `:4141-4174`; AD-1341 S6 contract `:49`; `DECISIONS.md:1195-1196`; `procedure_store.py:107`, `:126` (procedure lineage). |
| P20 | `runtime.records_store`, `runtime.skill_registry` and `runtime.ontology` are public. The agentic run knows its `thread_id` when it builds the offered tools. | `runtime.py:2243`, `:1217`, `:1256`; `cognitive/agentic_dispatch.py:2893` (revision 2f, A43: was `:2767`), `:3762-3785`. |

## 2. Overview

S2 adds one orchestrator and two small general pieces. It reuses S0's and S1's tools, faculties and record unchanged, outside a lesson.

1. **The floor, `probos.audio.floor.AudioFloor`** (general, stdlib, about 120 lines). One lock over "her instrument plays" and "an input is captured", plus a **lease** fed by the HXI's speech-playback signal. Both tools hold it for every call, lesson or not. It is the single owner S1 D13 asked for.
2. **The recordings, `probos.audio.recordings`** (general, stdlib). A `RecordingStore` protocol and `FilesystemRecordingStore`, rooted at `runtime.data_dir / "lesson-recordings"`. Each recording is a WAV plus a JSON sidecar. Only the Captain's route can remove one, and removal leaves a tombstone. Each lesson's directory also holds `lesson.json`, the lesson's durable record (D21).
3. **Two additive wire fields.** A `record_to` field on S1's `listen` request and on S0's `play` request. Each worker writes the WAV itself, at a path the vessel names, after its job succeeds, so audio never crosses the pipe.
4. **The lesson, `probos.skills.violin.lesson`.** A pure state machine (`lesson_state.py`), the record format (`lesson_record.py`), the statistics (`progress.py`) and `LessonService`. The service binds each of her tool calls to a beat. It refuses a call out of turn, reserves the recording path, measures the beat, rewrites the lesson record, and fills the take's reserved fields.
5. **The Captain's routes** (`routers/lessons.py`, plus one signal route in `routers/audio.py`): start, round controls and end; list, play and delete recordings; progress. **The HXI side is S2-H** (section 11), an interface for the HXI lane.
6. **S2b:** (L6a) `violin_by_ear` registered as an acquired skill, Ezri's record created with `source="mentoring"`, exercise recorded per round, and a by-ear qualification run through the harness and the bridge. S2b calls the bridge itself, because nothing else does (P11). (L6b) a passed qualification is written to a nature ledger that no reset tier clears and `--clean-slate` does, so a successor in her slot starts with the skill, re-qualifying first if her model differs (D23).

**Rejected heavier designs (one line each):**
- *A lesson service that drives Ezri's turns* (injecting system prompts into the thread): it needs a new thread-injection path and a third tool. Her two tools plus beat binding are enough, and she stays the actor.
- *A Captain-pushed capture button:* a second way to start capture, and her answer would need a new "read the lesson phrase" tool. Voice plus her `listen_to_sound` already works (S1 §15 step 6). Revisit only if the live lesson measures the wait before playing as a problem (`MEASURE`).
- *Recordings in the AttachmentStore* with a new origin: its size-cap reaper, erasure cascades and content-hash dedupe are deletion and identity semantics that the Captain's rule forbids. Recordings of about 25 MB a round would also crowd its shared cap (P7).
- *WAVs inside Ship's Records:* it is a git repository (`dreaming.py:1088`), so it would bloat it, and `--full` clears it (P6).
- *Samples on the wire:* S1 S-6 and S0's protocol keep audio out of the pipe. The worker writes the file itself.
- *Labelling episodes `creative/music`:* episodes have no label field (P8). Adding one is an episode-schema change in the main lane's memory code, so it is deferred (section 24). The durable label is on the records, where nothing prunes (P5).
- *An episode-prune exemption for lesson episodes:* that would be working around the decay, which is BF-1018's job and the Captain's rule.
- *A background expiry task, a lesson database or a FLAC encoder:* lazy expiry, records and sidecars, and stdlib `wave` are enough.
- *The lesson service subscribing to `hearing_mute_changed`:* a second copy of the mute. `HearingControl.muted()` is read at every beat, start and snapshot (one authority), and S1's DURABLE event already timestamps every mute.
- *Promoting lesson records into the Ship's Archive as culture:* a new archive source kind with its review and veto flow, and every crew would read violin rounds through the Oracle. `lesson.json` beside the recordings survives every tier, and the label is applied where lessons are read (D21). Considered, deferred.
- *Taking `skills.db` out of the reset tier:* every skill's proficiency would become nature without evidence, against the rule that only proven skills cross (P19). L6b carries only a passed qualification.

## 3. Decisions

| # | Decision | Reason |
|---|---|---|
| D1 | **The shape of the lesson service.** `LessonService` lives in `probos.skills.violin.lesson` and owns all lesson state in memory: at most one open lesson ship-wide, bound to one agent and one DM thread. The pure `LessonMachine` (`lesson_state.py`) holds the transitions. The service rewrites the lesson record in full on every transition, so the record is the durable projection, and the record is the authority after a restart. **Revision 2:** the authority is `<root>/<lesson_id>/lesson.json`, written first; the Ship's Records entry is rendered from the same state right after it (D21). The records store is `runtime.records_store` (P20). **Ranked:** (1) this; (2) Captain-pushed capture (rejected, §2); (3) a turn-driving service (rejected). | Her tools are hers. The service only binds, orders, measures and records. One open lesson matches one instrument and one input. |
| D2 | **Starting and ending (revision 2: no session).** The Captain clicks **Start lesson** in the HXI (S2-H), choosing a phrase label (for example "Twinkle, phrase 1") and whether to check retention first (on by default). **Starting opens nothing and ending closes nothing:** S1 has no session (P16). **If her hearing is muted, start is refused** with 409 `hearing_muted` and the sentence "Hearing is muted for <callsign>. Unmute it in the HXI to start a lesson; the lesson service never unmutes it." The service never calls `set_muted`. During a lesson he speaks to her as usual ("Ezri, listen", "Your turn"). The HXI also offers **Skip retention check**, **Next round** (closes the current round early) and **End lesson**. A lesson also ends on idle expiry (`lessons.idle_minutes`, without a beat), on `lessons.max_minutes` from its start (both checked lazily), or at a restart (reconciled at the next start). **A mute never ends a lesson; it pauses it (D20).** | His click is the consent to recording: hearing is on by default, but **audio is recorded only inside a lesson he started, and only while unmuted** (D20), so hearing never becomes ambient recording. The mute is his, and only his HXI control changes it (S1 5a-4). |
| D3 | **The state machine** (section 4): `retention_check` → `awaiting_phrase` → `awaiting_attempt` → `awaiting_model` → `awaiting_retry` → `awaiting_phrase` (next round), and `closed`. A call out of turn is refused with a plain sentence saying what comes next. A play mid-phrase is never interrupted. | The four beats exactly (#1935 decision 4); no correction mid-phrase. |
| D4 | **The measure is her note events against what he played.** Each answer is `compare_attempt(heard_model, her_phrase.notes)`. Her notes are what she chose, and the instrument renders them exactly. **A right note's cents figure is his intonation, not hers,** so the headline pitch measure is wrong or missed notes (a semitone mismatch). Cents are kept, labelled as including his intonation. | The Captain's blind spot (her synthesizer is exact by construction). Comparing her render's audio would measure SWAM, not her ear. |
| D5 | **The statistic for progress** (section 6): for each lesson on a phrase, the **round-1 attempt** (heard once, answered once, before any correction) gives `note_errors` (wrong, missed and extra notes) and `median_abs_onset_ms`. Progress compares the first and the last lesson, reports the whole series, and gives a direction word. The retention check is a second series, from lesson 2 on. | The same stimulus each session isolates reproduction by ear. Medians resist one misaligned note, and integers read plainly. Three points give a direction, not a trend, and the output says so. |
| D6 | **Recording capture.** An optional `record_to` (an absolute `.wav` path whose file name matches the recording-id pattern) goes on S1's `listen` request and S0's `play` request. **Hearing** writes the captured channel (mono, capture rate, PCM 24-bit) **after the analysis succeeds and before the reply line**: to `<path>.part`, fsync, then `os.replace`. **The music host** writes the rendered buffer exactly as it sent it to the device (the click and the peak cap included; stereo; device rate; PCM 24-bit) **after a complete `played`**, before the reply. **In shared mode (S0 rev 3a)** Windows mixes that buffer with her spoken voice on `Analog (3+4)`; the WAV is the instrument alone, which is what he heard whenever the floor kept her voice off the phrase (D10; the grant's `tts` field says when it did not). Both use stdlib `wave` and numpy, which the venvs already have. Each reply gains `recording: null \| {"path", "frames", "sample_rate", "channels", "bytes"} \| {"error", "detail"}`. A failed write never fails the job. | No samples on the pipe; no new dependency; no GPL import into ProbOS (ProbOS only reads the finished file). Writing after success means a kill keeps nothing (S1 D10's discard holds) and a cancelled play keeps nothing. |
| D7 | **When a file becomes a recording:** when `RecordingStore.commit` writes its sidecar. The service commits only a file a worker's reply reported. **On every result other than `heard` with an `ok` outcome reporting a `RecordingWritten` at the reserved path** (all refusals, `muted_while_listening`, `failed`, `nothing_heard`; a `nothing_heard` result does not take the beat), **or when `HearingControl.muted(agent_id)` reads True as `complete_listen` runs** (a mute that landed after `captured`, P16), it calls `discard_uncommitted`, which removes a `.part` or a sidecar-less file at that reserved path: the Captain muted, or the job was killed. **If the file cannot be removed (a Windows lock), it creates a `<recording_id>.discard` marker (under its final name: existence is the intent, and a rename would open a window; revision 2b) and answers `discard_pending`; `reconcile` and `list_recordings` finish the unlink and then remove the marker, and a marked file is never adopted (revision 2a: a muted or declined capture must never become a kept recording).** A listen that did not complete unmuted is never committed (D20). **After a crash** (no reply seen), the next start's reconcile **adopts** an unmarked sidecar-less WAV (beat `null`, "kept; its beat did not complete") and removes `.part` files. **If the capture cannot be removed and no discard marker can be created, `discard_uncommitted` raises; the capture stays, and a later process adopts it as "kept; its beat did not complete". The Captain sees it in the unfiltered list and can delete it (revision 2b, A8).** Nothing else ever removes a file. | The Captain's retention rule, with S1 D10's discard-on-mute kept exactly. |
| D8 | **Storage:** `runtime.data_dir / lessons.recordings_dir` (default `lesson-recordings`), laid out as `<root>/<lesson_id>/<recording_id>.wav` plus `<recording_id>.json`. Ids: `lesson-YYYYMMDDTHHMMSSZ-<8 hex>` and `rec-YYYYMMDDTHHMMSSZ-<8 hex>`. The config validator refuses a name that is not one lowercase path segment, or that looks like a UUID. **Records never hold a path, only ids.** | P6 (no reset tier names it, and no top-level UUID); P13. |
| D9 | **Removal is the Captain's only.** `POST /api/lessons/recordings/delete` uses the Captain-order gate (P12: `require_crew_scope`, then 403 with no token configured) and needs `"confirmed": true`. It accepts at most 50 ids. Order per id: **tombstone the sidecar** (`removed_by_captain_at`; `sha256`, `bytes` and `seconds` kept), then unlink the WAV. A Windows file lock leaves `pending_unlink`, retried at the next list or start. Then the lesson record and the take record are marked `removed`, with `removed_note: "removed by the Captain on <local date>"`, and the figures stay. **No agent tool, and no module outside `routers/lessons.py` → `LessonService.remove_recordings`, calls `remove_by_captain`** (AST test). | The Captain's retention answer (comment 7259414669); the standing rule that no agent deletes memory. |
| D10 | **The floor (section 8).** `AudioFloor.hold(kind, agent_id=)`: kinds `play` and `capture`. A second hold anywhere is refused at once with `busy` (no queue: S0 D13). A hold waits while a speech lease is active, for up to `lessons.tts_wait_seconds` (20). Then it proceeds and records `tts: "lease_timed_out"`. A speech start arriving during a hold is recorded on that grant (`tts_started_during: true`). It is wired whenever `music` or `hearing` is enabled. Both tools hold it, so the residual race of S1 D13 closes. **Shared mode (S0 rev 3a):** her voice and her instrument now share his headphones, so the `play` wait is what keeps her speech from sounding over her phrase in his ears; the `capture` wait keeps it from sounding over his playing. Neither changes what the pickup hears (a direct electric-violin input; S1 G-H7 measures it). | S1 D13 named the lesson service as the owner (S1 R10 records the floor). The lock has to serialise the tools outside lessons too, so it is a faculty-level object, and the lesson service drives it. |
| D11 | **The speech-playback signal.** The HXI posts each utterance's `start` and `end` to `POST /api/audio/tts-playback`: `{"agent_id", "utterance_id", "state", "expected_s"}`. A lease runs from `start` until `end`, or until `expected_s + 2 s` (30 s when `expected_s` is null, at most 90 s). **If no signal ever arrives** (an old HXI, a closed tab), holds proceed at once, and the lesson record says `tts_signal: "none_seen"`. Headphones keep her voice out of the pickup (S1 G-H7, now with her voice on the same headphones). **S2-H also defers starting speech while any hearing capture is listening (`hearing_listening_changed.listening` is true), lesson or not (revision 2c, A19).** A speech start during her phrase is not deferred (the HXI has no play signal); it is recorded on the grant (`tts_started_during: true`) and shown beside that beat. | One contract for both sides. It degrades to a stated fact, never a hang. |
| D12 | **Binding a call to a beat.** Each tool calls `lessons.begin_beat(agent_id, thread_id, kind)` → `None` (no lesson: S0 or S1 behaviour, byte for byte), a `LessonRefusal` (`out_of_turn`, `lesson_elsewhere`, `lesson_closed`, `hearing_muted`), or a `BeatTicket` (lesson id, round, beat, reservation). After its job it calls `complete_listen` or `complete_play`, and adds the returned `lesson` block to its result. **The tool descriptions do not change.** The guidance arrives in the result's `lesson.next` sentence, and while a lesson is open in the run's conversation, in a service-written offer note (D22). | No new tool. S0's and S1's pinned descriptions and tests stand. |
| D13 | **The verdict** stays S0's mechanism. The **retry** take's bound messages are the round's verdict. The attempt take's bound messages are his correction remarks. The lesson record references those take ids, and the verbatim text stays in the take record, its single authority. **Binding after a restart** is still S0 follow-up 7: a pending verdict lost to a restart shows `none`, with the reason. | One authority for the Captain's words. |
| D14 | **The record** (section 5): one lesson record per lesson, `creative/{callsign}/music-lesson-{stamp}-{lesson8}.md`, format `probos.music.lesson` v1, published through `CreativeOutputWriter` (tags `creative`, `music`, `violin_by_ear`). Each beat rewrites it in place. **Nothing goes to her notebook** (P4). Takes keep format v1: `round`, `session`, `measured` and `recording` are filled inside a lesson and stay null outside one. | P4 and P5: `creative/` is never consolidated or archived. Optional fields need no version bump (S0 §9). |
| D15 | **The start-of-session check** (section 12): retention integrity (her records parse; every recording is present or tombstoned), the previous lesson on this phrase, and whether a stasis lies between. It is reported in the start response, the HXI banner, a WARNING log and the lesson record. **A failure never blocks or repairs:** the lesson starts if he continues, and the record carries the finding. | Honest, and never reconstructs. |
| D16 | **Lesson memory survival.** Records and recordings survive a restart, a stasis and every reset tier. `--full` snapshots Ship's Records first and clears it; each lesson's `lesson.json` and its recordings stay, because the recordings directory is never cleared (P5, P6; D21). Tests G1 and G2 need no BF-1018. **Episodes are her nurture.** They decay under BF-1018's clock like every episode, and test G3 is `WAITS-BF1018`. | The Captain's rule ("never work around the decay"); P8. |
| D17 | **Honest labelling.** Lesson heading: "<callsign>, playing a synthesizer voice: lesson …". Sidecar `label`: "The Captain's violin" or "<callsign>, playing a synthesizer voice". The HXI shows those labels. The demo plays the stored files, which are what played. | #1935 decision 9; Ezri's point 1. |
| D18 | **No shutdown write.** Shutdown leaves the lesson in memory to die. The next start's reconcile closes any `open` lesson record with `ended_by: "restart"`. | One path for a clean stop and a crash. A records write during shutdown would race the store's own stop (P15). |
| D19 | **S2b: the skill** (section 13). `decay_rate_days=90`, deliberately. `check_decay` never runs today (P10), so the value is only a safeguard for when decay is wired. It counts wall-clock time (stasis included), which is reported to BF-1018 and not worked around. The qualification measures **by-ear attempts only**: round-1 and later attempts, each after hearing his phrase once. The bridge is called explicitly through two new public read-only runtime properties. | P10; P11; the Captain's blind spot. |
| D20 | **A mute pauses the lesson (revision 2).** The service reads `HearingControl.muted(agent_id)` (P16) at every `begin_beat`, `complete_listen`, start, route call and `status` GET; it keeps no copy and subscribes to nothing. **While muted:** `begin_beat` refuses both kinds with `hearing_muted` ("The Captain has muted hearing, so the lesson is paused: nothing is listened to or recorded until he unmutes it. The lesson resumes where it stopped."), so her phrases in the lesson are refused too and no file of either kind is reserved; the state, the round and the beat are unchanged. **A mute mid-listen:** S1 kills the worker and discards the capture; `complete_listen` sees `muted` and discards the reservation; the round's `events` gains `{"status": "muted_while_listening", "beat", "recording": null}`; the state is unchanged, so on unmute the same beat is retried (he plays again). **A mute after `captured`:** S1's latch discards the numbers (`muted_while_listening`): a mute at any point before `finish_listen` sets the latch, and an unmute never clears it (`control.py:13-15`, `:208-216`), so `settle` answers `muted_while_listening` (`hearing_tool.py:269-270`). A mute landing after `finish_listen` and before `complete_listen` takes its lock is caught by the re-read; her result already holds the numbers, and the lesson neither keeps nor uses them. **On unmute:** the next beat proceeds; nothing replays automatically. **The record:** `pauses: [{"seen_at", "beat", "seen_by": "begin_beat\|complete_listen\|start\|status"}]`, one entry per first observation of each mute (the exact times are S1's DURABLE `hearing_mute_changed`). Idle and max expiry still run while paused. **One stated limit (revision 2b, A8):** if a capture the mute makes the service discard cannot be removed and no discard marker can be created (D7's double fault), `discard_uncommitted` raises, the capture stays, and a later process adopts it as "kept; its beat did not complete"; the Captain sees it in the unfiltered list and can delete it. | Ending on mute would make the privacy control cost the Captain his lesson; a pause costs nothing and records nothing. One authority for the mute (S1 5a-2). "A recording exists only if a listen completed unmuted inside a lesson" holds by construction: the check is at completion, inside the service's lock, before `commit`. |
| D21 | **Lesson history is culture (revision 2; the Captain's answer 2).** (1) **Generation:** every lesson record and sidecar carries `timeline_id`, the vessel instance id at start (P18); `"unknown"` or empty is stored as `null` with a WARNING, and the start banner shows "crew not attributed". (2) **Durability:** the lesson's JSON (§5) is written to `<root>/<lesson_id>/lesson.json` (`.tmp`, fsync, `os.replace`) before the Ship's Records entry is rewritten, so the history survives `--full` with its recordings; `lesson.json` is the authority for progress, lists and reconcile, and the Ship's Records entry is its readable publication. (3) **The label:** a lesson whose `timeline_id` differs from the current one, or is null, is an earlier crew's: the Lessons tab shows it under "Earlier crews' lessons (records, not her memories)", each row labelled "<callsign> of an earlier crew"; the static heading of every record says "a lesson record of the crew of timeline <first 8 of id>: a record, not a memory". (4) **Never mixed:** progress (§6), the retention check and the qualification read **only the current timeline's lessons**; progress for a new crew starts from its own first lesson, and `GET /progress?timeline=all` returns each crew's series separately, never joined. (5) **What she is told:** at a lesson start with no current-crew lesson on the phrase but an earlier crew's, her first `lesson.next` says "An earlier crew's <callsign> had N lessons on '<label>', the last on <date>. Those are records of an earlier crew, not your memories; this is your first lesson on it." Retention is `not_applicable` ("first lesson of this crew"). Recordings follow the retention answer: kept until the Captain deletes them, whichever crew made them. | The archive's own rule: an entry from another timeline is never the reader's memory (`archive_store.py:427-440`). A successor did not learn the phrase, so a retention check against an earlier crew's lesson would measure nothing she knew. |
| D22 | **Ezri is told that lessons are recorded (revision 2; S1's disclosure rule).** The rule S1 followed (#1123 rule 1, a service-written notice; `tests/trials/catalog.py:100-101`; S1 table 5b): her situation is never hidden, and she is told by the service, not by inference. S1 already tells her on every run whether hearing is on or muted and whether the input was read. **S2 adds the one fact S1 cannot know: inside a lesson, what she hears and plays is recorded and kept.** (1) **At offer:** while a lesson is open for her in the run's conversation, both `listen_to_sound` and `play_synth_phrase` carry `LESSON_OPEN_NOTE`, appended through S1's `_append_offer_note` (S1 5b): " A lesson the Captain started is open in this conversation. During it, his instrument input that you listen to and the phrases you play are recorded, and the recordings are kept until the Captain deletes them; the lesson record keeps the measured figures." While paused, `LESSON_PAUSED_NOTE` replaces it: " A lesson the Captain started is open in this conversation and paused, because he muted hearing: nothing is listened to or recorded until he unmutes it." (2) **In every `lesson` block:** `"records_audio": true`, `"recorded": true\|false` for this call, and the pinned `"recording_note"` (the same sentence). (3) A successor is told about earlier crews' lessons (D21-5). Nothing scores her on any of it (rule 2). | Disclosure before the act, not after: the offer note reaches her before she calls the tool. The same mechanism as S1's (P18 there), so no new path. Every note and message is checked against `_CAPABILITY_GAP_RE` as S1's are. |
| D23 | **The proven skill as nature (L6b; the Captain's answer 1).** Existing rules (P19; the AD-1341 amendment of 2026-10-16): only skills proven with evidence become nature; nature carries no label for the agent; provenance stays in its lineage for the Captain, the Counselor and audit; a clean slate clears it; an inherited skill re-qualifies when the model changes. **No skill proficiency crosses a reset today,** so L6b adds the smallest carrier: `probos.skills.nature.SkillNatureLedger`, an append-only JSON-lines file `<data_dir>/skill-nature/ledger.jsonl` (no reset tier names it; `--clean-slate` clears it with `procedures/`). Rows are written only when the by-ear qualification **passes**, and read only when a successor is commissioned. Section 13 has the rows, the model check and the reset edit. | The Captain's answer, under the rules as recorded; nothing becomes nature without a passed qualification, and a clean slate stays complete. |
| D-L3b-1 | **`recording` on `ListenReply` (revision 2f).** `recording` goes on `ListenReply` as its **last** field, and S1's one field-set pin (`test_reply_carries_no_samples`, `test_ad1378_s1_protocol.py:383-385`) is updated with a comment (A33, A35). | Keeping it separate would mean decoding the reply twice or adding a new outcome type. |
| D-L3b-2 | **The hearing worker writes with stdlib `wave` (revision 2f).** It uses the shared `_pcm24_bytes(np, samples)`, not soundfile, so both workers write identical PCM and Z26 can test it (A32). | One helper, two copies, one test. |
| D-L4-1 | **The hook types go in `tools/lesson_port.py` (revision 2f).** `BeatTicket`, `LessonRefusal`, `LessonFeedback` and the `LessonPort` Protocol live there, because S1's boundary test refuses `hearing_tool.py` importing `probos.skills.violin` (A38). | The tools depend on a port, not on the skill. |
| D-L4-2 | **S1's read-spy pin is extended by two names (revision 2f).** `test_writes_nothing` allows `"lessons", "audio_floor"`, with a comment, since every hook must read `runtime.lessons` (A42). | The hook reads; it never writes from the tool. |

### Section 0: Event Types

Insert after S1's hearing block in `src/probos/events.py` (S1 Section 0 puts it after `CREATIVE_SKILL_AFFINITY_QUERIED`, `:486`):
```python
    # ── Lessons (AD-1378 S2) ───────────────────────────────────────
    LESSON_CHANGED = "lesson_changed"  # AD-1378 S2
    LESSON_RECORDINGS_REMOVED = "lesson_recordings_removed"  # AD-1378 S2
```
**Declare both** in `src/probos/event_persistence.py` `DECLARATIONS` (`:47`), after S1's two hearing lines (which follow `"CONFIG_CHANGED": _DURABLE,` at `:82`), with the comment `# AD-1378 S2: when a lesson the Captain started was open, and each recording he removed`:
```python
    "LESSON_CHANGED": _DURABLE,
    "LESSON_RECORDINGS_REMOVED": _DURABLE,
```
DURABLE because "when was I being recorded, and what did I delete?" is a privacy and audit question; the payloads hold ids, labels and times, never audio or paths. Without the declaration `probos.events` refuses to import (P17).
**Event-count pins (revision 2f, A46).** Insert the two members after `events.py:490`, and the declarations after `event_persistence.py:85`. `test_ad1195_durable_event_seam.py:331-335`: 392→**394**, routed 32→**34**, `(34, 360)`, durable 40→**42**. `test_ad1195_durable_producers.py`: add two rows to `_PRODUCER_FILES` after `:72`, `"LESSON_CHANGED": ("skills/violin/lesson.py",)` and `"LESSON_RECORDINGS_REMOVED": ("skills/violin/lesson.py",)`; `:166` →34, `:176` →42. The service's injected `self._emit(EventType.X, …)` satisfies PROD-1 (`:148-158`: the callee contains "emit"). `test_ad1195_eventlog_pair_freeze.py:515` →34. `test_ad1195_event_persistence_contract.py:465` → `(394, 46, 348)`, `:523` →34, `:601` →394. The numbers at `:623` and `:1256-1258` are queue counts, not event counts; leave them.
- `lesson_changed`: `{"lesson_id", "agent_id", "thread_id", "timeline_id", "phrase_key", "status": "open" | "closed", "state", "round", "paused": null | "hearing_muted", "records_audio": true, "ended_by": null | "captain" | "expired" | "restart"}`. `paused` is the mute as read when the event is built; the service emits nothing at a mute (D20), so S2-H also follows S1's `hearing_mute_changed` for the lesson's agent (§11).
- `lesson_recordings_removed`: `{"recording_ids": [...], "removed_at", "lesson_ids": [...]}`.
Only `LessonService` emits them, through `runtime.emit_event` (`runtime.py:2051`), always from the event-loop thread (S1 P17). Routes emit nothing.

## 4. The state machine (`probos.skills.violin.lesson_state`, pure, stdlib only)

`LessonMachine(lesson_id, *, retention: bool, phrase_label: str | None = None)` with `state`, `round`, and `apply(event) -> Transition | Refusal`. It is deterministic, and it is clocked by the caller. (Revision 2a: `phrase_label` fills the retention sentence's `<phrase>` slot, below.)

| State | Allowed | Effect | Refused (sentence in `lesson.next`) |
|---|---|---|---|
| `retention_check` (only if a previous lesson on this phrase exists and the box was on) | `play_ok` | measured against the previous lesson's last model (or its last phrase if no model was heard); → `awaiting_phrase`, round 1 | `listen`: "First play '<phrase>' from memory, as you learned it last time (the retention check). The Captain can skip it." |
| | `captain_skip_retention` | retention `skipped`; → `awaiting_phrase` | |
| `awaiting_phrase` | `listen_ok` with at least one note | beat 1 stored; → `awaiting_attempt` | `play`: "It's the Captain's turn to play the phrase. Listen first." |
| `awaiting_attempt` | `play_ok` | beat 2 stored and measured against beat 1; → `awaiting_model` | |
| | `listen_ok` | **he repeats the phrase**: beat 1 replaced, `phrase.repeats += 1`, the earlier capture kept in `phrase.earlier` | |
| `awaiting_model` | `listen_ok` | beat 3 stored; the comparison of attempt and model goes into her listen result; → `awaiting_retry` | `play`: "The Captain plays the correction next. Listen first." |
| `awaiting_retry` | `play_ok` | beat 4 stored and measured against beat 3; round complete; → `awaiting_phrase`, round + 1 | |
| | `listen_ok` | **he repeats the correction**: as for beat 1 | |
| any open state | `captain_next_round` | round closed `completed: false, closed_by: "captain"`; → `awaiting_phrase` | |
| any open state | `captain_end`, `expired`, `restart` | → `closed` with `ended_by`; an open round is closed `closed_by: "lesson_end"` | every call: `lesson_closed` (S0 or S1 behaviour resumes on the next lesson-free call) |
| any open state, **while muted** (D20) | `captain_end`, `expired`, `captain_next_round`, `captain_skip_retention` | as above | `listen` and `play`: `hearing_muted` (the D20 sentence); state, round and beat unchanged |

**The pause is not a state.** It is the mute, read from `HearingControl` (D20), so the machine stays pure and the transitions above are unchanged; the service checks the mute before it asks the machine.
**The pinned sentences** (revision 2a; `lesson_state.NEXT_SENTENCES`, one per state). Each is checked against `_CAPABILITY_GAP_RE` (`cognitive/decomposer.py:52-59`) and none claims a capability or says "playing the violin":
- `retention_check`: "First play <phrase> from memory, as you learned it last time (the retention check). The Captain can skip it."
- `awaiting_phrase`: "It's the Captain's turn to play the phrase. Listen first."
- `awaiting_attempt`: "The Captain has played the phrase. Now play the whole phrase back, as you heard it."
- `awaiting_model`: "The Captain plays the correction next. Listen first."
- `awaiting_retry`: "The Captain has played the correction. Now play the whole phrase again, with his correction."
- `closed`: "This lesson has ended, so nothing more is recorded in it."

`<phrase>` above is the slot: it becomes `'<label>'` (the label in single quotes) when the machine has a `phrase_label` and `the phrase` (no quotes) when it has none. **No sentence a call can return carries an unfilled `<...>` slot** (a test over every state, with and without a label). Whether *this* call was recorded is the per-call `recorded` field (D22-2), never the sentence.
**Failures change no state.** `listen_failed(status)`, `nothing_heard`, `muted_while_listening` and `play_failed(status)` append `{"at", "beat", "status", "reason", "recording": ref | null}` to the round's `events`, and the tool answers as S0 or S1 would, plus `lesson.next` (unchanged). Timeout, device, host, silent, busy and mute outcomes all follow this one rule.
**Multiple heard phrases:** the beat uses the first phrase and records `extra_phrases: n`.
**Interruption:** speaking during her phrase changes nothing (the phrase plays whole). His **End lesson** during her play lets the play finish and records it, then closes. **His End lesson during a listen** lets the listen finish (S1 has no session to close); `complete_listen` finds the lesson closed, discards the reservation, and the result's `lesson` block says the lesson had ended, so nothing is kept. **His mute during a listen** kills it (S1 D10) and the lesson pauses (D20).
**The Captain leaving:** the lesson expires after `idle_minutes` without a beat, or `max_minutes` after its start (checked on every `begin_beat`, route call and `status` GET), and a restart is reconciled (D18). Hearing itself stays on until he mutes it (S1); only the lesson ends, so nothing more is recorded.
**Another thread:** a call from her other threads during a lesson gets `lesson_elsewhere` ("A lesson is running in another conversation."). Another agent's call gets the floor's `busy`.

## 5. The records

**The lesson record** (`creative/{callsign}/music-lesson-{YYYYMMDDTHHMMSSZ}-{lesson_id[-8:]}.md`; `CreativeOutputWriter.publish(callsign, slug, content, medium="music", skill_id="violin_by_ear")`). Each beat rewrites it in place from the in-memory state (idempotent). The same state is first written as `<root>/<lesson_id>/lesson.json` (the JSON block alone; D21), the authority. Content: the heading `# <callsign>, playing a synthesizer voice: lesson <local date>, <phrase label>`, a framing line ("A lesson record of the crew of timeline <first 8 of timeline_id, or "not attributed">: a record, not a memory."), a table of rounds (round, note errors of attempt and retry, median onset error, verdict status), then one fenced `json` block:
```json
{"format": "probos.music.lesson", "v": 1, "label": "creative/music", "skill": "violin_by_ear",
 "framing": "<callsign>, playing a synthesizer voice",
 "lesson_id": "lesson-…", "agent_id": "…", "agent_type": "counselor", "callsign": "Ezri", "thread_id": "…",
 "phrase_key": "twinkle-1", "phrase_label": "Twinkle, phrase 1",
 "started_at": "ISO-8601Z", "ended_at": null, "status": "open|closed",
 "ended_by": null, "state": "awaiting_phrase", "timeline_id": "<vessel instance id> | null",
 "pauses": [{"seen_at", "beat", "seen_by"}],
 "tts_signal": "seen|none_seen",
 "start_check": {"…": "section 12"},
 "retention": null | {"status": "measured|skipped|not_applicable|pending", "previous_lesson_id": "…",
                      "against": {"lesson_id", "round", "beat": "model|phrase"}, "given": "phrase label only",
                      "take_id": "…", "notes": [{"pitch", "start_s", "dur_s"}], "measured": {"…": "below"},
                      "recording": {"…": "ref"}},
 "rounds": [{"round": 1, "started_at", "ended_at", "completed": true, "closed_by": "retry|captain|lesson_end",
   "phrase": {"listen_id", "heard": [{"note", "midi", "cents", "pitch_hz", "start_s", "dur_s", "level_dbfs", "onset"}],
              "measured_with": {"…": "S1 §8"}, "window": {"captured_s", "waited_s", "clipped", "overflows"},
              "floor": {"tts": "idle|lease_timed_out|no_signal", "tts_started_during": false},
              "recording": {"…": "ref"}, "repeats": 0, "earlier": [], "extra_phrases": 0},
   "attempt": {"take_id", "record": "creative/…/music-take-….md", "notes": [{"pitch", "start_s", "dur_s"}],
               "measured": {"…": "below"}, "recording": {"…": "ref"}, "remarks_take_id": "<the attempt take>"},
   "model": {"…": "as phrase", "attempt_vs_model": {"…": "measured"}},
   "retry": {"take_id", "record", "notes", "measured", "recording"},
   "verdict": {"take_id": "<the retry take>", "status": "pending|bound|none"},
   "events": []}],
 "summary": {"rounds_completed": 1, "first_attempt": {"…": "stats"}, "best_retry": {"…": "stats"}}}
```
**The `measured` block** (each answer; the same object goes into the take's `measured`):
```json
{"against": {"lesson_id", "round", "beat": "phrase|model", "listen_id"},
 "method": "probos.audio.hearing.compare v1",
 "comparison": "<Comparison.as_record(), unchanged>",
 "stats": {"n_model", "wrong_notes", "missed", "extra", "note_errors", "note_accuracy",
           "median_abs_onset_ms", "max_abs_onset_ms", "tempo_ratio", "median_abs_ioi_error_pct",
           "median_abs_cents_incl_captain_intonation"},
 "note": "Her notes are exact pitches. A cents figure on a right note is the Captain's intonation, not her error."}
```
**The `recording` ref** (lesson record and take record alike; never a path):
`{"recording_id", "kind": "captain_instrument|agent_synth", "seconds", "sha256", "status": "kept|not_kept|removed|pending_unlink", "reason": null, "removed_by_captain_at": null, "removed_note": null}`. `not_kept` carries the worker's write error.
**Never a path (revision 2a, Z20):** the worker's error text and every `detail` pass a scrub before the 300-character cap. Three rules replace a quoted name with a separator, a drive path (`C:\`) or UNC path, and an absolute POSIX path with `<path>`; a **fourth rule, applied last, replaces any whitespace-delimited token that contains `\` or `/` with `<path>`**, so a relative `lesson-recordings/lesson-.../rec-....wav` and a path that contains spaces leave nothing of the location (a path with spaces becomes several `<path>` tokens; that is accepted). `<path>` holds no separator, so an earlier replacement is not touched again. Tests: a drive path containing a space, a relative path, a UNC path.
**The take** (S0's `probos.music.take` v1): inside a lesson, `round` = `{"lesson_id", "round", "beat": "retention|attempt|retry"}`, `session` = `lesson_id`, `measured` and `recording` as above. Outside a lesson they stay null, and S0's guard "always writes `recording: null`" holds there. `PracticeRecordService.close_take` gains one keyword, `lesson: TakeLessonFields | None = None`, plus `mark_recording_removed(record_path, recording_id, *, at, note)`. Nothing else in S0's service changes.
**The sidecar** (`<recording_id>.json`, format `probos.audio.recording` v1): `recording_id`, `lesson_id`, `round`, `beat` (`phrase|model|attempt|retry|retention|null`), `kind`, `agent_id`, `callsign`, `timeline_id`, `label`, `created_at`, `sample_rate`, `channels`, `frames`, `seconds`, `sample_format: "pcm_s24le"`, `bytes`, `sha256`, `source` (hearing: `input_label`, `channel`; synth: `instrument`, `state_sha256`, `take_id`), `note`, `removed_by_captain_at`, `pending_unlink`.

## 6. Progress across sessions (`probos.skills.violin.progress`, pure)

- `lesson_stats(model_notes, attempt_notes, comparison) -> dict`:
  - `wrong_notes`: matched pairs whose `attempt.pitch != model.midi`;
  - `note_errors = wrong_notes + len(missed) + len(extra)`;
  - `note_accuracy = (n_model - wrong_notes - missed) / n_model`;
  - `median_abs_onset_ms` and `max_abs_onset_ms`, from `summary`;
  - `tempo_ratio`: her first-to-last matched onset span over his;
  - `median_abs_ioi_error_pct`: the inter-onset intervals of the matched pairs, each normalised by its own phrase's mean, then the median absolute difference in percent. This is a rhythm figure that ignores tempo.
  - `median_abs_cents_incl_captain_intonation`: from `summary`.
  - Empty model → all null.
- `progress(lessons, *, phrase_key, timeline_id) -> dict`: for the agent's closed **and** open lessons on that key **of that timeline only** (D21; a null `timeline_id` is its own series, "not attributed", never joined to another), oldest first, one row each: `lesson_id`, local date, `first_attempt` stats (round 1's attempt, or null), `retention` stats (or null), `rounds_completed`, `clean_retries` (retries with `note_errors == 0`), `stasis_before` (section 12). Plus `direction` for `note_errors`, `median_abs_onset_ms` and `retention_note_errors`, each one of:
  - `fell` or `rose`: the last value is lower or higher than the first;
  - `unchanged`: for onsets, within `ONSET_SAME_MS = 25`, S1's onset error on a re-bowed attack;
  - `insufficient`: fewer than two values.
  The fixed `caveat` reads: "Each row is one lesson. With three lessons this is a direction, not a trend; the figures are as measured, not adjusted."
- **The route's two forms (revision 2c, A17):** `progress()` returns one series. `timeline=current` answers it as `{"timeline_id", "crew", "phrase_key", "rows", "direction", "caveat"}`; `timeline=all` answers `{"phrase_key", "series": [<series>, ...]}`, one series per timeline, each carrying its `crew`, never joined.
- **No edit path:** `GET /api/lessons/progress` reads the `lesson.json` files and computes. It writes nothing and stores no summary. Ship's Records is a git repository, so any hand edit of a record shows in its history. A test asserts that recomputing the stats from a record's stored notes gives its stored `stats`.

## 7. Recording capture and storage

**Hearing wire v1, additive** (S1 §6). Request: `"record_to": "<absolute path>"`, **omitted when there is none** (revision 2e, A30: S1's worker requires every key in `_REQUEST_KEYS`, `hearing_worker.py:144` and `:506-511`, so L3b adds `record_to` as an optional key, as A23 does for S0, and the client omits it when None). The worker refuses `bad_request` when:
- the path is relative;
- it does not end in `.wav`;
- the name does not match `^rec-\d{8}T\d{6}Z-[0-9a-f]{8}\.wav$`;
- the parent directory is missing;
- the file or its `.part` exists.
**The hearing worker (L3b; revision 2f, A31, A32).** Add `_OPTIONAL_REQUEST_KEYS = ("record_to",)` after `_REQUEST_KEYS` (`hearing_worker.py:144`). The unknown-key check at `:507` becomes `if key not in _REQUEST_KEYS and key not in _OPTIONAL_REQUEST_KEYS:`. `parse_request` adds `"record_to"` to its returned dict **only when the request has it**, checked by a new `check_record_to(value, request_id)` that raises `RequestError` for each refusal above; `test_request_parses_exactly_one_listen` (`test_ad1378_s1_worker.py:899-903`) pins the dict exactly, so the key must not appear when absent. In `listen()` (`:1507`), `line = encode_line(build_reply(` becomes `body = build_reply(` … `line = encode_line(body)`; in the `else:` at `:1522`, before `writer.send_line(line)`, when `request.get("record_to")` is set the worker sets `body["recording"] = write_recording(request["record_to"], recording.samples, recording.sample_rate)` and re-encodes (if that encode raises, it unlinks the file and sends the refusal). The device is already closed in the `finally` at `:1477-1478`, and the samples are `recording.samples` (`:1004`). **`write_recording` uses stdlib `wave` with `_pcm24_bytes(np, samples)` (A27), importing numpy inside the function** (`test_worker_imports_no_probos_and_only_stdlib_at_module_level`, `:367-377`, still holds). Sequence: `.part` opened `"xb"`, fsync, `os.replace`. It returns `{"path", "frames", "sample_rate", "channels": 1, "bytes"}`, or `{"error": "write_failed", "detail": ≤ 300}` after unlinking the `.part`. **It does not reuse `write_clip`** (`:1304-1308`, soundfile), so that Z26 compares two copies of one helper (D-L3b-2). Writing in the worker keeps S1's guarantee that no audio crosses the pipe: the reply line carries only a path and four integers, and the G-rule (`test_ad1378_s1_boundaries.py:86-99`) scans `src/` only.
**The hearing protocol and listener (L3b; revision 2f, A33, A34).** `encode_listen(*, max_s, until, fmin_hz=None, fmax_hz=None, record_to: str | None = None)`: when the value is not None it must be a `str` path of at most 1024 characters, and it is added after `**limits` (`protocol.py:142`); omitted otherwise, so the request is byte-identical. Add frozen `RecordingWritten(path, frames, sample_rate, channels, bytes)` and `RecordingFailed(error, detail)`. `ListenReply` (`protocol.py:88-100`) gains `recording: RecordingWritten | RecordingFailed | None = None` as its **last** field (D-L3b-1). `_reply` (`:315-332`) decodes it only when present, using exact types: `path` `_text` with a 1024 limit, `frames` `_whole(low=0)` (an empty capture is a valid WAV), `sample_rate` `_whole` and `== analysis.sample_rate`, `channels == 1`, `bytes` `_whole(low=1)`; or `error` `_choice(("write_failed",))` plus `detail` up to 300. Refusals keep ignoring it (`_answer`, `:341-344`). `decode_line` keeps it (`protocol.py:347`). The listener's `listen(self, *, max_s, until, on_listening, on_captured, record_to: str | None = None)` (`listener.py:199-206`) passes it to `encode_listen`; `_Run` (`:83-98`) gains `record_to: str | None = None` as its last field. The final branch of `_on_line` (`:364-365`) calls `_violate(run, "a recording that does not match the request", raw)` in three cases: a recording when none was requested, none when one was, or a `RecordingWritten.path != run.record_to`; a `RecordingFailed` is accepted. The deadline `max_s + ANALYSIS_MARGIN_S` (`:47`, `:266`) covers the write. A kill after the reply still returns `_killed` (`:271-272`), so the service sees `muted` or `shutdown` and discards.
The reply adds `"recording"` (D6): `path` equal to the request's, a non-negative int `frames`, a `sample_rate` equal to the analysis rate, `channels == 1`, positive int `bytes`; or `{"error": "write_failed", "detail": ≤ 300 chars}`. **`listen_to_sound` never sets `record_to` outside a lesson** (test), and its result never carries the path.
**Music host protocol v1, additive** (S0 §6). `play` gains the same optional `record_to`, with the same checks, **and the field is optional: omitted by the client when `record_to is None`, accepted by the worker through `_OP_OPTIONAL` (revision 2e, A23), so S0's request is byte-identical and `run_contract` is unchanged.** The reply adds `recording` (written only after a complete `played`): **the recording is the rendered mix after the click and the peak cap, `channels == 2` and `sample_rate == hello.sample_rate`** (A25). **The decoder keeps `recording` as a known field through `_REPLY_FIELDS` and the client checks its `path` against the request** (A24). `MusicHostClient.play(phrase, performance, *, record_to: Path | None = None)` passes it through, and `PlayOutcome` gains `recording: RecordingInfo | None = None` as its last field (A28). **The real engine writes the WAV from `rendered.audio` after the device play returns** (A26). The fake worker gains `--write-wav` (its engine writes a valid short WAV at `record_to`).
**The hearing fake worker (revision 2f, A36).** `tests/fixtures/fake_hearing_worker.py` is a stand-in, not the real loop (`:1-8`). Add `--write-wav` and `--write-fail` to `parse_options` (`:92-103`). After `captured` and before the reply, it writes a short stdlib-`wave` mono 24-bit WAV at the request's `record_to` (`.part`, then `os.replace`), with the reply's `sample_rate` set to its `analysis.sample_rate`. `--record` (`:27`) already captures the request line for the byte-identical test. `hearing_stub_worker.py` is smoke-only and is not touched.
**The WAV helper** (`_pcm24_bytes(np, samples) -> bytes` (revision 2e, A27: numpy is passed in, because non-stdlib imports stay inside `load_pedalboard_engine`); clip to ±1.0, scale by 8,388,607, little-endian 3 bytes) is duplicated in both workers, because `-I` keeps a worker from importing a sibling file. A test feeds both copies the same numpy array and asserts identical bytes.
**`FilesystemRecordingStore(root, *, clock=time.time)`**: its file I/O runs on its own `ThreadPoolExecutor(max_workers=1, thread_name_prefix="probos-recordings")` (BF-280).
- `async reserve(*, lesson_id, kind) -> Reservation(recording_id, lesson_id, kind, path)` creates `<root>/<lesson_id>/`. Ids come from the clock plus `secrets.token_hex(4)`.
- `async commit(reservation, *, round, beat, agent_id, callsign, label, timeline_id, source) -> RecordingMeta`. **`timeline_id` is a required keyword (`str | None`, no default; revision 2a):** the sidecar carries it (§5), and a default would let a caller that forgets it write `null`, so the lesson would show as "crew not attributed". It resolves the path inside the root, opens it with `wave` (sample width 3), hashes it in 1-MiB blocks, writes the sidecar (`.tmp`, then `os.replace`), and raises `RecordingMissing` if the file is absent or not a valid WAV. **It raises `ValueError` for a reservation that has a discard marker** (below).
- `async discard_uncommitted(reservation) -> "discarded" | "discard_pending" | "committed"` (revision 2a; it was a `bool` that merged "already committed" with "locked"). `"committed"`: a sidecar exists, nothing is removed. `"discarded"`: the `.part` and the file are gone. `"discard_pending"`: a file could not be unlinked (a Windows lock): the store creates `<recording_id>.discard` **under its final name** (no `.tmp`, no `os.replace`: existence is the intent, and a rename would open a window; revision 2b, A7) and takes the id out of its open set; **`reconcile` and `list_recordings` complete the discard** (unlink the file or `.part`, then the marker); **a marked file is never adopted** (D7). If the marker write raises after the file exists, the discard is still pending (WARNING, nothing unlinked). **If the marker cannot be created at all (the double fault), the store logs at ERROR, naming the recording id and saying it may be adopted after a restart, and the error propagates (the id stays in the open set); the caller treats the beat as not recorded and reports the exception to the Captain at the time it happens (A9).** The service treats `"discarded"` and `"discard_pending"` as `recorded: false`; only `"committed"` means the file is kept.
- `async list_recordings(*, lesson_id=None, agent_id=None) -> list[RecordingMeta]`: removed ones included, newest first.
- `async audio_path(recording_id) -> Path`: raises `RecordingRemoved` or `RecordingNotFound`.
- `async remove_by_captain(recording_id, *, at) -> "removed" | "already_removed" | "pending_unlink" | "not_found"`.
- `async reconcile() -> ReconcileReport(adopted, partials_removed, unlinks_completed, missing_unexplained)`.
- `async total_bytes() -> int`.
- **Revision 2 (D21):** `async write_lesson(lesson_id, data: dict) -> None` writes `<root>/<lesson_id>/lesson.json` (`.tmp`, fsync, `os.replace`; the id pattern checked) and `async read_lessons(*, agent_id=None) -> list[dict | LessonProblem]` reads them (a file that does not parse is returned as a problem, never skipped silently). Nothing removes a `lesson.json`: not `remove_by_captain`, not `reconcile`, not `discard_uncommitted` (test).

## 8. The floor and the speech signal (`probos.audio.floor`, stdlib, asyncio)

- `AudioFloor(*, tts_wait_s=20.0, clock=time.monotonic)`.
- `hold(kind, *, agent_id)` is an async context manager yielding `FloorGrant(kind, agent_id, tts: "idle"|"lease_timed_out"|"no_signal", tts_started_during: bool)`. It raises `FloorBusy(held_kind)` at once when held.
- `tts_started(*, utterance_id, agent_id, expected_s)` and `tts_ended(*, utterance_id)`: synchronous, never raise; an unknown `utterance_id` on `end` is ignored.
- `held -> str | None`; `signal_seen -> bool`; `snapshot() -> dict`.
- **Lease constants:** `TTS_LEASE_PAD_S = 2.0`, `TTS_LEASE_DEFAULT_S = 30.0`, `TTS_LEASE_MAX_S = 90.0`. The wait uses an `asyncio.Event`, never polling.
- **A repeated `start` (revision 2c, A18):** a `start` for an `utterance_id` that already holds a lease renews it with the new `expected_s`. The HXI posts every sentence's `start` with the reply's id (AD-1071 pipelining), so each sentence extends the lease. L5 pins it through the route (row Z51); `floor.py` is unchanged.
- **Route** (`routers/audio.py`, prefix `/api/audio`, `require_crew_scope`): `POST /tts-playback` with a body of `{"agent_id": str | null, "utterance_id": str (1-128), "state": "start" | "end", "expected_s": number 0-600 | null}` and `extra="forbid"`. It answers 204, or 503 `audio_floor_unavailable` when `runtime.audio_floor` is absent.

## 9. The tool hooks (the only edits to S0's and S1's tools)

- **`play_synth_phrase`**, after step 6 (`perform`), before `open_take`:
  1. `ticket = await lessons.begin_beat(agent_id, thread_id, "play")` when `runtime.lessons` is set. A refusal → `not_played` / `<code>` with its sentence, no take.
  2. `async with floor.hold("play", agent_id=…)`. `FloorBusy` → `not_played` / `busy`, `discard_take`.
  3. `play(...)` with `record_to=str(ticket.reservation.path)` passed **only when there is a ticket** (revision 2f, A39: S0's double is `play(self, phrase, performance)`, `test_ad1378_s0_synth_tool.py:244`, so passing `record_to=None` would break it).
  4. `lesson_fields, feedback = await lessons.complete_play(ticket, take=take, phrase=phrase, outcome=outcome)`.
  5. `close_take(..., lesson=lesson_fields)`.
  6. The result gains `"lesson": feedback.as_result()` and `"recorded": true|false`.
  Without a lesson, steps 1, 3, 4 and 6 are absent, and every S0 test passes unchanged.
- **`listen_to_sound`** (S1 rev 2 §8's invoke order):
  0. **At S1's step 4 (muted):** S1's `muted` result is returned unchanged, and when `runtime.lessons` is set it also gains `lesson` from `lessons.observe_muted(agent_id, thread_id) -> LessonFeedback | None` (None outside a lesson in this thread; otherwise it records the pause, D20, and gives the D20 sentence). The listener is never called.
  1. After step 5: `begin_beat(..., "listen")`. A refusal → `not_listened` / `<code>` (with S1's `hearing` and `input_read: false` fields, which every S1 result carries).
  2. `floor.hold("capture", …)`. `FloorBusy` → `not_listened` / `busy`.
  3. S1's step 6 (`control.begin_listen`, then `listener.listen(..., record_to=…)`), with `record_to=str(ticket.reservation.path)` passed **only when there is a ticket** (revision 2f, A39: S1's double is `listen(self, *, max_s, until, on_listening, on_captured)`, `test_ad1378_s1_hearing_tool.py:199-201`, so `record_to=None` would break it). S1's mute re-check there still answers `muted` (step 0's result).
  4. `feedback = await lessons.complete_listen(ticket, outcome=call.outcome, phrases=call.phrases, result=output)`: it re-reads the mute (D20) before it commits anything (revision 2f, A40: `compare_attempt(model: HeardPhrase, attempt: Sequence[NoteRef])`, `compare.py:105-110`, needs `HeardPhrase` objects, but the tool's output holds rounded dicts, `hearing_tool.py:298-301`; so `_Call` (`:221-230`) gains `outcome: ListenOutcome | None = None` and `phrases: tuple[HeardPhrase, ...] = ()`, set in `_listen`/`settle`, `:405-407` and `:274`). The recording is `call.outcome.reply.recording` (A33).
  5. The result gains `lesson` (for beat 3, it includes the measured comparison of her attempt against the model: `stats` and the per-note matches) and `"recorded": true|false`.
  Every S1 test passes unchanged, except `test_writes_nothing` (`test_ad1378_s1_hearing_tool.py:921-922`), which spies on runtime reads (`:233-236`): add `"lessons", "audio_floor"` to its allowed set, with the comment `# AD-1378 S2 L4: the lesson hook and the floor are read on every call; neither writes from the tool` (revision 2f, A42, D-L4-2: every hook must read `runtime.lessons`).
- **The hook types (revision 2f, A38, D-L4-1).** They cannot live in `probos.skills.violin`: `TOOL_MUST_NOT_IMPORT` includes `probos.skills.violin` for `hearing_tool.py` (`test_ad1378_s1_boundaries.py:16`, `:102-109`). A new `src/probos/tools/lesson_port.py` (L4; stdlib plus `probos.audio.recordings.Reservation`) holds the frozen `BeatTicket(lesson_id, round, beat, reservation)`, `LessonRefusal(code, message)`, `LessonFeedback` with `as_result()`, and a `LessonPort` Protocol over `begin_beat`, `observe_muted`, `offer_note`, `complete_listen`, `complete_play`. `skills/violin/lesson.py` imports them. `test_ad1378_s2_boundaries.py` gains `test_lesson_port_imports_no_skill`.
- **Cancellation (revision 2f, A51).** In both hooks the job is wrapped in `try/except asyncio.CancelledError`: `await asyncio.shield(lessons.complete_listen(ticket, outcome=ListenOutcome("cancelled"), phrases=(), result=None))` (and the play equivalent), then re-raise. Otherwise a cancelled beat leaves a reserved file that a later reconcile would adopt.
- **Refusal output from the hooks (revision 2f, A53).** S2's codes are not in S1's `MESSAGES` (`hearing_tool.py:74-96`), so the listen hook builds `{"status": "not_listened", "reason": code, "message": refusal.message, "hearing": call.hearing(), "input_read": False}`. `FloorBusy` reuses `call.not_listened("busy")`.
- `begin_beat` checks lazy expiry (idle and max) and the mute. It never changes the mute.
- **The offer note (D22):** in S1's hearing block and S0's synth block of `cognitive/agentic_dispatch.py`, when `runtime.lessons` is set, `note = runtime.lessons.offer_note(agent_id, thread_id)` (synchronous, no I/O: `LESSON_OPEN_NOTE`, `LESSON_PAUSED_NOTE` or None). For the hearing definition it is appended after S1's hearing note; for `play_synth_phrase` it is appended alone, through `_append_offer_note`; a definition carrying a lesson note is kept out of manifest deferral, as S1 keeps its noted definition. `thread_id` is the run's (`agentic_dispatch.py:2893`). With no lesson open, both definitions are byte-identical to S0's and S1's (test). **Mechanics (revision 2f, A43):** for hearing, in S1's block after `hearing_note = hearing_state_note(...)` (`agentic_dispatch.py:3437`), add `hearing_note += note` when `runtime.lessons` returns one; the existing append (`:3915-3923`) and the `keep_full` clause (`:3931`) then carry it unchanged. For synth, a new `synth_note`, set in S0's block (`:3361-3376`), with an `_append_offer_note` call beside `:3915`, and the `keep_full` clause `or (synth_note is not None and tid in synth_ids)`. **Add no method to `WorkItemAgenticExecutor`**: its srp row triggers on `lines` only (`architecture-baseline.yaml:365-372`), so a method count over 15 would be TRIGGER DRIFT.

## 10. The Captain's routes (`routers/lessons.py`, prefix `/api/lessons`)

| Route | Gate | Body / query | Answers |
|---|---|---|---|
| `GET /status` | `require_crew_scope` | | `enabled`, the agents allowed (callsign, slot id, `hearing: "on" \| "muted"` from `HearingControl`), `timeline_id` (current), `lesson` (open snapshot with `paused`, or null), `floor`, `recordings_bytes` |
| `POST /{agent_id}/start` | `require_crew_scope` | `{"thread_id", "phrase_label": 1-60 chars, "retention_check": true}`, `extra="forbid"` | 200 snapshot plus `start_check`; 503 `lessons_unavailable`; 404 `agent_not_found` (slot resolution through `identity_registry.resolve_slot_id`, as `agent_stop._slot_id` does); 422 `not_enabled_for_agent` (the agent's type must be on `lessons`, `music` and `hearing` allowlists), `thread_not_with_agent` (the S0/S1 participant check, `await conversation_scope.in_conversation_thread(runtime, agent_id, thread_id)`, `tools/conversation_scope.py:17`), `bad_label`; 409 `lesson_in_progress`; **409 `hearing_muted`** with the D2 sentence (the service never unmutes) |
| `POST /{lesson_id}/next-round`, `/skip-retention`, `/end` | `require_crew_scope` | none | 200 snapshot; 404 `lesson_not_found`; 409 `not_allowed_now` (allowed while paused, D20) |
| `GET ?agent_id=&limit=` | `require_crew_scope` | | lesson summaries from the `lesson.json` files, newest first (≤ 100), each with `timeline_id` and `crew: "current" \| "earlier" \| "not_attributed"` (D21) |
| `GET /progress?agent_id=&phrase_key=&timeline=current\|all` | `require_crew_scope` | | section 6; `current` (default) is this crew's series; `all` returns one series per timeline, never joined |
| `GET /recordings?lesson_id=&agent_id=` | `require_crew_scope` | | the sidecars (removed ones included), grouped by lesson with its date and label |
| `GET /recordings/{recording_id}/audio` | `require_crew_scope` | | `FileResponse`, `audio/wav`, `Cache-Control: no-store`; 410 `recording_removed`; 404 |
| `POST /recordings/delete` | **Captain order** (`require_crew_scope`, then 403 `lesson_delete_requires_crew_scope_token` while none is configured) | `{"recording_ids": [1-50], "confirmed": true}` | 200 `{"results": {id: outcome}}`; 422 without `confirmed` |

**The bodies and the errors (revision 2c, A11 to A18).** The rows above say what each route does; these are the shapes the HXI's fixtures mirror.
- **Errors:** every refusal answers `{"detail": "<code>"}`, or `{"detail": {"code": "<code>", ...}}` when it carries fields (S1's R17). **409 `hearing_muted`** answers `{"detail": {"code": "hearing_muted", "message": "<the D2 sentence>"}}`.
- **`GET /status`:** `{"enabled", "agents": [{"agent_id", "callsign", "slot_id", "hearing": "on" | "muted"}], "timeline_id", "lesson": <snapshot> | null, "floor", "recordings_bytes"}`; with lessons disabled it answers 200 with `"enabled": false` and `"agents": []`.
- **The snapshot** (in `/status`, the start answer and the three action answers): the `lesson_changed` payload (Section 0) plus `phrase_label`, `started_at` and `last_measured: null | {"round", "beat", "stats"}`. The start answer adds `start_check` (section 12).
- **`GET ?agent_id=&limit=`:** `{"lessons": [{"lesson_id", "agent_id", "phrase_key", "phrase_label", "started_at", "ended_at", "status", "timeline_id", "crew", "rounds_completed"}]}`, newest first.
- **`GET /recordings`:** `{"lessons": [{"lesson_id", "phrase_label", "started_at", "timeline_id", "crew", "callsign", "recordings": [{"recording_id", "label", "kind", "round", "beat", "seconds", "bytes", "created_at", "status": "kept" | "removed" | "pending_unlink", "removed_by_captain_at", "removed_note"}]}]}`, newest lesson first; `status` comes from the sidecar; no path.
- **`GET /progress`:** section 6 (`timeline=current` one series, `timeline=all` a list of series).
- **`POST /recordings/delete`:** `{"results": {"<recording_id>": "removed" | "already_removed" | "pending_unlink" | "not_found"}}`.

`api.py`: import `lessons as lessons_router` and `audio as audio_router` after S1's `hearing_router` (the import goes after `:303`), and add both to the include loop (the loop entry goes after `:350`; revision 2f, A49). The routes emit nothing and never touch the store directly, except `audio_path` for streaming.

## 11. S2-H, the HXI lane's slice (`ui/` only; an interface, not built here)

Before the redesign (AD-1202, AD-1308), S2-H is **one new `Lessons` tab in `ui/src/components/profile/AgentProfilePanel.tsx`**, beside the existing tabs. It shows only when `GET /api/lessons/status` lists the agent. It adds no global navigation and reuses the existing tab styles. Every fetch sends the page's bearer token as `threadApi.ts` does.
1. **Start:** a phrase label (free text with recent labels offered) and "Check retention first" (on). **While her hearing is muted** (`GET /status`'s `hearing`, then S1's `hearing_mute_changed`), the Start button is disabled and the tab says "Hearing is muted for <callsign>. Unmute it to start a lesson." beside S1-H's control; the server's 409 `hearing_muted` is shown verbatim if it still arrives. The tab never unmutes. The start response's `start_check` is shown as a banner (green, or amber with the findings).
2. **Live panel:** state, round, what comes next, the last `stats` (note errors, median onset error), and "Listening and recording" whenever S1's `hearing_listening_changed.listening` is true for the lesson's agent. **"Paused: hearing is muted. Nothing is listened to or recorded until you unmute."** whenever the lesson's agent is muted (`paused` in the snapshot or `lesson_changed`, and S1's `hearing_mute_changed` live). Buttons: Skip retention check, Next round, End lesson (all usable while paused). On load and on reconnect it reconciles with `GET /status` (and S1's `GET /api/hearing/state`), then follows `lesson_changed` and `hearing_mute_changed` (snapshot and live parity).
3. **Recordings:** grouped by lesson (local date, label). Each row shows the label ("The Captain's violin", "Ezri, playing a synthesizer voice"), round, beat, duration, size and status, with removed rows saying "removed by the Captain on <date>". **Play** fetches the WAV with the bearer header into an object URL and plays it in an `<audio>` element (an `<audio src>` cannot send the header). **Delete**: multi-select, then a confirmation naming the count and saying "The audio is deleted. The lesson record keeps the figures and will say 'removed by the Captain on <date>'.", then `POST /recordings/delete` with `confirmed: true`. A 403 explains that a crew-scope token must be set first, as for stops.
4. **Progress:** per phrase label, the section 6 table of **this crew's** lessons with its direction words and its caveat, verbatim. **Earlier crews' lessons** (D21) are listed below it under "Earlier crews' lessons (records, not her memories)", each crew's series separately, with its recordings playable and deletable like any other; they never enter this crew's table.
5. **Speech signal (D11):** subscribe `onSpeechEvent` (`voice.ts:92`). On `start` post `{state: "start", utterance_id, agent_id, expected_s}` (the audio element's `duration` when known), and on `end` or `dropped` post `end`. A failed post is dropped silently.
6. **Speech deferral (D11):** while any hearing capture is listening (`hearing_listening_changed.listening` is true), lesson or not (revision 2c, A19), hold any new utterance's playback until listening ends (queue, do not drop).
7. **UI tests:** the tab's visibility; Start disabled while muted and enabled on the unmute event; the paused banner from the snapshot and from `hearing_mute_changed`; earlier crews' lessons labelled and kept out of the progress table; the confirmation text and the `confirmed` flag; that a 410 row shows as removed; the signal posts for start, end and dropped; the deferral; snapshot and live parity on reconnect.
S1-H item 4 (the TTS signal) is met by item 5. If S1-H already shipped it, S2-H only points it at this route.

## 12. Retention guards and the start-of-session check

**What can remove lesson data, enumerated (section 27, A1 and A4), and what S2 guards:**

| Path | Reaches | S2's guard |
|---|---|---|
| Dream Step 7g (consolidate, archive) | `notebooks/` only | write nothing to the notebook (D14); test G4 |
| Archive promotion | copies; creative work is never promoted | none needed |
| Reset tiers 1-3, `--clean-slate`, the UUID clear | named files and dirs; `ship-records` under `--full` (snapshotted first) | the recordings directory, which holds each `lesson.json` (D21), is named in no tier, is not UUID-shaped, and is not `procedures/` or `skill-nature/`; test G1. Under `--full` the Ship's Records entries go (into the snapshot) and `lesson.json` stays; test G6 |
| AttachmentStore reaper (age, size cap), erasure | AttachmentStore blobs | recordings are not in it (§2); test G5 |
| Browser recording reaper | `*.webm` under `browser_tool.recording_dir` | WAV only, in a different root; test G5 |
| Transcript reaper (off by default) | chat threads | verdict text is copied into the take record verbatim (S0 §9) |
| Episode Step 12 | episodes | **not guarded by S2**: BF-1018 (G3, `WAITS-BF1018`) |
| Skill decay (`check_decay`) | `skills.db` levels | never runs (P10); 90 days set (S2b) |

**Tests:** G1 `test_no_reset_tier_touches_lesson_recordings`. G2 `test_lesson_records_and_recordings_survive_a_restart` (a new service over the same directories: the list, progress and refs are identical; an open lesson is reconciled to `restart`). G3 `WAITS-BF1018` `test_lesson_episodes_keep_activation_across_a_stasis`. G4 `test_lesson_writes_nothing_under_notebooks`. G5 `test_recordings_are_outside_every_reaper_root`. G6 `test_lesson_history_survives_a_full_reset_as_culture` (a simulated `--full` clear of `ship-records` plus a new instance id: `lesson.json` and the recordings remain, the list labels them `earlier`, this crew's progress is empty, and `timeline=all` returns the earlier series unchanged).
**G3:** if BF-1018 has merged when L5 starts, write it against BF-1018's clock: episodes from a lesson thread, created before a simulated 4-day stasis, keep the same activation and Step 12 eligibility after resume. If not, ship it as `@pytest.mark.skip(reason="waiting on BF-1018 (#1927): decay counts stasis; S2 never works around it")`, with that assertion in its docstring and no body that patches the decay. The orchestrator asks BF-1018's builder, on #1927, to enable it.

**The start-of-session check** (`LessonService.start` computes it before opening anything):
- **Its shape (revision 2c, A13):** `start_check` carries `ok: bool` and `findings: [str]` (each finding is a sentence for the Captain; `ok` is true when `findings` is empty); its other fields are free.
- **What it checks:**
  0. **the mute** (D2): muted → 409 `hearing_muted`, nothing else is computed or written;
  1. her `lesson.json` files for this phrase parse (format and version), every crew's;
  2. for every recording ref in them, the sidecar exists and either its WAV exists with the recorded `bytes`, or it is tombstoned (`missing_unexplained` otherwise; sha256 is **not** recomputed at start, for speed);
  3. the previous lesson on this phrase **of the current timeline**: its id and date, and whether it has a model to check retention against; and, if none, how many earlier crews' lessons exist on it (D21-5);
  4. `stasis_before`: whether this boot followed a stasis (`stasis_s_at_boot > 0`, injected at wiring from the runtime, as `finalize.py:4269` reads `runtime._stasis_duration`, set at `runtime.py:3096`) and the previous lesson predates the boot;
  5. `reconcile` findings since boot (adopted, partials removed, unlinks completed).
- **Reported:** to the Captain, in the start response and the HXI banner; as one INFO line (WARNING on any finding); in the lesson record's `start_check`; and to Ezri, only in her first `lesson.next`: the earlier-crews sentence when D21-5 applies, otherwise the retention prompt ("You have had N lessons on '<label>'; the last was <date>. Play it from memory first.").
- **On a finding:** nothing is blocked, repaired or reconstructed. The lesson starts, the record carries the finding, and the HXI shows it amber. **On an unreadable previous record,** retention is `not_applicable` with the reason. **On `stasis_before`,** the record says so, and progress shows it beside that row: with BF-1018 open, her episodic memory may have decayed during the stasis, and the figure is not adjusted.

## 13. The skill machinery (S2b, L6)

- **Definition** (`probos.skills.violin.skill`): `VIOLIN_BY_EAR = SkillDefinition(skill_id="violin_by_ear", name="Violin, by ear", category=SkillCategory.ACQUIRED, origin="acquired", domain="*", decay_rate_days=90, description="Playing a synthesizer violin voice by ear: reproducing a phrase the Captain plays, measured by the hearing faculty against what he played.")`. `_wire_lessons` calls `await runtime.skill_registry.register_skill(VIOLIN_BY_EAR)` (an upsert, P9) from the async startup, log-and-degrade.
- **Her record:** at her first lesson start, if `get_profile` has no `violin_by_ear`: `acquire_skill(agent_id, "violin_by_ear", source="mentoring", proficiency=ProficiencyLevel.FOLLOW)`. `record_exercise` runs after each completed round.
- **Qualification** (`probos.skills.violin.qualification`): `ViolinByEarQualification`, which implements the `QualificationTest` protocol (`cognitive/qualification.py:39`): `name="violin_by_ear_twinkle_1"`, `tier=2`, `threshold=1.0`. `run(agent_id, runtime)` reads her latest closed lesson on `twinkle-1` **of the current timeline** only (D21-4). It takes the **by-ear attempts**: each round's attempt, made after hearing his phrase once, before any correction. It looks for **three consecutive attempts** with `note_errors == 0`, `median_abs_onset_ms ≤ 60` and `max_abs_onset_ms ≤ 120` (`CAPTAIN-ANSWER` Q1). `score` is 1.0 if found, otherwise the longest run divided by 3. `details` carries the lesson id and the take ids, and **never** her render's tuning.
- **The chain, explicit:** the runtime gains two public read-only properties, `qualification_harness` and `qual_skill_bridge`, returning the existing private attributes (P11, AD-680-style promotion). `_wire_lessons` registers the test and `register_mapping("violin_by_ear_twinkle_1", "violin_by_ear")`. At lesson close, `LessonService` runs `harness.run_test(agent_id, name, runtime)`, then `bridge.process_qualification(agent_id, name, result.score, result.passed)`. That is at most one advancement per lesson. The level reached goes into the lesson record's `summary.qualification`. All of it is log-and-degrade.
- **Lineage at the pass (L6a):** the lesson record's `summary.qualification` = `{"name", "passed", "score", "level_before", "level_after", "lesson_id", "take_ids", "timeline_id", "at"}`. L6b's ledger row is built from it, so L6a never needs rework.

**L6b, the proven skill as nature (D23; the Captain's answer 1).** Off the critical path; its own PR after L6a.
- **What exists (P19):** nature is the procedure store's directory; the catalog and the Captain's grants are never cleared; `skills.db` is cleared at tier 2 (`__main__.py:2759`), so today a successor starts without `violin_by_ear`; nothing re-qualifies a skill on a model change (AD-1287's profiles are not wired). The lineage idiom to follow is the procedure store's: kept rows, parents referenced, never rewritten (`procedure_store.py:107`, `:126`).
- **`probos.skills.nature`** (stdlib, its own one-thread executor, BF-280): `SkillNatureLedger(path)` over `<data_dir>/skill-nature/ledger.jsonl`, append-only (one line per row, `flush` and `fsync`; a torn last line is reported and skipped, never rewritten). `async append(row)`, `async latest(*, slot_id, skill_id) -> NatureRow | None`, `async rows(*, skill_id=None) -> list[NatureRow]`. No delete, no update. Row `probos.skill.nature` v1: `{"row_id": "nat-<stamp>-<8 hex>", "kind": "proven" | "requalified", "skill_id", "agent_type", "slot_id", "proficiency": <ProficiencyLevel value>, "proven": {"agent_id", "callsign", "timeline_id", "qualification", "score", "lesson_id", "take_ids", "at"}, "model": {"provider", "name"} | null, "supersedes": <row_id> | null}`.
- **The one writer:** `LessonService`, at lesson close, after `process_qualification` reports a pass. One row per pass: `proven` for a first proof in a slot, `requalified` (with `supersedes`) after an inherited level re-qualifies. A failed qualification writes nothing (only proven skills become nature).
- **The model** at the pass: the `ModelDescriptor` provider and name (`model_registry.py:33-38`) of the model her runs use. The Builder locates the public reader (the agentic run's `response.model` is recorded per call at `agentic_dispatch.py:4011`; a per-agent accessor was not found in this pass). If none exists without a private reach, the row carries `model: null`: an inheritance then always re-qualifies (fail closed), and the Builder reports it rather than reaching into a private attribute.
- **The one reader, at commissioning:** in `_wire_lessons`, after `register_skill`, for each crew agent whose type is on `lessons.crew_allowlist`: take `latest(slot_id=agent_id, skill_id="violin_by_ear")`. Act only when the row's `proven.timeline_id` differs from the current one (a successor) **and** `skills.db` has no `violin_by_ear` record for her (the reset cleared it). Then:
  - **same model** (both non-null and equal): `acquire_skill(agent_id, "violin_by_ear", source="commissioning", proficiency=<the row's level>)`. She is commissioned with it, as with any skill she is born with; she is **not** told it was inherited (nature carries no label: the 2026-10-16 rule). The provenance is the row, for the Captain, the Counselor and audit (`GET /api/lessons/status` shows `nature: {"inherited_from_row", "proven_by_callsign", "proven_on"}` to the Captain).
  - **model differs or unknown:** `acquire_skill(..., proficiency=ProficiencyLevel.FOLLOW)` and `requalify: {"row_id", "level", "reason": "model changed" | "model not recorded"}` held in the service; her next lessons' `start_check.nature` reports it, and her next passed qualification restores the level through the bridge and writes a `requalified` row.
  Log-and-degrade: a ledger that cannot be read leaves her at whatever `skills.db` holds, with one WARNING.
- **The reset (`__main__.py`, AD-1341 S6's code; high risk):** `skill-nature/` is named in no tier (test). `--clean-slate` clears it with `procedures/`: a second nature directory beside `_NATURE_DIR` (`:2891`), named by `_nature_rows` (`:2894`) and `_nature_preserved` (`:2904`), checked by the same link, junction and file refusal (`_nature_dir_problem`, `:4153`), deleted after `procedures/` inside `_clear_nature` (`:4141`) with the marker still written first, listed in the clearance's `cleared` (`:4190`), and in the archive-overlap targets (`:3412`). **Before editing, grep `tests/test_ad1341_s6_*.py` for every line being changed** (the `?raw` rule); the S6 tests pass unchanged except those that pin the exact nature rows, updated with a comment. The nature description (S6 D10-D11) still describes procedures only: considered, deferred (S6 D11 says skills are not described until their origin is durable; this ledger is a candidate source for that later).

## 14. Files and placement

| File | New or changed | Milestone |
|---|---|---|
| `src/probos/skills/violin/lesson_state.py`, `progress.py`, `lesson_record.py`; `tests/test_ad1378_s2_lesson_state.py`, `test_ad1378_s2_progress.py`, `test_ad1378_s2_lesson_record.py`; `tests/fixtures/ad1378_s2_comparisons.json` | new | L1 (now; S0's M3b creates `skills/violin/__init__.py`; until it merges, L1 adds a placeholder `__init__.py` that the merge keeps as S0's) |
| `src/probos/audio/floor.py`, `src/probos/audio/recordings.py`; `tests/test_ad1378_s2_floor.py`, `test_ad1378_s2_recordings.py` | new | L2 (now) |
| `scripts/musichost_worker.py`, `src/probos/audio/expressive/{protocol,host_client}.py`, `tests/fixtures/fake_musichost_worker.py`; `tests/test_ad1378_s2_wire_synth.py` | changed (additive) | L3a (after S0) |
| `scripts/hearing_worker.py`, `src/probos/audio/hearing/{protocol,listener}.py`, `tests/fixtures/fake_hearing_worker.py`; `tests/test_ad1378_s2_wire_hearing.py` (incl. the identical-pcm24 test) | changed (additive) | L3b (after S1) |
| `src/probos/skills/violin/lesson.py`; `src/probos/tools/lesson_port.py` (revision 2f, A38: the hook types); `src/probos/skills/violin/practice_record.py` (the `lesson=` keyword, `mark_recording_removed`); `src/probos/tools/synth_phrase_tool.py`, `tools/hearing_tool.py` (section 9); `src/probos/startup/shutdown.py` (`_close_lessons`, revision 2f, A48); `config_models/experience.py` (`LessonsConfig` after `HearingConfig`), `config_models/__init__.py`, `config.py` (`SystemConfig.lessons` after `hearing`), `docs/development/config-profiles.yaml`, the regenerated baselines; `src/probos/events.py` and `src/probos/event_persistence.py` (Section 0); `cognitive/agentic_dispatch.py` (the offer note, §9, after S1's hearing note and in S0's synth block; collision re-check as S1 5b); `startup/finalize.py` (`_wire_audio_floor` and `_wire_lessons` after `_wire_hearing`; `await runtime.lessons.reconcile()` bounded at 30 s); `tests/test_ad1378_s2_lesson_service.py`, `test_ad1378_s2_tool_hooks.py`, `test_ad1378_s2_boundaries.py` (L4: `test_lesson_port_imports_no_skill`) | new or changed | L4 (after S1) |
| `src/probos/routers/lessons.py`, `routers/audio.py`, `api.py`; `tests/test_ad1378_s2_routes.py`, `test_ad1378_s2_e2e.py`, `test_ad1378_s2_retention.py`, `test_ad1378_s2_boundaries.py` | new or changed | L5 |
| `src/probos/skills/violin/skill.py`, `qualification.py`; `runtime.py` (2 properties); `startup/finalize.py` (registration); `tests/test_ad1378_s2b_skill.py` | new or changed | L6a (S2b) |
| `src/probos/skills/nature.py`; `src/probos/skills/violin/lesson.py` (the ledger write at close); `startup/finalize.py` (the commissioning read in `_wire_lessons`); `src/probos/__main__.py` (`--clean-slate` clears `skill-nature/`); `tests/test_ad1378_s2b_nature.py`; the S6 tests that pin the nature rows (with a comment) | new or changed | L6b (S2b, its own PR) |
| `docs/architecture/lessons.md`, `docs/architecture/hearing.md` and `expressive-output.md` (one "Recording" subsection each: what is kept, where, who deletes), `mkdocs.yml`, `docs/research/reference-projects.md` (rows: mir_eval `considered`), `PROGRESS.md`, `DECISIONS.md` | changed or new | L7 |

Files that may hold unrelated Captain work: `config/system.yaml` (never staged), `tools/` (gitignored). Stage explicit paths only, never `git add -A`, and run `git diff --cached --stat` before each commit.

## 15. Implementation sections

### Section 1 (L1, about 140 tool calls; may start now): the pure lesson core
- `lesson_state.py` per section 4: `LessonMachine`, `Transition`, `Refusal`, `LESSON_STATES`, `ENDED_BY`, and the pinned `NEXT_SENTENCES` dict.
- `progress.py` per section 6. It takes S1's `Comparison` as a structural protocol: it reads `matched`, `missed`, `extra` and `summary` attributes and **imports nothing from `probos.audio.hearing`**, so L1 builds before S1. The fixture holds `as_record()`-shaped dicts built to S1 §9's field list. L4 adds one test against S1's real `compare_attempt`.
- `lesson_record.py`: `render_lesson(state) -> str` (heading, table, JSON block), `parse_lesson(text) -> dict | RecordProblem`, and `recording_ref(meta | None, *, error=None) -> dict`. Pure.
- Exit: `pytest tests/test_ad1378_s2_lesson_state.py tests/test_ad1378_s2_progress.py tests/test_ad1378_s2_lesson_record.py -q -n 0`.

### Section 2 (L2, about 120 tool calls; may start now): the floor and the store
- `floor.py` per section 8; `recordings.py` per section 7, with the stdlib only (`wave`, `hashlib`, `json`, `os`, `secrets`, `concurrent.futures`). WAV fixtures are built in the tests with `wave`.
- **Revision 2a: `recordings.py` is four classes in one module**, so that none passes the 15-direct-method limit of `scripts/check_architecture_principles.py` (`srp-size`; the baseline holds no row for it): `FilesystemRecordingStore` (the async facade; it owns the executor, `close`, `_run` and the ten async operations: 13 direct methods), `_RecordingLayout` (paths, the inside-the-root check, sidecar read and write, the discard marker's path: about 10), `_RecordingFiles` (the synchronous operations and the open-reservation set: about 13) and `_RecordingRecovery` (reconcile, partials and adoption; it calls `_RecordingFiles.finish_discard`, which `list_recordings` also uses, revision 2b A10; it receives the layout and the files through its constructor: about 5). The public API and the `RecordingStore` protocol are unchanged apart from section 7's revision 2a text. **No method is generated, or assigned onto a class after its body**: that would exploit the checker's stated bound (its bounds 6 and 7), not meet it. The tests reach no private attribute of the store (they patch `os`, `os.path` and the module's `secrets`), so they stay as they are apart from the new ones.
- Exit: `pytest tests/test_ad1378_s2_floor.py tests/test_ad1378_s2_recordings.py -q -n 0`.

### Section 3 (L3a after S0, L3b after S1; about 150 tool calls together): the wire fields
- Per section 7, in both workers and both clients, with the fakes and the identical-bytes test. Re-run S0's and S1's worker, protocol and client tests unchanged. **Revision 2e (A22):** merge `origin/main` into this branch first; L3a (S0's worker and client) exits with `pytest tests/test_ad1378_s2_wire_synth.py tests/test_ad1378_s0_worker.py tests/test_ad1378_s0_host_client.py tests/test_ad1378_s0_smoke.py tests/test_ad1378_s0_e2e.py tests/test_ad1270b_architecture_fitness.py -q -n 0`, and L3b (after S1 merges) keeps the S1 files below. **Revision 2f (A37): the S2 branch merge is L3b's first step** (done 2026-11-30 as `7a729bf9`, with exactly these numbers). `test_ad1346_admission_file_write_census.py:167-190` conflicts. Resolve to `len(found) == 76`, `System: 71`, `unlink 71`, `rmtree 16`, `replace 26`, `open 21`; other names unchanged. This is S1's listener (rmtree +1, open +1) plus S2's L2 store (unlink +4, replace +1, open +2) over S0's base. The effect census (`test_ad1346_admission_effect_census.py:220`) is unchanged: S2 launches no process.
- Exit (L3b, revision 2f, after merging `origin/main` and resolving A37; `-n 0`, `PYTHONPATH` = the worktree's `src`): `pytest tests/test_ad1378_s2_wire_hearing.py tests/test_ad1378_s2_wire_synth.py tests/test_ad1378_s1_protocol.py tests/test_ad1378_s1_worker.py tests/test_ad1378_s1_listener.py tests/test_ad1378_s1_hearing_tool.py tests/test_ad1378_s1_e2e.py tests/test_ad1378_s1_boundaries.py tests/test_ad1378_s0_worker.py tests/test_ad1346_admission_file_write_census.py tests/test_ad1346_admission_effect_census.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1324_srp_layout.py -q -n 0`.

### Section 4 (L4, about 160 tool calls; after S1): the service, the hooks, config, events, wiring
- **`LessonsConfig`** (docstring `"""AD-1378 (#1935) S2 -- Captain-started lessons over play_synth_phrase and listen_to_sound, with recordings kept under the data directory; off by default."""`):
  - `enabled: bool = False`;
  - `crew_allowlist: list[str] = Field(default_factory=list)`;
  - `recordings_dir: str = "lesson-recordings"` (D8 validator);
  - `idle_minutes: int = 20` (5-120);
  - `max_minutes: int = 90` (10-240; the lesson's own cap, checked lazily; S1 rev 2 has no session to clamp it to);
  - `tts_wait_seconds: float = 20.0` (0-60).
  - **Facade counts (revision 2f, A45):** `LessonsConfig` has **6** fields, plus `SystemConfig.lessons`, which makes **7** field definitions, not 6. Stop rule: `public_names 314`, `owned 301`, `incidental 13`, `own_models 232`, baseline `models 233`, `field_definitions 1907` (`test_ad1270e1_config_facade.py:1535-1538`, `:1590`, `:1596-1597`; `names=314` at `:1837`). Update the asserts in `tests/test_ad1270e1_config_facade.py` with a comment, and **stop and report on any other delta**. Also: `test_ad1152_agentic_correlation.py:368-371` gains `assert config.pop("lessons") == {...}` with the six defaults; the `config-profiles.yaml` census (`:21-25`) becomes 450 / 229 / 221 / 85 / 144, and one `lessons.enabled` row goes in it; `LessonsConfig` is placed after `HearingConfig` (`experience.py:888-945`), before `TTSConfig` (`:948`); and `crew_allowlist` gets the same role validator as `:926-945`, with the prefix `lessons.`.
- **`LessonService`** per sections 3 to 7, 9 and 12. Constructor injection: `floor`, `recordings`, `practice_records`, `hearing` (`runtime.hearing_control`, S1 5c: the service calls only `muted(agent_id)`), `writer` (`runtime.creative_output_writer`), `records` (`runtime.records_store`, P20), `timeline` (a zero-argument callable returning the instance id or None, built in `_wire_lessons` from `runtime.ontology.get_vessel_identity().instance_id` as `src/probos/stand_down.py:472` reads it, `"unknown"` mapped to None), `threads`, `callsigns`, `emit`, `config`, `stasis_s_at_boot`, `clock`. Public methods: `start`, `end`, `next_round`, `skip_retention`, `begin_beat`, `observe_muted`, `offer_note`, `complete_listen`, `complete_play`, `remove_recordings`, `snapshot`, `list_lessons`, `progress`, `reconcile`. The pinned sentences (`LESSON_OPEN_NOTE`, `LESSON_PAUSED_NOTE`, the D20 pause sentence, the D21-5 earlier-crew sentence, the recording note) live in `lesson_state.NEXT_SENTENCES` or beside it, each checked against `_CAPABILITY_GAP_RE` (`cognitive/decomposer.py:52-59`). One `asyncio.Lock` guards state transitions. It is never held across a tool's job. **SRP (revision 2f, A47):** `LessonService` as listed has 14 public methods plus `__init__`, which is 15, so any private helper crosses the limit and becomes a NEW VIOLATION. Decompose it as L2 did: a `LessonService` facade, `_LessonBeats` (begin, complete, observe, offer) and `_LessonHistory` (list, progress, reconcile, remove). Each must stay at or under 15 direct methods and 500 lines. **srp-size stays 93** (`test_ad1270b_architecture_fitness.py:1166-1170`). The EventType row already exists (`test_ad1324_srp_layout.py:37-40`), so the baseline sha `200a0198…` does not change. Stop on any delta.
- **`_wire_audio_floor`**: when `music.enabled or hearing.enabled`, set `runtime.audio_floor`, else `None`. **`_wire_lessons`**: when `lessons.enabled` and music, hearing and creative expression are all wired, build the store and the service, set `runtime.lessons`, and log one INFO line per allowlisted type with its callsign. Otherwise `None`, with the reason in one INFO line. It starts nothing. **Shutdown (revision 2f, A48):** the store owns a `ThreadPoolExecutor` (§7), so add `_close_lessons(runtime)` to `startup/shutdown.py` after `_close_hearing` (`:1704`); it closes the store's executor only and writes nothing, so D18 holds. `_wire_lessons` and `_wire_audio_floor` set `runtime.lessons = None` and `runtime.audio_floor = None` first, as `_wire_hearing` does (`finalize.py:299-300`); both are called after `:4337`.
- Exit (revision 2f; `-n 0`, `PYTHONPATH` = the worktree's `src`):
  ```
  pytest tests/test_ad1378_s2_lesson_service.py tests/test_ad1378_s2_tool_hooks.py tests/test_ad1378_s2_boundaries.py tests/test_ad1378_s0_synth_tool.py tests/test_ad1378_s0_practice_record.py tests/test_ad1378_s1_hearing_tool.py tests/test_ad1378_s1_control.py tests/test_ad1378_s1_boundaries.py tests/test_ad1378_s1_e2e.py tests/test_ad1163_shared_session_announcement.py tests/test_bf690_browser_offer_schema.py tests/test_ad1270e1_config_facade.py tests/test_ad1185_config_profiles.py tests/test_ad1152_agentic_correlation.py tests/test_ad1195_durable_event_seam.py tests/test_ad1195_durable_producers.py tests/test_ad1195_eventlog_pair_freeze.py tests/test_ad1195_event_persistence_contract.py tests/test_ad1270b_architecture_fitness.py tests/test_ad1324_srp_layout.py tests/test_ad1346_admission_file_write_census.py -q -n 0
  python -c "import probos.events"
  python scripts/check_config_facade.py --check    # names=314 owned=301 incidental=13 models=232 fields=1907
  python scripts/check_config_profiles.py          # 450/229/221/85/144
  python scripts/check_architecture_principles.py  # srp-size 93
  ```

### Section 5 (L5, about 150 tool calls): routes, the seam tests, the retention guards
- Routes per section 10 (resolve slot ids as S1 4d does), with the pinned bodies and the error envelope of revision 2c (A11 to A18). The e2e and retention tests per section 16. G3 per section 12. `test_route_shapes_match_the_hxi_fixtures` (A20) needs the HXI fixtures, so the orchestrator briefs L5 after UH2 has merged.
- Exit (revision 2f; `-n 0`, `PYTHONPATH` = the worktree's `src`): `pytest tests/test_ad1378_s2_routes.py tests/test_ad1378_s2_e2e.py tests/test_ad1378_s2_retention.py tests/test_ad1378_s2_boundaries.py tests/test_ad1378_s1_e2e.py tests/test_ad1378_s1_control.py tests/test_ad1378_s0_e2e.py -q -n 0`.

### Section 6 (L6a about 110 tool calls; L6b about 130; S2b, two PRs)
- **L6a** per section 13 (the skill, the qualification, the lineage at the pass). Exit: `pytest tests/test_ad1378_s2b_skill.py -q -n 0`.
- **L6b** per section 13 (the nature ledger, the commissioning read, the clean slate). Exit: `pytest tests/test_ad1378_s2b_nature.py tests/test_ad1341_s6_clean_slate.py tests/test_ad1341_s6_nature_description.py tests/test_ad1378_s2_retention.py -q -n 0`. Its own broad gate (`--label ad-1378-s2b-nature`).

### Section 7 (L7, about 60 tool calls): docs and trackers
- `docs/architecture/lessons.md`: the loop, the state table, the records, the statistic and its caveat, recordings and deletion, the retention table of section 12, what is measured and what is not (D4), and the honest labels. Modelled on `docs/architecture/self-perception-framing.md`. `mkdocs.yml`: `- Lessons: architecture/lessons.md` after S1's Hearing line. Trackers: section 21.

## 16. Tests (no hardware in CI)

| File | Named tests (at minimum) |
|---|---|
| `test_ad1378_s2_lesson_state.py` | `test_four_beats_in_order`, `test_out_of_turn_play_refused`, `test_out_of_turn_listen_refused`, `test_retention_check_comes_first`, `test_skip_retention`, `test_repeat_phrase_replaces_and_keeps_earlier`, `test_repeat_model_replaces_and_keeps_earlier`, `test_failures_change_no_state`, `test_next_round_closes_incomplete`, `test_end_closes_open_round`, `test_next_sentences_pinned`, `test_module_imports_stdlib_only` |
| `test_ad1378_s2_progress.py` | `test_wrong_note_is_semitone_mismatch`, `test_right_note_cents_is_captains_intonation`, `test_note_errors_count_missed_and_extra`, `test_progress_uses_first_attempt`, `test_progress_median_resists_one_outlier`, `test_direction_words_and_onset_tolerance`, `test_insufficient_with_one_lesson`, `test_ioi_error_ignores_tempo`, `test_caveat_pinned`, `test_stats_recompute_equals_stored`, `test_progress_never_mixes_timelines`, `test_null_timeline_is_its_own_series` |
| `test_ad1378_s2_lesson_record.py` | `test_render_parse_roundtrip`, `test_heading_says_synthesizer_voice`, `test_framing_says_record_not_memory_with_timeline`, `test_record_never_holds_a_path`, `test_record_rewrite_is_idempotent`, `test_removed_ref_keeps_figures_and_note` |
| `test_ad1378_s2_floor.py` | `test_second_hold_is_busy_at_once`, `test_capture_waits_for_tts_lease`, `test_tts_lease_expires_when_end_never_arrives`, `test_no_signal_never_waits`, `test_tts_start_during_hold_is_recorded`, `test_unknown_end_ignored`, `test_lease_capped` |
| `test_ad1378_s2_recordings.py` | `test_reserve_paths_inside_root_and_pattern`, `test_commit_writes_sidecar_with_sha256`, `test_commit_refuses_missing_or_invalid_wav`, `test_tombstone_written_before_unlink`, `test_locked_file_is_pending_unlink_then_completed`, `test_discard_only_without_sidecar`, `test_reconcile_adopts_orphans_and_removes_partials`, `test_reconcile_never_removes_a_committed_or_named_recording`, `test_removed_recording_audio_path_refused`, `test_list_includes_removed`, `test_lesson_json_atomic_and_never_removed`, `test_unparsable_lesson_json_reported_not_skipped` |
| `test_ad1378_s2_wire_synth.py`, `test_ad1378_s2_wire_hearing.py` | `test_record_to_absent_is_byte_identical_request`, `test_worker_refuses_record_to_outside_pattern`, `test_worker_writes_after_success_only`, `test_cancelled_play_keeps_no_recording`, `test_killed_listen_leaves_no_recording`, `test_write_failure_keeps_the_job_result`, `test_decoder_validates_recording_field`, `test_both_workers_write_identical_pcm24`, `test_reply_still_carries_no_samples` |
| `test_ad1378_s2_lesson_service.py` | `test_start_opens_nothing_and_end_closes_nothing` (no `HearingControl` method but `muted` is called), `test_start_refused_while_muted_and_never_unmutes`, `test_mute_pauses_and_unmute_resumes_same_beat`, `test_mute_mid_listen_discards_and_keeps_state`, `test_mute_after_captured_is_not_a_beat_and_not_kept`, `test_paused_play_refused_and_nothing_reserved`, `test_end_during_listen_keeps_nothing`, `test_pauses_recorded_once_per_mute`, `test_start_refuses_a_thread_without_the_agent`, `test_one_lesson_ship_wide`, `test_lazy_idle_and_max_expiry`, `test_lesson_json_written_before_records_entry`, `test_timeline_recorded_and_unknown_is_null`, `test_retention_ignores_earlier_crews`, `test_successor_told_of_earlier_crews_lessons`, `test_retry_measured_against_model`, `test_attempt_measured_against_phrase`, `test_take_fields_filled_in_lesson_only`, `test_removal_keeps_figures_and_marks_record`, `test_reconcile_closes_open_lesson_as_restart`, `test_start_check_reports_missing_unexplained`, `test_start_check_never_repairs`, `test_single_emission_owner`, `test_lesson_writes_nothing_under_notebooks`, `test_compare_attempt_real_matches_fixture_shape` |
| `test_ad1378_s2_tool_hooks.py` | `test_no_lesson_tools_unchanged` (S0 and S1 results byte-identical), `test_no_recording_outside_a_lesson`, `test_capture_never_starts_while_her_phrase_plays` (holds the floor through the play hook with `music_host.playing == False`; revision 2f, A50), `test_lesson_block_in_results`, `test_descriptions_unchanged`, `test_lesson_elsewhere_refused`, `test_muted_result_unchanged_plus_lesson_block`, `test_offer_note_only_while_lesson_open_in_thread`, `test_paused_offer_note_while_muted`, `test_definitions_byte_identical_without_lesson`, `test_noted_definitions_not_deferred`, `test_notes_and_sentences_not_capability_gaps`, `test_every_lesson_block_carries_recording_note` |
| `test_ad1378_s2_routes.py` | `test_routes_require_crew_scope`, `test_delete_requires_configured_token`, `test_delete_requires_confirmation`, `test_delete_caps_fifty`, `test_removed_recording_answers_410`, `test_audio_route_no_store`, `test_progress_writes_nothing`, `test_tts_signal_route_204_503`, `test_routes_emit_nothing`, `test_hearing_muted_answers_a_detail_object` (A16), `test_a_repeated_start_renews_the_lease` (A18, through the route), `test_route_shapes_match_the_hxi_fixtures` (A20) |
| `test_ad1378_s2_e2e.py` (**crosses every seam**) | **`test_e2e_one_full_lesson_on_twinkle_phrase_one`**: route start → fake hearing worker (Twinkle phrase 1 track: `tests/fixtures/ad1378_s2_twinkle_reply.json`, a `--frames` reply; revision 2f, A52) via `listen_to_sound` → `play_synth_phrase` with one wrong note → listen (model) → retry, all right → Captain message bound as verdict → the lesson record shows the attempt, the model, the retry, the measured errors (1 then 0) and the verdict; four recordings committed; the take records carry `round`, `session`, `measured`, `recording`. **`test_e2e_three_sessions_show_whether_errors_fell`**: three lessons with fixture errors 3, 2, 1 → `direction.note_errors == "fell"`, and a second run with 1, 1, 1 → `unchanged`. `test_e2e_delete_then_progress_unchanged` (the HXI delete route → files gone → records say "removed by the Captain on <date>" → progress identical). `test_e2e_retention_check_next_lesson`. **`test_e2e_mute_mid_lesson_records_nothing_then_resumes`** (revision 2: route start → beat 1 → S1's mute route during the beat-3 listen → the fake worker is killed, no file under the lesson directory but beats 1 and 2, her `play_synth_phrase` is refused `hearing_muted`, her offer note says paused → S1's unmute route → beat 3 retried and recorded → the record's `pauses` has one entry). `test_e2e_start_refused_while_muted` |
| `test_ad1378_s2_retention.py` | G1, G2, G3 (`WAITS-BF1018`), G4 (here or in service), G5, G6 |
| `test_ad1378_s2_boundaries.py` | `test_only_the_route_removes_recordings` (AST: callers of `remove_by_captain` and `remove_recordings`), `test_floor_and_recordings_import_no_skill_or_router`, `test_skill_lesson_imports_no_router`, `test_labels_pinned` |
| `test_ad1378_s2b_skill.py` | `test_definition_acquired_with_deliberate_decay`, `test_first_lesson_acquires_by_mentoring_once`, `test_round_records_exercise`, `test_qualification_measures_by_ear_attempts_only`, `test_qualification_needs_three_consecutive`, `test_lesson_close_advances_through_the_bridge` (seam: harness → bridge → `skills.db` level), `test_public_properties_return_the_private_objects`, `test_qualification_reads_current_timeline_only`, `test_pass_writes_lineage_summary` |
| `test_ad1378_s2b_nature.py` (L6b) | `test_ledger_append_only_with_supersedes`, `test_torn_last_line_reported_not_rewritten`, `test_row_written_only_on_pass`, `test_successor_same_model_commissioned_at_proven_level` (seam: pass → ledger → simulated tier-2 clear of `skills.db` and a new instance id → `_wire_lessons` → `skills.db` level), `test_successor_model_changed_requalifies`, `test_null_model_requalifies`, `test_same_timeline_never_inherits`, `test_existing_record_never_overwritten`, `test_inherited_level_not_announced_to_agent`, `test_no_reset_tier_names_skill_nature`, `test_clean_slate_clears_skill_nature_after_marker`, `test_clean_slate_refuses_link_at_skill_nature` |

**Tests that must not change:** every `tests/test_ad1378_s0_*.py` and `tests/test_ad1378_s1_*.py`, except that S0's `close_take` signature test gains the optional keyword with a comment, **and except S1's `test_reply_carries_no_samples` (A35) and `test_writes_nothing` (A42), each with a comment** (revision 2f). `test_reply_carries_no_samples` (`test_ad1378_s1_protocol.py:383-385`) adds `"recording"` to the `ListenReply` field set, with the comment `# AD-1378 S2 L3b: a file report (path and four integers), never samples`, and gains the assertion that `RecordingWritten`'s fields are exactly those five (D-L3b-1). `test_writes_nothing` is changed as section 9 says (D-L4-2). `test_ad1229_message_receipts.py`, `test_ad1156_plan_execute_mode.py`, `test_ad1356_s2_tool_effect_table.py`, `test_ad1163_shared_session_announcement.py`, `test_bf690_browser_offer_schema.py`, and every `tests/test_ad738g_*.py` stay as they are. L6b may update only the `tests/test_ad1341_s6_*.py` lines that pin the nature rows, each with a comment. Before editing any S0 or S1 file, grep that file's tests for the lines being changed (the `?raw` rule).
**L5's e2e reuse (revision 2f, A52).** Import `HearingVessel`, `HearingLLM`, `_stand_in_listener` and the `_spawns` fixture from `tests/test_ad1378_s1_e2e.py:57-137`; S1 does the same with S0's `Vessel` (`:39`). Compose music + hearing + lessons on one runtime. **S1 ships no Twinkle track**: `ad1378_hearing_tracks.json` holds `open_a`, `rebowed`, `slurred`, `blip`, `two_phrases`, `silence`. L5 adds `tests/fixtures/ad1378_s2_twinkle_reply.json`, a `--frames` reply.

**Focused gates** (`-n 0`; set `PYTHONPATH` to the worktree's `src`): per section 15. **The broad gate runs once** for S2a by the orchestrator: `scripts/run_test_gate.py --label ad-1378-s2a --receipt logs/gates/ad-1378-s2a.receipt.json`; S2b gets its own.

## 17. Milestones, budgets, reviews, mutation rows

| M | Content | Calls | Needs | Exit |
|---|---|---|---|---|
| L1 | lesson state, progress (per timeline), record format | 145 | nothing | L1 gate |
| L2 | floor, recording store (with `lesson.json`) | 130 | nothing | L2 gate |
| L3a / L3b | `record_to` on synth / hearing | 70 / 80 | S0 merged / S1 merged | L3 gate |
| L4 | service (mute pause, timeline, culture), hooks, offer note, config, events and declarations, wiring | 185 | S1 merged; L1-L3 | L4 gate, checker counts |
| L5 | routes, e2e (incl. the mute e2e), retention guards G1-G6 | 165 | L4 | L5 gate |
| L6a | S2b skill, qualification, lineage at the pass | 110 | L5 (or S2a merged) | L6a gate |
| L6b | S2b nature ledger, commissioning read, `--clean-slate` | 130 | L6a | L6b gate, own broad gate |
| L7 | docs and trackers | 60 | L5 | link check |

**Total about 1,075** (S2a 835, against revision 1's 780; S2b 240, against 110). **DAG:** L1 ∥ L2 (now) → [S0 merges] L3a → [S1 merges; merge `origin/main`] L3b → L4 → L5 → L7 → S2a gate and PR; L6a → S2b PR 1; L6b → S2b PR 2. L1 and L2 live on `feat/ad-1378-s2-lessons-<date>` from `origin/main` and touch only new files. If S0's `skills/violin/__init__.py` is not merged yet, L1's placeholder is replaced by S0's at the merge.

**Review candidates** (the GPT-6.1 Sol Diff Reviewer, delegated by the orchestrator):

| Candidate | Content | Kind |
|---|---|---|
| K1 | L1 + L2 | Round 1 (pure core and store contracts) |
| K2 | L3a + L3b | Round 1, **high risk** (file writes at vessel-named paths; S1 D10 discard kept) |
| K3 | L4 | Round 1, **high risk** (privacy, retention, S0/S1 surfaces unchanged outside lessons; revision 2: nothing recorded unless a listen completed unmuted, the service never unmutes, the offer note reaches her before she acts, the agentic-dispatch edit is byte-identical without a lesson); also the Copilot Diff Reviewer if the main session is Claude |
| K4 | L5 | Round 1, **high risk** (deletion gate); properties: only the route removes, tombstone before unlink, figures kept, `lesson.json` never removed, crews never mixed |
| K5 | L6a | Round 1 |
| K5b | L6b | Round 1, **high risk** (AD-1341 S6's reset path); properties: nothing becomes nature without a pass, a clean slate clears it with its marker first, a reset tier never names it, a changed or unknown model re-qualifies |
| K6 | L7 | Delta-sized |

**Section audit (the Builder ticks each):** §4 → lesson_state tests; §5 and D14 → record tests; §6 and D4-D5 → progress tests; §7 and D6-D8 → wire and store tests; §8 and D10-D11 → floor tests; §9 and D12 → hook tests; §10 and D9 → route tests; §12 and D15-D16 → retention tests; §13 and D19 → S2b tests; D17 → `test_labels_pinned`; D20 → the mute tests and the mute e2e; D21 → the timeline, culture and G6 tests; D22 → the offer-note and recording-note tests; D23 → `test_ad1378_s2b_nature.py`.

**Mutation rows** (one at a time on the frozen candidate, each restored byte for byte; one campaign of record per candidate, with its base tree and file hashes):

| # | Mutant | Must fail |
|---|---|---|
| Z1 | Allow play in `awaiting_phrase` | `test_out_of_turn_play_refused` |
| Z2 | Allow listen in `retention_check` | `test_retention_check_comes_first` |
| Z3 | Measure the retry against the phrase | `test_retry_measured_against_model` |
| Z4 | Drop the floor hold in `listen_to_sound` | `test_capture_never_starts_while_her_phrase_plays` (revision 2f, A50: S1 refuses `busy` on a point read of `music_host.playing`, `hearing_tool.py:394`, `host_client.py:442-444`, `_job_lock.locked()`; that read cannot see a play holding the floor during its speech wait, before `play()` takes the lock, so the test must hold the floor through the play hook with `playing == False`, or Z4 survives; the double gate is harmless) |
| Z5 | Ignore the speech lease | `test_capture_waits_for_tts_lease` |
| Z6 | Lease without expiry | `test_tts_lease_expires_when_end_never_arrives` |
| Z7 | Pass `record_to` outside a lesson | `test_no_recording_outside_a_lesson` |
| Z8 | Write the WAV before analysis | `test_killed_listen_leaves_no_recording` |
| Z9 | Accept any `.wav` name | `test_worker_refuses_record_to_outside_pattern` |
| Z10 | Unlink before the tombstone | `test_tombstone_written_before_unlink` |
| Z11 | Drop the token gate on delete | `test_delete_requires_configured_token` |
| Z12 | Drop `confirmed` | `test_delete_requires_confirmation` |
| Z13 | Clear `measured` on removal | `test_removal_keeps_figures_and_marks_record` |
| Z14 | Progress from the best retry | `test_progress_uses_first_attempt` |
| Z15 | Mean for median | `test_progress_median_resists_one_outlier` |
| Z16 | Wrong note as `abs(cents) > 25` | `test_wrong_note_is_semitone_mismatch` |
| Z17 | Add `lesson-recordings` to a reset tier | `test_no_reset_tier_touches_lesson_recordings` |
| Z18 | Allow a UUID-shaped `recordings_dir` | `test_no_reset_tier_touches_lesson_recordings` |
| Z19 | Call `remove_by_captain` from the service's expiry | `test_only_the_route_removes_recordings` |
| Z20 | Put the path in the ref | `test_record_never_holds_a_path` |
| Z21 | Serve a tombstoned file | `test_removed_recording_answers_410` |
| Z22 | Reconcile unlinks an orphan | `test_reconcile_never_removes_a_committed_or_named_recording` |
| Z23 | Emit `lesson_changed` from a route | `test_routes_emit_nothing`, `test_single_emission_owner` |
| Z24 | Drop "playing a synthesizer voice" from a label | `test_labels_pinned`, `test_heading_says_synthesizer_voice` |
| Z25 | Write the render on `cancelled` | `test_cancelled_play_keeps_no_recording` |
| Z26 | Change one byte order in one worker's `_pcm24_bytes` | `test_both_workers_write_identical_pcm24` |
| Z27 | Skip the thread participant check at start | `test_start_refuses_a_thread_without_the_agent` |
| Z28 | Write a round summary to `notebooks/` | `test_lesson_writes_nothing_under_notebooks` |
| Z29 | Qualification reads retries | `test_qualification_measures_by_ear_attempts_only` |
| Z30 | Skip `process_qualification` | `test_lesson_close_advances_through_the_bridge` |
| Z31 | Start ignores the mute | `test_start_refused_while_muted_and_never_unmutes`, `test_e2e_start_refused_while_muted` |
| Z32 | Start calls `set_muted(agent_id, False)` | `test_start_refused_while_muted_and_never_unmutes` |
| Z33 | `complete_listen` commits without re-reading the mute | `test_mute_after_captured_is_not_a_beat_and_not_kept` |
| Z34 | Allow a play beat while paused | `test_paused_play_refused_and_nothing_reserved` |
| Z35 | A mute ends the lesson | `test_mute_pauses_and_unmute_resumes_same_beat` |
| Z36 | A mute mid-listen advances the state | `test_mute_mid_listen_discards_and_keeps_state` |
| Z37 | Drop the lesson offer note | `test_offer_note_only_while_lesson_open_in_thread` |
| Z38 | Offer the note in every thread | `test_offer_note_only_while_lesson_open_in_thread`, `test_definitions_byte_identical_without_lesson` |
| Z39 | Progress joins timelines | `test_progress_never_mixes_timelines` |
| Z40 | Retention checked against an earlier crew's lesson | `test_retention_ignores_earlier_crews` |
| Z41 | `reconcile` removes a `lesson.json` | `test_lesson_json_atomic_and_never_removed` |
| Z42 | Drop the `LESSON_CHANGED` declaration | the `probos.events` import in the L4 gate (collection fails) |
| Z43 | Write a nature row on a failed qualification | `test_row_written_only_on_pass` |
| Z44 | Inherit the level despite a model change | `test_successor_model_changed_requalifies` |
| Z45 | Inherit within the same timeline | `test_same_timeline_never_inherits` |
| Z46 | `--clean-slate` skips `skill-nature/` | `test_clean_slate_clears_skill_nature_after_marker` |
| Z47 | Delete `skill-nature/` before the clearance marker | `test_clean_slate_clears_skill_nature_after_marker` |
| Z48 | Reconcile adopts a WAV whose discard was recorded (revision 2a) | `test_locked_discard_is_completed_never_adopted` |
| Z49 | The discard marker is written through a temporary file and a rename, so an interrupted publication leaves a declined capture unmarked (revision 2b, K1 F1) | `test_a_marker_whose_rename_would_fail_is_still_a_marker`, `test_an_interrupted_marker_write_leaves_a_marker` |
| Z50 | The double fault (no removal, no marker) is swallowed, or logged at WARNING, or the id leaves the open set (revision 2b, A8) | `test_the_double_fault_raises_logs_an_error_and_is_adopted_after_a_restart` |
| Z51 | A repeated `start` for an active utterance keeps its first lease (revision 2c, A18) | `test_a_repeated_start_renews_the_lease` |
| Z52 | A route answer drops or renames a key the HXI fixtures carry (revision 2c, A20) | `test_route_shapes_match_the_hxi_fixtures` |
| Z53 | 409 `hearing_muted` answers a bare string instead of a `detail` object (revision 2c, A16) | `test_hearing_muted_answers_a_detail_object` |

## 18. The Captain's live steps (after S2a merges and S2-H lands; S0's and S1's live checks done)

**What he provides:** headphones, as before; the crew-scope token configured (it is already needed for stops); `lessons: {enabled: true, crew_allowlist: [counselor]}` in `config/system.yaml`, beside S0's `music` and S1's `hearing`; a restart.
1. Ezri's profile → **Lessons** → Start, label "Twinkle, phrase 1", retention box on (nothing to check at the first lesson; the banner says "first lesson on this phrase"). The listening pill lights only when she listens.
2. "Ezri, listen to the first phrase." When the pill says **Listening and recording**, he plays phrase 1 (D major, about 80 bpm) and stops. She answers it on her synthesizer voice in the same turn (beats 1 and 2).
3. He gives his remarks, then: "Listen, here's how it goes." He plays the correction (beat 3), and she plays it again (beat 4). His words after her retry are the verdict.
4. Two or three more rounds, then **End lesson**. Recordings shows four files a round, labelled. He plays one of hers and one of his. **Done when (S2, first half):** the lesson record shows the attempt, the model, the retry and the measured errors.
5. Delete one recording (the confirmation shows); the row says "removed by the Captain on <date>", and Progress is unchanged.
5a. **The mute (revision 2):** in the next round, mute hearing in the HXI while she listens for the correction. The tab says paused; she says hearing is muted and the lesson is paused; no new file appears. Unmute; "Ezri, listen" again, and the round goes on from the same beat. Before session 2, mute and try **Start**: it is refused with the unmute sentence, and the mute is still on after it.
6. **Sessions 2 and 3, on later days:** Start with the retention box on; "Ezri, play the first phrase from memory" (the retention check), then rounds as before. After session 3, Progress shows the three rows and the direction words. **Done when (S2):** the record shows whether her errors fell, and the demo uses those figures, whatever they are.
7. `MEASURE`: the time from "Ezri, listen" to the pill lighting (BF-932's turn latency plus the hearing spawn), and whether the wait before playing is a problem (§2's rejected option 2).

## 19. Prior art and blind spots

**Internal.**
- S0 §9's reserved fields and its verdict binding (D9); S1's `compare_attempt` (D5), its mute and disclosure notes (rev 2: D10, D17, tables 5a and 5b) and its D13; the seams decision (`arch-seams-answer.txt` §4: where the skill attaches).
- AD-566f's bridge and AD-628d's drill calendar, found inert (P11).
- AD-551's Step 7g (P4); AD-1341 S6's `--full` snapshot (P6); AD-733-1 and BF-918's reaper (P7); AD-706b's browser reaper (P7); the AD-1343 Captain-order gate (P12).
- `docs/research/` has no study of music lessons or performance assessment (one unrelated `mentoring` hit in `tiered-trust-initialization-research.md`). `reference-projects.md` has no audio row, so none is overdue (date used 2026-11-29).

**External, each decided.**
- **mir_eval note-level transcription metrics** ([docs](https://mir-eval.readthedocs.io/latest/api/transcription.html); defaults: 50 ms onset tolerance, 50 cents pitch, one-to-one matching). **Adapted:** S1's one-to-one alignment already matches; S2's `ONSET_SAME_MS = 25` uses S1's measured onset error rather than mir_eval's 50 ms (his attacks measure better), and the qualification's 60 ms median sits near the 50-ms convention. **Rejected:** adding mir_eval itself (one comparison already exists, and no F-measure is needed for one phrase).
- **Objective descriptors for student performance assessment** ([Vidwans et al. 2017](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2017/06/Vidwans-et-al_2017_Objective-descriptors-for-the-assessment-of-student-music-performances.pdf); [Gururani et al. 2018](https://musicinformatics.gatech.edu/wp-content_nondefault/uploads/2018/06/Gururani-et-al.-2018-Analysis-of-Objective-Descriptors-for-Music-Perfor.pdf)): pitch, dynamics and timing descriptors, with rhythm from inter-onset intervals. **Absorbed:** `median_abs_ioi_error_pct` and `tempo_ratio`, so a tempo choice does not read as a rhythm error. **Rejected:** a regression onto human grades (his verdict is verbatim, never modelled).
- **Suzuki review and retention** ([Suzuki method](https://en.wikipedia.org/wiki/Suzuki_method); [The Strad, exercises for young children](https://www.thestrad.com/playing-hub/5-simple-exercises-to-use-when-teaching-young-children/13637.article): at the next lesson the teacher checks whether the student internalised the piece; [SAA, strategies for review](https://suzukiassociation.org/news/creative-strategies-for-effective-reviewa)). **Absorbed:** the retention check opens each lesson after the first, on by default.
- **Considered, deferred:** score-informed DTW alignment (tempo-warped comparison; S1 follow-up 5); FLAC storage; a practice-support view of tempo stability.

**Blind spots this contract adds:**
- her cents figure is his intonation (D4);
- a tempo choice inflating onset errors (the IOI figure);
- Step 7g merging look-alike notebook rounds (P4);
- the AttachmentStore's cap evicting audio (P7);
- a Windows lock on a file being played when it is deleted (D9: `pending_unlink`);
- a crash between the worker's rename and the commit (D7: adopt);
- S1 D10's discard on close versus keeping recordings (D7);
- the inert qualification chain (P11);
- skill decay on wall-clock time (D19);
- a stasis between sessions confounding retention while BF-1018 is open (`stasis_before`);
- disk growth with indefinite retention: about 4 MB a minute of his mono and 8 MB of her stereo, shown as `recordings_bytes` with no automatic action;
- vessel backups copying large WAVs (`backup_max_total_bytes`, `config_models/operations.py:584`; not verified to include the data directory);
- the transcript reaper, if he enables it (the verdict is copied, so the record survives);
- the browser's `<audio>` being unable to send a bearer token (S2-H fetches a blob);
- previous-generation lessons after a reset: **answered** (culture, D21). Agent ids are slot ids kept across a reset (P18), so revision 1's per-`agent_id` progress would have joined two crews' series; the `timeline_id` separates them;
- **revision 2:** a mute landing after `captured` but before the result (S1 still returns her the numbers; the lesson neither uses nor keeps them, D20); hearing on by default while no lesson runs (S1 records nothing then; S2 records only inside a lesson); `--full` clearing the lesson records' Ship's Records copy (`lesson.json` keeps the history); a successor reinheriting from her own crew after a corrupt `skills.db` (the timeline check refuses it); a model change silently carrying an unproven level (re-qualification); a `--clean-slate` that left a proven skill behind (L6b clears it);
- **prior art for the culture and nature rules is internal:** the archive's `inheritance_label` (AD-1341 S2) and the procedure store's lineage (AD-1326); external search was skipped for these two points, which are ProbOS-specific plumbing with no outside analogue.

## 20. What this does NOT change

- S0's and S1's tools outside a lesson, their descriptions, schemas and pinned results; S1's sessions and events; both faculties' analysis and rendering; `run_contract`; the reserved ops `render` and `analyse` (SP).
- The speech path and STT; `ui/` (S2-H is the HXI lane's).
- Memory, decay, dreams and episodes (BF-1018's); the AttachmentStore; reset tiers; `skills.db`'s reset behaviour; the procedure store, the nature description and the Ship's Archive (L6b adds a second directory to `--clean-slate` only).
- S1's mute, its routes, its events and its disclosure notes: S2 only reads `muted()`; it never mutes or unmutes.
- `effect_tiers.py`, `agent_mode.py`, `agentic_loop.py`'s sets; `agentic_dispatch.py` beyond the offer note (no new tool); `pyproject.toml`; `THIRD_PARTY_LICENSES.md` (no new dependency); `tests/test_layer_boundaries.py`.
- Solo practice (SP), crew-wide lessons (S3), real-time playing (S4), and the wiring of the general qualification chain or skill decay (section 24).

## 21. Tracking

- **`PROGRESS.md`** (top, at S2a merge): `**AD-1378 S2a (2026-12-..), #1935 -- the lesson loop: Captain-started four-beat Suzuki rounds over play_synth_phrase and listen_to_sound, one audio floor over phrases, captures and speech playback, a per-lesson record under creative/ with measured errors, recordings kept indefinitely under the data directory (Captain-only deletion, figures kept), and progress across sessions; #1935 stays open for S2b, SP and the live checks.**`, then a bullet per milestone. S2b gets its own line.
- **`DECISIONS.md`** (top of Era V, at S2a merge): `### AD-1378 S2 -- lessons as beat binding over the crew member's own tools; her notes measured against what the Captain played; recordings kept by the vessel, deleted only by the Captain (2026-12-.., #1935)`, carrying D1, D4, D5, D7, D9, D10, D16, D20, D21 and D22 in two to four sentences each; L6b adds its own entry for D23 (a proven skill as nature, and the second `--clean-slate` directory).
- **No tracker edit in this revision.**

## 22. Timeline (target: S0 to S2 by about 2026-12-20)

| Window | Work |
|---|---|
| Nov 30 to Dec 5 | **L1 and L2 on their own branch**, beside S0's M3b to M6 and S1's H1 to H3, if a third Builder slot exists. Otherwise Dec 6 to 9, beside S1's H4 to H6. **S2-H** can start on Dec 6 against this contract's routes, with mocks. |
| Dec 6 | S0 merges → L3a (Dec 7-8). |
| Dec 10 | S1 merges → merge `origin/main`; L3b (Dec 10). |
| Dec 11 to 13 | L4 (now 185 calls: the mute pause, the timeline, `lesson.json`, the offer note); K3 review. |
| Dec 13 to 15 | L5 and L7; K4 review; G3 written for real if BF-1018 has merged by then, else `WAITS-BF1018` (S2 no longer waits on it: S0 rev 3b, S1 R10). S2-H finishes, including the mute-aware Start and the paused banner. |
| Dec 15 to 16 | Broad gate, PR, **S2a merged about Dec 16**. **Session 1** that evening. |
| Dec 16 to 19 | L6a and its PR (not on the critical path). **Sessions 2 and 3** on two later days, at the latest Dec 18 and Dec 20. |
| after Dec 20 | L6b (nature) and its PR. No reset is planned before the demo, so nothing in the demo depends on it. |

**Verdict: unchanged, at its lower end: about zero to one day of slack, only if L1 and L2 are built before S1 merges, and S2-H runs in parallel.** Revision 2 adds about 55 calls to S2a (L4 25, L5 15, L1 and L2 15), about half a day; S1 revision 2 removed sessions, so S2 lost the session wiring it would have needed (about 10 calls, already netted). Removing the BF-1018 merge dependency takes one external risk off the critical path. Built after S1, S2a merges about Dec 18, and the third session moves past Dec 20. The three-session figure is the only part that cannot be compressed by building faster: it needs three lessons on separate days.
**Levers, in order (none touches privacy, retention, the mute, what she is told, or honesty):**
1. S2b (L6a and L6b) after Dec 20 (already separate PRs).
2. Sessions 2 and 3 on consecutive days.
3. Drop "phrase repeats" and Next round (about 20 calls; End lesson and a new lesson cover them).
4. S2-H's Progress table and its earlier-crews view later; the demo reads `GET /api/lessons/progress` directly (no reset happens before Dec 20, so there are no earlier crews to show).
5. K2 and K4 reviewed as deltas after round 1.

**Not a lever:** list, play and delete, the tombstone, the floor's speech wait, the honest labels, the mute pause, the start refusal while muted, the offer note, `timeline_id` and `lesson.json`, G1, G2, G4, G5 and G6.
**Risks not closed:** BF-932's wait before he can play (`MEASURE`); whether S2-H's speech signal lands; review rounds (up to 2 days a candidate); the agentic-dispatch collision re-check (S1 5b's, now shared by S2's offer note).

## 23. Amendment requests (revision 2: **applied** by the Architect at the orchestrator's request, as S0 revision 3b R18 and S1 R10; kept below as the record of what was asked)

1. **S0 contract §19, line 683** ("**It waits on BF-1018** … S2 does not merge before BF-1018 does") and **line 686** ("If BF-1018 slips past Dec 14, the first lesson slips with it"). Replace both with: "S2 ships with its one BF-1018 test marked as waiting if BF-1018 has not merged, and never works around the decay; a stasis between lessons is flagged in the record." Why: the orchestrator's 2026-11-29 constraint supersedes it, and only G3 depends on BF-1018 (D16).
2. **S1 contract D13** ("**The S2 lesson service owns the pause:** one lock over both her phrases and captures …"). Add: "S2 puts the lock in `probos.audio.floor.AudioFloor`, which both tools hold and the lesson service drives (S2 D10)." Why: the tools must serialise outside lessons too. No S1 code changes.
3. **S1 contract §14 item 4** (the TTS playback signal). Point it at S2 §8's route and §11 item 5. Why: one contract for the signal, wherever S1-H or S2-H builds it.
4. **S1 contract D9 and §22's fifth acceptance line** ("No audio is written by the vessel, the tool or the worker's protocol path"). Add: "until S2, which adds `record_to` for lessons only (S2 D6)." Why: so that S1's text stays true after S2. S1's tests are unchanged.
5. **S1 H2 (the worker), only if not yet written:** keep `parse_request`'s unknown-field refusal table-driven, so L3b adds `record_to` as one row. This is a convenience, not a requirement.

## 24. Follow-ups (the orchestrator files one consolidated issue after a duplicate search; BF numbers via the BF rule)

1. **BF (proposed):** the AD-566f qualification → proficiency chain is inert. `process_qualification` has no caller, and `drill_calendar.py:94` says it fires automatically (P11). S2b calls it only for `violin_by_ear`.
2. **BF (proposed), or a note on #1927:** `check_decay` is unwired, and it counts wall-clock time, so stasis would decay skills too, once it is wired (P10, D19).
3. An episode label or tag field, if the Captain wants lesson episodes labelled `creative/music` (P8; the main lane).
4. S0 follow-up 7, still open: binding a verdict after a restart.
5. A Captain-pushed capture button, only if §18 step 7 measures the wait as a problem.
6. FLAC storage, or a disk-use warning, if recordings grow large.
7. A public `runtime.stasis_duration` accessor (P14), with BF-1018.
8. **Revision 2:** a public reader of the archive's generation numbers (`ArchiveStore._generation_numbers` is private, P18), so labels can say "generation N" as the archive's own labels do; until then, "an earlier crew".
9. **Revision 2 (S1, in the envelope; it strengthens a privacy control):** S1's mute kills a listen only until `captured`; a mute during analysis still returns her the numbers (P16). S2 neither uses nor keeps them (D20). Recommend an S1 amendment (R11) so a mute before the result is built discards the numbers too (`muted_while_listening`). The orchestrator decides whether to route it before H4.
10. **Revision 2:** nature for other proven skills, and skills in the nature description (AD-1341 S6 D11), once their proofs are durable; the L6b ledger is general in shape and holds only `violin_by_ear` rows.
11. **Revision 2a (the Architect, Q1):** decompose S0's `MusicHostClient` (24 direct methods) and `_Worker` (17), which are accepted as two `srp-size` debt rows in `docs/development/architecture-baseline.yaml` (owner AD-1378) because M3's candidate was frozen mid-review; the removal condition is "before S3 or S4 next edits `host_client.py`" (the file moves to `audio/expressive/host_client.py` in S0's M3b). **Revision 2e (A29):** L3a and S1's H5e are neither S3 nor S4; the recording check stays in module functions; stop if the class goes over 500 lines (about 472 with H5e's `playing` property).

## 25. Questions for the Captain (one batch; a recommendation for each; none blocks L1 to L5)

1. **Q1, the qualification bounds** (S2b). *Recommend:* three consecutive by-ear attempts on Twinkle phrase 1, each with every note right, median onset error ≤ 60 ms and none over 120 ms, measured against what he played. *Blocks:* nothing in S2a; L6 uses the default.
2. **Q2, what her recording holds.** *Recommend:* exactly what the music host sent to his headphones, count-in and click included, so the demo plays what she produced. In shared mode (S0 rev 3a) her spoken voice is mixed in by Windows, not by the host, so it is never in the file; the floor keeps it off her phrase, and the record says when it was not. *Blocks:* nothing.
3. **Q3, recordings of incomplete beats** (a listen whose analysis failed after a good capture). *Recommend:* keep them, labelled "beat not completed", deletable like any other. *Blocks:* nothing.
4. **Q4, the retention check** on by default at every lesson after the first, skippable per lesson. *Recommend:* yes. *Blocks:* nothing.
5. **Q5, stasis between the three sessions while BF-1018 is open.** *Recommend:* keep the vessel running between sessions 1 and 3 if BF-1018 has not merged. Otherwise the figures are kept and flagged, not adjusted. *Blocks:* nothing; it changes only how clean the retention series is.
6. **Q6, deletion needs the crew-scope token configured** (the same gate as stops). *Recommend:* yes. *Blocks:* deletion in the HXI if no token is set.

7. **Q7 (new), a mute during a lesson.** *Recommend:* it pauses the lesson (nothing listened to or recorded, her phrases refused, the round resumes at the same beat when he unmutes), rather than ending it; Start is refused while muted and never unmutes (D2, D20). *Blocks:* nothing; ending instead is a one-line change in L4.

**Answered on 2026-11-29 (comment 7261028188), removed from this list:** nature across a reset (D23, L6b), an earlier generation's lessons as culture (D21), hearing on by default with his mute (S1 rev 2; D2, D20).

## 26. Acceptance criteria

- [ ] Every milestone gate is green (L1 to L7). The facade checkers print the expected delta. The broad gate receipt `logs/gates/ad-1378-s2a.receipt.json` is green.
- [ ] With `lessons.enabled` false (the default), S0's and S1's tools behave byte-identically, and `/api/lessons/*` answers 503 (tests).
- [ ] `test_e2e_one_full_lesson_on_twinkle_phrase_one` and `test_e2e_three_sessions_show_whether_errors_fell` pass.
- [ ] Mutation rows Z1 to Z47 each fail their named test (Z29 and Z30 with L6a; Z43 to Z47 with L6b).
- [ ] G1, G2, G4, G5 and G6 pass. G3 passes, or is marked `WAITS-BF1018` with the reason.
- [ ] While her hearing is muted, a lesson cannot start, no beat is taken and no file is reserved; a listen that did not complete unmuted is never committed; the service never calls `set_muted` (tests; live step 5a).
- [ ] While a lesson is open in her conversation, both lesson tools' offered definitions carry the lesson note, every `lesson` block carries the recording note, and without a lesson both definitions are byte-identical (tests).
- [ ] Every lesson record carries `timeline_id`; progress, retention and the qualification never mix crews; an earlier crew's lessons are labelled as records, not her memories (tests).
- [ ] L6b: a passed qualification is the only nature writer; a successor with the same model is commissioned at the proven level, with a changed or unknown model at FOLLOW until she re-qualifies; `--clean-slate` clears `skill-nature/` after its marker (tests).
- [ ] No module but the delete route's path removes a recording, and records never hold a path (tests).
- [ ] The Captain's live steps (section 18) are reported on #1935, with the three-session progress figures as measured.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 27. Verified Against Codebase (2026-11-29)

This worktree HEAD `9ae5c29a`; `origin/main` `a787a618`.

```
git rev-parse --short HEAD                                   -> 9ae5c29a
git log --oneline -5 origin/main                             -> a787a618 (Merge #1944, BF-1008 batch G)
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py     -> CEILING AD-1378 (three sources), NEXT AD-1379
gh issue view 1927                                           -> BF-1018 OPEN (decay counts stasis; Done when: 4-day stasis test)

cognitive/dreaming.py:955       all_entries = await self._records_store.list_entries("notebooks/")
cognitive/dreaming.py:1083-1086 new_dir = old_path.parent / "_archived" ... old_path.rename(new_path)
cognitive/dreaming.py:1088      await self._records_store._git("add", "-A")
cognitive/dreaming.py:1669-1698 Step 12 standard prune: evict_by_ids(low_activation, reason="activation_decay")
cognitive/activation_tracker.py:255-289 importance-adjusted threshold; no exemption
knowledge/archive_promotion.py:81 "Nothing else is promoted: manuals ..., creative work, ..."
knowledge/records_store.py:727 write_entry; :1490 read_entry; :1548 list_entries; :1904-1910 retention_policies (config text only)
creative/output_writer.py:67-77 publish(author_callsign, topic_slug, content, *, medium, skill_id, department, classification)
__main__.py:2732 _RESET_SUBDIRS; :2737 RESET_TIERS; :2759 "skills.db"; :2770 "dirs": ["ship-records", "scout_reports"]
__main__.py:2776 _ALWAYS_PRESERVED = ["archives/"]; :2876-2887 _find_chromadb_uuid_dirs (top level, UUID names)
__main__.py:2890-2891 _NATURE_DIR = "procedures"; :3224-3233 tier dir clear; :3657 _snapshot_ship_records
attachments/store.py:16-24 ATTACHMENT_ORIGINS; unknown -> chat_attachment
attachments/reaper.py:148-182 age TTL (perception_frame, tts_audio); :184-228 LRU over _LRU_EVICTION_ORDER (agent_artifact never)
tools/browser/recording_reaper.py:89-119 deletes *.webm under recording_dir by age
config.py:1463-1471 recording_dir "data/browser-sessions", retention 7 days
startup/finalize.py:807 _start_recording_reaper; :880 _start_transcript_reaper (memory.transcript_retention_days)
types.py:692-861 class Episode (fields source, importance, ...; no tags/labels/category)
skill_framework.py:589-604 SkillCategory, ProficiencyLevel; :613-629 SkillDefinition (decay_rate_days=14, origin)
skill_framework.py:633-644 AgentSkillRecord (acquisition_source incl. "mentoring")
skill_framework.py:1178-1194 register_skill INSERT OR REPLACE; :1374 acquire_skill; :1457 update_proficiency; :1494 record_exercise; :1514 check_decay
cognitive/qualification.py:39-67 QualificationTest Protocol (name, tier, description, threshold, run); :374-473 QualificationHarness.run_test
cognitive/qual_skill_bridge.py:33-40 DEFAULT_SCORE_THRESHOLDS; :59 register_mapping; :67-143 process_qualification
runtime.py:1212-1213 _qualification_store, _qualification_harness; :3514-3530 _qual_skill_bridge built, mappings
runtime.py:1598 _stasis_duration; :3091 set; startup/finalize.py:4178 stasis_duration=runtime._stasis_duration
runtime.py:240 _platform_data_dir; :2256-2259 data_dir property; :2046 emit_event
events.py:485-486 CREATIVE_WORK_PUBLISHED, CREATIVE_SKILL_AFFINITY_QUERIED
routers/agent_stop.py:7-11, :52-59 Captain-order gate; :62-66 _slot_id
routers/auth.py:31 require_crew_scope; credential_store.py:501 crew_scope_token
startup/finalize.py:227-249 _wire_creative_expression (runtime.creative_output_writer); :4199 async def finalize_startup; :4242 call
startup/shutdown.py:874 async def shutdown
ui/src/audio/voice.ts:59 SpeechEventType; :92 onSpeechEvent; :801 'end'; :804 'start'
ui/src/components/sidebar/threadApi.ts:101-104 token from location.search -> Authorization: Bearer
ui/src/components/profile/AgentProfilePanel.tsx (exists; tab components beside it)
S0 contract §9 :343-381 (take record, reserved fields); §6 :196-213 (protocol, unknown request field -> bad_request)
S1 contract D5 :98, D9 :102, D10 :103, D13 :106, §6 :123-142, §9 :214-232, §14 :371-378
```

### Absence Verified (2026-11-29)

```
A1 CLAIM: nothing renames, archives or deletes a Ship's Records entry under creative/
RUN:   Grep \.rename\(|_safe_path\(|list_entries\( in src/probos; Grep unlink|rmtree|delete|archiv|prune in knowledge/records_store.py;
       Grep def (delete|remove|archive|prune|purge|expire|decay)|\.unlink\(|rmtree|os\.remove in src/probos/knowledge
FOUND: rename only dreaming.py:1086 (inside the notebooks/ pass); list_entries callers: dreaming.py:955 (notebooks/),
       archive_promotion.py:310,368 (copy only; creative excluded at :81), stand_down.py:281 (exit notes), knowledge_linter.py:58 and
       notebook_quality.py:217 (notebooks, no unlink in knowledge/ outside store.py, records_snapshot.py:394, erasure.py:228);
       records_store.py has no delete method; __main__.py --full clears ship-records after _snapshot_ship_records
HOLDS: yes

A2 CLAIM: skill decay never runs
RUN:   Grep check_decay in src/probos
FOUND: skill_framework.py:970 (comment), :1514 (definition); no call
HOLDS: yes

A3 CLAIM: the qualification -> proficiency bridge is never invoked
RUN:   Grep process_qualification\(|qual_skill_bridge in src/probos; Grep qualification_test_complete|QUALIFICATION_TEST_COMPLETE
FOUND: qual_skill_bridge.py:67 (definition); runtime.py:3514-3530, :3638, :3690 (construction, history and mapping reads);
       drill_calendar.py:94 (a comment); the event: events.py:213, event_persistence.py:355, emitters qualification.py:463,556; no consumer
HOLDS: yes

A4 CLAIM: no reset tier, reaper or UUID clear would reach <data_dir>/lesson-recordings
RUN:   Read __main__.py:2732-2776, :2876-2887, :3215-3255; Grep recording_dir in src/probos; Read reaper.py:148-228
FOUND: tiers name only listed files and dirs; UUID clear is top-level UUID names only; browser reaper globs *.webm under its own root;
       AttachmentStore reaper lists its own index only
HOLDS: yes (G1 and G5 pin it)

A5 CLAIM: episodes have no label or tag field
RUN:   Grep ^    (tags|labels|label|category|topic)\s*: in types.py
FOUND: types.py:1130 (topic, class WorkThread at :1127); none inside Episode (:692-861)
HOLDS: yes

A6 CLAIM: no agent tool deletes files directly
RUN:   Grep "(run_command|execute_command|shell|write_file|edit_file|delete_file|...)" in src/probos
FOUND: write_file (agents/file_writer.py:42, requires_consensus=True), run_command (agents/shell_command.py:62, requires_consensus;
       execution/command_approvals.py:51, the Captain's command approval); no delete tool
HOLDS: yes: a governed command the Captain approves is the only residual; no tool names the recording store (test)

A7 CLAIM: S1 has no code on disk yet
RUN:   Glob **/hearing* and src/probos/audio/*/__init__.py in D:\ProbOS-worktrees\speech-ad1378-s1
FOUND: only audio/tts/__init__.py
HOLDS: yes (S1 cited from its contract; L3b and L4 re-anchor on merged S1)
```

**Not verified in this pass:**
- how the HXI receives runtime events over its socket (the GET snapshots cover parity);
- S0's `close_take` and the S1 tool and decoder code, which do not exist at their final paths yet (L3 and L4 re-anchor after the merges);
- ~~whether `CreativeOutputWriter` exposes its records store~~ (revision 2: `runtime.records_store`, `runtime.py:2243`);
- `backup_max_total_bytes`' scope (cited only);
- whether a Windows file lock arises in practice during HXI playback (handled either way).
- Git commands with `-C` against the S0 worktree were denied, so S0's branch state was read from files only.

### Revision 2 (2026-11-29; the same worktree HEAD `9ae5c29a`; S1 cited from its revision 2 contract, which has no code on disk yet)

```
d:/ProbOS/.venv/Scripts/python.exe scripts/ad_ceiling.py     -> CEILING AD-1385 (GitHub issue titles); git and prompts AD-1378; NEXT AD-1386
Captain comment 7261028188 (session file captain-comment-7261028188.md) -> nature yes; lesson history culture; hearing on by default, his mute
S1 contract rev 2: D10 :125, D17 :132, 5a :134-154, 5b :156-167, Section 0 :169-185, §8 steps 4-6 :248-251, 4c :363-368, 5b :381
event_persistence.py:44 _DURABLE = Persistence.DURABLE; :47 DECLARATIONS; :82 "CONFIG_CHANGED": _DURABLE
stand_down.py:471-474  ontology = runtime.ontology; timeline_id = ontology.get_vessel_identity().instance_id ...; "unknown" refused
knowledge/archive_store.py:31-36 generations number the crews; :400 LABEL_THIS_CREW; :403 LABEL_EARLIER_CREW; :427-440 inheritance_label; :785 _generation_numbers (private)
__main__.py:2759 "skills.db" (tier 2); :2763 "ontology_instance_id" (tier 2 special); :2890-2891 _NATURE_DIR = "procedures"
__main__.py:2894 _nature_rows; :2904 _nature_preserved ("Skill catalog ... never cleared"); :3412 targets.append(data_dir / _NATURE_DIR)
__main__.py:4141 _clear_nature; :4153 _nature_dir_problem; :4190 cleared = (f"{_NATURE_DIR}/",) ...
prompts/ad-1341-s6-records-snapshot-nature-and-clean-slate.md:49 nature channels: procedures; catalog; skill_grants.db; skills.db tier 2; AD-1287 profiles not wired
DECISIONS.md:1195 "Skills are not described"; :1196 clean slate leaves catalog, grants, AD-1287 profiles
cognitive/procedure_store.py:107 generation INTEGER; :126 procedure_lineage_parents
skill_framework.py:641 acquisition_source ("commissioning", "qualification", "experience", "mentoring")
cognitive/model_registry.py:33-38 ModelDescriptor(name, provider, tier, ...)
cognitive/agentic_dispatch.py:2767 thread_id in the run; :3762-3785 offer loop, AD-1163 note, keep_full; :4011 model=response.model
identity.py:804-812 resolve_slot_id: sovereign ids map to deployment slots
runtime.py:1217 skill_registry; :1256 ontology; :2243 records_store
tests/trials/catalog.py:100-101 disclosure_at_entry required; awareness never_penalised
cognitive/decomposer.py:52 _CAPABILITY_GAP_RE
tests/test_ad1341_s6_clean_slate.py, test_ad1341_s6_nature_description.py, test_ad1163_shared_session_announcement.py, test_bf690_browser_offer_schema.py (exist)
```

**Absence verified (revision 2):**
```
A8 CLAIM: no skill proficiency crosses a reset today, and nothing re-qualifies a skill on a model change
RUN:   Read __main__.py:2737-2773 and :2886-2907; Grep "AD-1341" src/probos; Grep "nature|latent|commission|lineage|inherit|model_id|requalif" skill_framework.py;
       Grep "model_changed|requalif|re_qualif|model_fingerprint|qualified_model|AD-1287|AD-1338" src/probos
FOUND: skills.db in tier 2; nature = procedures/ only (_NATURE_DIR); skill_framework.py has commissioning only (:641, :1421-1453), no lineage or inheritance;
       re-qualification exists only in AD-1287's profile modules (profile_currency.py, profile_qualification_store.py), not wired in production (S6 contract :49); AD-1338 has no code
HOLDS: yes
A9 CLAIM: no public per-agent accessor of the model her runs use was found
RUN:   Grep "def (get_model_for|resolve_model|model_for|describe_model|active_model|get_descriptor|resolve)\w*\(" src/probos/cognitive; Grep "model_name|\.model\b" agentic_dispatch.py
FOUND: the run records response.model per call (agentic_dispatch.py:3952, :4011); no per-agent reader
HOLDS: as far as this search reaches; L6b writes model: null (fail closed) if the Builder finds none
A10 CLAIM: the generation number of a timeline has no public reader
RUN:   Grep "async def \w+\(" knowledge/archive_store.py
FOUND: _generation_numbers (:785) is the only one; it is private
HOLDS: yes (follow-up 8)
```

**Not verified in revision 2:** S1's code (none on disk); whether the HXI's event stream forwards `hearing_mute_changed` (S1's open point; `GET` covers parity); where exactly S0's synth block sits in `agentic_dispatch.py` after S0 merges (L4 re-anchors, with S1 5b's collision re-check); the per-agent model reader (A9).

### Revision 2a (2026-11-29 ~14:50 MST; the S2 branch HEAD `c21de5a6`, L1 and L2 staged and unreviewed)

```
python -P scripts/check_architecture_principles.py --check (S2 worktree, L1 + L2 staged) -> exit 1: NEW VIOLATION [srp-size] probos.audio.recordings::FilesystemRecordingStore
AST count: FilesystemRecordingStore 34 direct methods, 486 lines (limits scripts/check_architecture_principles.py:187-188: 15 methods, 500 lines)
baseline: docs/development/architecture-baseline.yaml, 97 srp-size rows, every owner AD-1270h; commits since AD-1270b (2026-09-02) only remove rows or lower counts
S0 (same check): probos.music.host_client::MusicHostClient 24 methods / 466 lines, ::_Worker 17 / 202; S1: clean
lesson_state.py next_sentence: replaces the slot only when phrase_label is not None, so the agent was sent the literal <phrase> (A1)
lesson_record.py _PATHS: the drive/UNC rule is (?:[A-Za-z]:[\\/]|\\\\)\S*, which stops at the first space; the relative form matches no rule (A3)
recordings.py _discard_sync: returns False on an OSError and leaves the WAV; _reconcile_sync adopts a sidecar-less WAV (A4: a D20 breach on a locked file)
test_ad1378_s2_recordings.py: reaches no private attribute of the store; its 21 monkeypatch calls patch os, os.path and the module's secrets (so A5 moves no test)
```
The Diff Reviewer's partial round-1 findings on L1 (execution-verified before the pause): unquoted drive paths with spaces, relative paths and POSIX paths with spaces survive in a ref (A3 covers them); `parse_lesson` accepts a record missing sixteen top-level fields, and `started_at="not-a-date"` then raises in `progress()` (injected-only; recorded for the S2 follow-up, with an L4 note that `progress` input is the store's JSON, not this parser's output); `recording_ref` keeps a mapping-valued `seconds` verbatim (injected-only; recorded).

### Revision 2c (2026-11-29 ~17:15 MST; the S2 branch HEAD `c076bcc7` = revision 2b; L2-r1 staged and in review)

```
HXI prompt section 12 (prompts/ad-1378-hxi-hearing-and-lessons-ui.md on feat/ad-1378-hxi-ui-20261129, HEAD db51173e): S2-A1 to S2-A10 read and applied as A11 to A20, with the same shapes
Section 0 above: the lesson_changed payload is {lesson_id, agent_id, thread_id, timeline_id, phrase_key, status, state, round, paused, records_audio, ended_by}; A12's snapshot adds phrase_label, started_at and last_measured
src/probos/audio/floor.py:159 (candidate refs/review/ad1378-s2-l2r1): tts_started assigns self._leases[utterance_id] = _Lease(...), so a repeated start for the same utterance_id replaces the lease: A18 states what exists; the floor tests use distinct ids, so nothing pinned it, and L5 pins it through the route (Z51)
prompts/ad-1378-s1-hearing-the-violin.md:49 (S1 revision 2c): R17 is the {"detail": ...} error envelope that A16 follows
ui/src/__tests__/fixtures/ad1378/lessons-*.json: built by UH2 on the HXI branch, not on main: A20 waits for that merge
```

### Revision 2f (2026-11-30; S1 at `10950d84`, merged to main as `7fa2938d`, and into this branch as `7a729bf9`)

**Holds (the Architect verified; `arch-s2cites-answer.txt`):**
- **Mute surfaces.** `HearingControl.muted` (`control.py:144`). A missing profile reads as muted (`:224-232`), so start answers 409 `hearing_muted`, and S1-H shows `problem: profile_missing` (`:156`). Durable `HEARING_MUTE_CHANGED` and `HEARING_LISTENING_CHANGED` (`events.py:489-490`). D20 names only `muted()`.
- **Mute writes.** S2 never calls `set_muted`, so `ProfileStore._persist`'s rollback does not reach it.
- **Phrase length.** `max_listen_seconds` is 1 to 60, default 30 (`experience.py:914`). S2 sets no length, and Twinkle phrase 1 fits.
- **Hearing and input-read fields.** Every result carries `hearing` and `input_read` (`hearing_tool.py:12`, `:280`).
- **Tool step order.** The mute is checked at step 4 (`:391`) and busy at step 5 (`:394`); `begin_listen` re-checks with no await (`:400`).
- **Hearing router pattern.** `routers/hearing.py:31` has prefix `/api/hearing`; `require_crew_scope` is on every route (`:124`, `:139`, `:145`); `_slot_id` is at `:46-50`.
- **`_append_offer_note`** is at `agentic_dispatch.py:785`, and `_BLOCK_ONLY_TOOL_IDS` at `:159`.
- **Shared helpers.** `in_conversation_thread` is re-exported from S0 (`test_ad1378_s1_boundaries.py:112-118`). `_CAPABILITY_GAP_RE` is at `decomposer.py:52`.
- **`Comparison` fields** `matched`, `missed`, `extra`, `summary` and `as_record` (`compare.py:71-84`) match L1's protocol.
- **Launch census.** No S2 module launches a process, so `effect_census:220` is unchanged.
- **Wire surfaces.** The known-field rule at `protocol.py:347-355`, the latch at `control.py:208-216` and `playing` at `host_client.py:442` all take the change additively.

**Absence verified (2026-11-30):**

| Claim | Run | Found | Holds |
|---|---|---|---|
| `agent_in_chat_thread` does not exist | Grep `agent_in_chat_thread` in s1 `src` | 0 hits; `conversation_scope.py` defines only `in_conversation_thread` (`:17`) | yes |
| S1 has no Twinkle track | Grep the track keys in `ad1378_hearing_tracks.json` | 6 tracks, none Twinkle | yes |
| `BeatTicket` / `LessonRefusal` are not built yet | Grep the class names in s2 `src` | only `Reservation` (`recordings.py:105`) and `lesson_state.Refusal` (`:137`) | yes |

**Not re-verified:** the AD-1346 store-family censuses for L2's store. L2 is already built on its branch, and the S2a broad gate decides them.
