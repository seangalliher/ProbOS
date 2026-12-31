# BF-1191 -- a camera that ends by itself no longer reads CAMERA LIVE, and the page says that it stopped

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** the HXI orchestrator, 2026-12-31: before the contract review, the `new` cell of mutation row 4 became the bar-free text that the Architect named in the bullet under the table (a table cell cannot hold two bars), and that bullet now says so; after round 1 of the review (five findings, two P3 and three P4, none of size), the orchestrator repaired the four text findings (the Captain's optional check now says what the vessel stores and no longer promises that pictures always go; the wording of P-1 about `clearPermissions` and the stand-in; the evidence status of the focus claim in DC-1), and the Architect rewrote the case E-4 so that it settles its held start on every path (HUNK 1) and the bullet about it (HUNK 2); after round 2 (one P4 text finding, in the pull request's first bullet, which said as seen what was not measured) the orchestrator rewrote that bullet. The other blocks, the tests and the mutation rows are as the Architect wrote them.

**Status:** draft, before the contract review
**Issue:** #2034 (F470). It stays open.
**Depends on:** BF-1178 (the places that show the text, and the test file). BF-1190 and BF-1192 may merge before or after it.
**Tests:** 4 new runs in 1 existing file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `10c045679675a34894b19ac6559e9741ec91dc69` (read at `5fa024acae6bbabbbb28048057e362db60621e2b`). The orchestrator re-anchors on the merged tree.

## 0. Scope

When the browser reports that the camera's track has ended, the page stops the camera and says so. UI only.

**Short names:** **UC** `ui/src/hooks/useCameraStream.ts`; **CS** `ui/src/store/useCameraStore.ts`; **CI** `ui/src/components/perception/CameraLiveIndicator.tsx`; **MV** `ui/src/components/profile/MeetingView.tsx`; **PCT** `ui/src/components/profile/ProfileChatTab.tsx`; **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`; **TA** `ui/src/components/perception/__tests__/cameraErrors.bf1178.test.tsx`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| UC-1 to UC-3, TA-1 to TA-3 | 4 | 4 fail | 1 to 8 | 628 files, 7,733 passed |

## 1. Problem

- UC puts no handler on the camera's track (UC:296-322). The screen share has one (`ui/src/hooks/useScreenStream.ts:218-222`).
- So the store stays `active`. The indicator says CAMERA LIVE (CI:224), the call's button says "Camera on" (MV:340), and Settings says LIVE (PL:195).
- The capture loop goes on. It looks at the video's size, the session and the page's visibility, not at the track (UC:168-170). By reading, it keeps sending pictures of a video whose camera has ended. What they show was not measured.
- To get the camera back he must turn it off and on again.

**Reach.** Ordinary: the camera is unplugged, or the browser takes its permission back, while the camera is on. Not measured in a browser.

## 2. Solution

**Rule.** When a track of the running camera ends by itself, the page does what a stop does, and then sets a text.

**What the Captain sees**

| Place | Now, after the end |
|---|---|
| the camera's corner or strip | CAMERA LIVE goes. A bar holds the text, with DISMISS |
| the call | it goes on. His tile shows the person symbol (or a shared screen), the button reads "Camera off", and the text stands under it |
| Settings, Perception | `idle`, START, the text, and 0 frames sent |

The text is: `The camera stopped by itself. Check that it is plugged in and allowed.`

**How**

- **Every track gets the handler,** as in the screen share. The camera's stream holds video only (`audio: false`, UC:281).
- **It belongs to its stream.** It does nothing unless `_stream` is still the stream that it was set for. The microphone has the same test (`ui/src/audio/voiceActivity.ts:783`). So a late end, after a stop or a newer start, changes nothing.
- **The stop comes first,** because `reset` clears `error` (UC:325-328, CS:145). A stop has done all its work when the call returns, so nothing comes between it and the text. BF-1178's 503 branch has the same order (UC:216-217).
- **A stop that the page makes leaves no text.** [The specification](https://www.w3.org/TR/mediacapture-streams/) fires `ended` when a track ends "for any reason other than the stop() method being invoked". If a browser fired it all the same, the stream test would hold it off.
- **When the text goes:** with the next start (UC:268), any stop, or DISMISS, as every text of this field.
- **The call.** `stopCameraStream` touches no thread. In the page, a call ends only through `setMeetingActive` (PCT:1578, `GroupChatHeader.tsx:128`) or a notice from another tab (`ui/src/store/callLiveSync.ts:19-20`).

### Limits

- **The page knows only what the browser reports.** If a browser does not report the end, the camera still reads as live.
- **A camera that is muted and not ended still reads as live** (section 9).
- **The text does not name the cause.** The event carries none. It names the two things he can check.
- **The camera is not opened again by itself** when it is plugged back in. He presses the button.
- **An upload that is already under way is not called back.** Its answer is ignored (UC:210).
- **The focus.** If it was on a control of the CAMERA LIVE bar or of the camera preview, it falls to the page when they go, as after REVOKE (by reading).
- **One field.** A later camera error replaces this text (BF-1178).

### Rejected

- **`addEventListener('ended')`.** Nothing else sets `onended` on this track, and no camera fake in the tests has the method.
- **The epoch in place of the stream.** The result is the same.
- **A check of `readyState` at the start.** The grant and the handler come in one turn, so an end can only be reported after it (by reading).
- **Opening the camera again, as the microphone does.** A camera should come on only when he turns it on.
- **A helper shared with the 503 branch.** It would save one line and change BF-1178's.

## 3. The change

All blocks are in `ui/src/hooks/useCameraStream.ts`, in this order. Each SEARCH occurs once.

**UC-1.**

```
<<<<<<< SEARCH
 *   - 503 from server: stop + surface error.
=======
 *   - 503 from server: stop + surface error.
 *   - the camera's track ends by itself: stop + surface error (BF-1191).
>>>>>>> REPLACE
```

**UC-2.**

```
<<<<<<< SEARCH
const BINDINGS_UNREAD = 'The camera bindings could not be read. No frame is sent until they are.';
=======
const BINDINGS_UNREAD = 'The camera bindings could not be read. No frame is sent until they are.';
const CAMERA_ENDED = 'The camera stopped by itself. Check that it is plugged in and allowed.'; // BF-1191
>>>>>>> REPLACE
```

**UC-3.**

```
<<<<<<< SEARCH
  _streams.set(_activeDeviceId ?? 'default', _stream);

  _sessionId = _generateSessionId();
=======
  _streams.set(_activeDeviceId ?? 'default', _stream);
  // BF-1191 (#2034 F470): the browser ended the camera (unplugged, or no longer allowed). `track.stop()` fires no `ended`.
  stream.getTracks().forEach((track) => {
    track.onended = () => {
      if (_stream !== stream) return; // a stop came first, or a newer camera runs
      void stopCameraStream();
      useCameraStore.getState().setError(CAMERA_ENDED); // after the stop, whose reset clears `error`
    };
  });

  _sessionId = _generateSessionId();
>>>>>>> REPLACE
```

## 4. Tests

All blocks are in TA. The hook, the stores, the call view and the indicator are real there, and each grant is a new stream with its own track.

**TA-1.**

```
<<<<<<< SEARCH
 * avatars are replaced. `uninstallRoutes` fails a case that asked for an unlisted request. */
=======
 * avatars are replaced. `uninstallRoutes` fails a case that asked for an unlisted request. BF-1191 (the last describe): a camera that
 * ends by itself. */
>>>>>>> REPLACE
```

**TA-2.**

```
<<<<<<< SEARCH
interface FakeTrack { readyState: 'live' | 'ended'; stop: () => void }
=======
interface FakeTrack { readyState: 'live' | 'ended'; stop: () => void; onended?: () => void }
>>>>>>> REPLACE
```

**TA-3.**

```
<<<<<<< SEARCH
    expect(screen.getByTestId('screen-live-indicator').style[edge]).toBe(one);
    expect(hearing.style[edge]).toBe(two);
  });
});
=======
    expect(screen.getByTestId('screen-live-indicator').style[edge]).toBe(one);
    expect(hearing.style[edge]).toBe(two);
  });
});

describe('BF-1191: a camera that ends by itself', () => {
  const ENDED = 'The camera stopped by itself. Check that it is plugged in and allowed.';
  const live = (): boolean => useCameraStore.getState().active;
  /** What the browser does when the camera is unplugged: the track has ended, and then its handler runs. */
  const end = async (track: FakeTrack): Promise<void> => {
    await act(async () => {
      track.readyState = 'ended';
      track.onended?.();
    });
  };

  it('E-1 the camera stops, the button and the indicator say so, and no frame follows', async () => {
    showCall();
    await press();
    await pass(1000);
    expect(asked(), 'premise: one frame was sent').toEqual([CAMERAS, FRAME]);
    expect(useCameraStore.getState().framesSent, 'premise: it was accepted').toBe(1);

    await end(tracks[0]);
    expect(useCameraStore.getState()).toMatchObject({ active: false, sessionId: null, framesSent: 0, error: ENDED });
    expectShown(ENDED);
    expect(screen.queryByTestId('camera-live-indicator')).toBeNull();
    expect(button()).toHaveTextContent('Camera off');

    await pass(3000);
    expect(asked()).toEqual([CAMERAS, FRAME]);
    expectShown(ENDED);
  });

  it('E-2 the next press opens a new camera, and the text goes', async () => {
    showCall();
    await press();
    expect(live(), 'premise: the camera is live').toBe(true);
    await end(tracks[0]);
    expectShown(ENDED);

    await press();
    expect(opened).toBe(2);
    expect(cameras()).toEqual(['ended', 'live']);
    expect(live()).toBe(true);
    expectGone();
  });

  it('E-3 an end that is reported after a stop or a newer start changes nothing', async () => {
    showCall();
    await press();
    await press();
    expect([live(), cameras()], 'premise: he turned the camera off').toEqual([false, ['ended']]);
    await end(tracks[0]);
    expectGone();

    await press();
    expect([live(), cameras()], 'premise: a newer camera is live').toEqual([true, ['ended', 'live']]);
    await end(tracks[0]);
    expect([live(), cameras()]).toEqual([true, ['ended', 'live']]);
    expectGone();

    await end(tracks[1]);
    expectShown(ENDED);
    expect(live()).toBe(false);
  });

  it('E-4 a camera that ends while its video starts does not become live', async () => {
    let started: () => void = () => {};
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockImplementationOnce(() => new Promise<void>((resolve) => { started = resolve; }));
    showCall();
    try {
      await press();
      expect([opened, live()], 'premise: the camera was granted, and its video has not started').toEqual([1, false]);
      await end(tracks[0]);
      expectShown(ENDED);

      started();
      await pass(1000);
      expect(live()).toBe(false);
      expect(asked()).toEqual([]);
      expectShown(ENDED);
    } finally {
      started(); // a case that failed before the video started leaves no start open; after that this does nothing
      await pass();
    }
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| E-1 | the store after the end: still active |
| E-2, E-4 | the first `expectShown`: no alert |
| E-3 | the last `expectShown`: no alert. The parts before it hold on the base too: there they guard, and rows 2 and 3 of section 6 show that they can fail |

- **Timers of the code under test.** The capture interval (UC:320, 1 s here), the limit of an upload (UC:207, 10 s) and the limit of a read of the bindings (UC:139, 10 s). TA's `afterEach` ends the interval through `_testReset`, also after a failed assertion. Each limit is cleared when its request settles, and every request here is answered at once. The handler starts no timer.
- **E-1 and the loop.** The case shows that the loop has ended, because a stop that leaves it running goes on sending (row 6).
- **E-4** holds the promise of the first `play`, which is the hook's; the call's tile plays only once the camera is live (MV:262), and a later `play` is answered at once. The `finally` settles the held promise on every path and lets the start finish. On the base the camera then becomes live, and `afterEach` ends its loop before a frame is due.

**The tests that fake a camera.** `getUserMedia` is in 24 test files of `ui/src`. Fifteen fake a microphone. These nine open the camera through the real hook:

| File | Its track | Result |
|---|---|---|
| TA | a plain object; TA-2 gives its type the property | its 10 cases stay green |
| `hooks/__tests__/useCameraStream.test.ts:17`, `useCameraStream.bf933.test.ts:33` | a class without `onended`; the assignment adds it | stay green |
| `hooks/__tests__/cameraBindings.bf1154.test.tsx:140`; `settings/sections/__tests__/PerceptionLivePanel` `.bindingNotes.bf1153` (`:112`), `.unbind.bf1183` (`:94`), `.unnamedCameras.bf1162` (`:103`) | one plain object | stay green |
| `src/__tests__/CompactApp.camera.bf1153.test.tsx:64`, `MobileShell.camera.bf1161.test.tsx:61` | a new plain object at each `getTracks` | stay green |

None of them ends a track, and none freezes one (`Object.freeze` is in none of the nine). The other tests that read `active` or `error` set the store themselves or replace the hook.

## 5. Enumeration

**The class:** a captured stream whose end the page does not notice. `getUserMedia(` and `getDisplayMedia(` in the production files: the camera (UC:279, this change), the microphone (`voiceActivity.ts`, which listens at `:783-786`), the screen share (`useScreenStream.ts:200`, which listens at `:218-222`), and the one-picture share `useScreenShare.ts`, which stops its own tracks (`:119`).

## 6. Mutation table

8 rows, all in UC. Each `old` occurs once in the final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | `old` | `new` | Killed by |
|---|---|---|---|
| 1 | `track.onended = () => {` | `track.onmute = () => {` | E-1 |
| 2 | `if (_stream !== stream) return;` | `void _stream;` | E-3 |
| 3 | `if (_stream !== stream) return;` | `if (_stream === null) return;` | E-3 |
| 4 | `if (_stream !== stream) return;` | `if (_stream !== stream) return; if (_intervalId === null) return;` | E-4 |
| 5 | `void stopCameraStream();` | `void stream;` | E-1 |
| 6 | `void stopCameraStream();` | `useCameraStore.getState().reset();` | E-1, E-2 |
| 7 | `useCameraStore.getState().setError(CAMERA_ENDED);` | `void CAMERA_ENDED;` | E-1 |
| 8 | `useCameraStore.getState().setError(CAMERA_ENDED);` | `useCameraStore.getState().setError(CAMERA_ENDED); useCameraStore.getState().reset();` | E-1 |

- **Row 4:** its `new` is written without a bar, because a table cell cannot hold two; it has the effect of `if (_stream !== stream || _intervalId === null) return;`.
- **Row 2** fails at the first `expectGone` of E-3 (after a stop), and **row 3** at the second part (a newer camera).
- **Row 6** clears the store but leaves the stream and the loop.
- **Row 8** is the order that would lose the text.

The campaign runs once, on the reviewed tree. Its baseline is TA (14 runs), and every row runs TA. Record the base tree and the sha256 of UC.

## 7. Milestones

One Builder delegation, about 8 tool calls; stop and report at 16. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in UC, CS, CI, MV or TA since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of UC and TA as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Runs the page of section 12 on the base.**
5. **Measures the base counts** of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (8) | the other eight files of the table in section 4 |

Each run is guarded: one worker, the lane's memory cap and time limit. Run A is 14 runs; the counts of Run B are the orchestrator's measurement on the base.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. More than 0 there, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 to TA-3 on the base; Run A | 14 run, 4 fail and 10 pass, each fail at the assertion of section 4, no hang |
| M2 | UC-1 to UC-3; Runs A and B | A 14 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page on the candidate | exit 0; section 12's counts; 8 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The start, the stop, `reset`, the capture and the upload, and every request the hook sends while the camera runs.
- The three other texts and where they show; CI, MV, PL and every other component.
- The call: it is neither ended nor changed.
- The screen share, the microphone, the stores and the vessel.
- The ten cases of BF-1178, and the files of BF-1190 and BF-1192. BF-1192 reads CS and changes other files.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F470 on #2034.

**New row for #2034,** after a duplicate search (`onmute`, `muted`, `CAMERA LIVE` over the issue's body and comments):

- **A camera that is muted and not ended still reads CAMERA LIVE** (P4, reach not shown; pre-existing; by reading; size: no). The specification has a second event, `mute`, for a source that gives nothing for a while, and leaves its reasons to the browser. UC listens for neither `mute` nor `unmute` (0 hits for `onmute` in `ui/src` and `ui/e2e`). Whether a laptop's camera key or the system's camera switch mutes the track, ends it or does neither depends on the machine and was not measured.

**For the main lane (vessel):** nothing.

**Considered, deferred:** opening the camera again when it is plugged back in; a stream test in the screen share's handler (`useScreenStream.ts:219-221` has none, and an end reported after a newer share would stop that one; injected-only).

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. When a track of the running camera ends, the stream is released, the loop has ended, the store is not active, and `error` holds the text.
2. An end that is reported after a stop, during a newer start, or after it changes nothing.
3. A camera that ends while its video starts never becomes live, and a later press opens a new one.
4. No start can come between the stop and the text.
5. A stop that the page makes leaves no text.
6. Every new case fails on the base at the assertion of section 4 and leaves no timer behind, also when it fails.
7. UC and TA compile under `strict`, and each `old` of section 6 occurs once in the final file.
8. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1191, claimed on #2173 (`8253697093`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1191 -- a camera that ends by itself stops and says so (<date>, #2034 F470)
- **The rule.** When the browser reports that a track of the running camera has ended (`ended`), the page stops the camera as any stop does and then sets the camera store's `error`. The indicator, the call's camera button and Settings show it, as they show the other camera errors. The call goes on.
- **It belongs to its stream.** The handler acts only while its stream is the one that runs, so an end that is reported after a stop or a newer start changes nothing. A stop that the page makes leaves no text.
- **The order.** The stop comes first, because its `reset` clears `error`.
- **What it does not cover.** The page knows only what the browser reports: if a browser does not report the end, or only mutes the camera, it still reads as live. The text does not name the cause. The camera is not opened again by itself when it is plugged back in. An upload that is already under way is not called back; its answer is ignored. A focus on a control of the CAMERA LIVE bar or of the camera preview falls to the page when they go, as after REVOKE (by reading; not measured in a browser). A later camera error replaces the text.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1191 (<date>), #2034 -- a camera that ends by itself no longer reads CAMERA LIVE, and the page says that it stopped.**`
  - It keeps the last bullet of the DECISIONS entry whole, and says how the camera was ended in the page run. Remaining: the new row of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a camera that stops by itself no longer reads as live`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1191: a camera that ends by itself stops and says so (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1191 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - By reading, a camera track that ended left the page saying CAMERA LIVE. Unplugging a camera or taking its permission back was not measured.
  - Now the camera goes off, and the page says that it stopped by itself: in the camera's corner, under the call's camera button and in Settings. The call goes on. The text goes when he turns the camera on again, ends the call or presses DISMISS.
  - What it does not do: if a browser does not report the end, or only mutes the camera, the page still shows it as live. The text does not name the cause. The camera does not come back by itself when it is plugged in again.
  - No request body changes.
  - The browser measurement: this slot stays empty until the page has run. It then names the Chromium version and says, for the base and for the candidate, whether the track really ended (after the permission overrides of the context were cleared) or the stand-in was used.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite on the candidate: **628** files, **7,733** passed, 1 skipped with this change alone. If the measured base differs from 628 files and 7,729 passed, add 4 passed and no file to it.

**The page.** One row. The unit cases call the handler themselves, so they do not show that a real track calls it. Lab files outside the repository, in `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`, made from the four files of the lane's folder `bf1178-probe`: `e2e/bf1191-probe.spec.ts`, `e2e/_helpers.bf1191.ts`, `playwright.bf1191probe.config.ts` and `vite.bf1191probe.config.ts`, with the output folder `chromium-bf1191` and the project m390 only.

- **Port 5275,** from `PROBOS_BF1191_PORT` with that default, in both configurations. The lane's probe copies use none above 5274. Check before every run that nothing listens on it.
- **Command,** in the lab's `ui`, through the lane's capped runner, with `PROBE_LABEL` ending in `base` or `cand`: `npx playwright test -c playwright.bf1191probe.config.ts --workers=1 --max-failures=0`.
- **The tree.** The lab's `src` equals the tree under test by hash before each run. The identity is UC. A `cand` label needs `CAMERA_ENDED` in UC, and a `base` label needs it absent.
- **Records.** Each text, state and count is written to the row's JSON before anything is asserted on it.

**P-1** (m390), the steps:

1. The frames answer 200. Tap Call, then Video call. Wait for a frame.
2. **The end.** `await page.context().clearPermissions()`, which clears the permission overrides of the browser context (Playwright's own description; the probe does not record what the page's camera permission reads afterwards). Wait up to 5 s for the granted track's `readyState` to be `ended`.
3. **The stand-in,** only if the track is still live then: in the page, `track.dispatchEvent(new Event('ended'))` on that track. The record says `real` or `stand-in`.
4. Wait 3 s. Read the page.

**Premises, asserted first:** the store is active, the track is the fake device's and live, one frame was answered, and the call is live. After step 2 or 3: the way of the end is recorded, and with `real` the track reads `ended`.

| | Expected on the base | Expected on the candidate |
|---|---|---|
| the camera store | active, `error` is `null` | not active, `error` holds the text |
| the strip | CAMERA LIVE | the error bar, whose alert holds the whole text |
| the call | live; the button reads "Camera on" | live; the button reads "Camera off", with the text under it |
| frames asked for in the last 2 s | recorded, no verdict | 0 |

**The result table.** The first line that fits a run decides it. The base row runs before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a page error, a denied request, a label that does not fit the tree, or a failed premise | the page is wrong. Repair it and run the row again |
| 2 | on the base, the camera reads as off or the text shows | stop. The premise goes back to the Architect |
| 3 | on the candidate, a state, a text or the frame count differs from its column | stop. The finding goes to the Architect. A second run does not replace it |
| 4 | both trees read as their columns say, with the way `real` | go on. The documents say that in this Chromium the granted track reached `ended` within 5 s after the permission overrides of the context were cleared, and what each tree then showed |
| 5 | the same, with the way `stand-in` on a tree | go on. The documents name each tree whose track was still live 5 s after the permission overrides were cleared and received the event that the probe sent (the way is recorded for each tree: a `real` and a `stand-in` are two different measurements), and say that this shows what the handler does with the event, not that this Chromium ends the track |

Unplugging a camera is not measured either way.

**The Captain,** optional, after rebuilding `ui/dist`; not run against the real vessel. **This uses your real camera and your real vessel: the pictures that the vessel admits are stored by it, and starting the stream can also write a camera-start memory.** With a USB camera: in Settings, Perception, press START, then unplug the camera. The camera reads `idle`, and the text stands in the camera's corner. Plug it in and press START: the text goes. While the camera is on, the page tries to send its pictures when its capture guards allow it; a hidden page, or bindings that cannot be read, can keep them from going.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 8 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. P-1 ends on line 4 or 5 of the result table, on both trees.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the screen share's handler, the microphone's stream test (BF-1022), and BF-1178's order and places. BF-1178's contract found this row.

**External.** [Media Capture and Streams](https://www.w3.org/TR/mediacapture-streams/): a track ends when its source is disconnected or when the permission is taken back, and `ended` is fired unless `stop()` ended it. [Chromium's `media_stream_manager.cc`](https://chromium.googlesource.com/chromium/src.git/+/HEAD/content/browser/renderer_host/media/media_stream_manager.cc) follows permission changes in order to end streams. It was not confirmed that a camera's track in the page then fires `ended`, so P-1 has the stand-in.

**Blind spots that the row does not name**

- The loop goes on sending after the end (section 1, E-1).
- The camera can end while its video is still starting (E-4).
- A muted camera (section 9).

## 15. Verified Against Codebase (2026-12-31, tree `5fa024aca`)

| Claim | Line |
|---|---|
| the start: the stream is kept, the video starts, the epoch is checked, the store is set, the loop starts | UC:296-322 |
| a stop does all its work before its promise: no `await` in it | UC:75-98, 325-328 |
| a start is refused while a stream is kept; a stop drops it | UC:252-253, 78, 93 |
| `reset` clears `active`, `sessionId`, `error` and `framesSent` | CS:145 |
| the error with and without a live camera; the button and its text; Settings | CI:130, 154-187, 226; MV:320-350; PL:187, 195, 198, 778-783 |
| his picture follows `active` | MV:257-268 |
| the handler of the screen share, and its test | `useScreenStream.ts:218-222`; `useScreenStream.test.ts:84-105` |
| the camera calls of a call | PCT:1494, 1566, 1580 |

### Absence Verified

- **UC has no `ended` handler.** `\.onended`, `'ended'` and `"ended"` over the production files of `ui/src`: `useScreenStream.ts:6, 219`, `voiceActivity.ts` (`:187, 444-490, 783-786`), `voice.ts:938-1039`, and session states in `BrowserWorkstation.tsx`. None in UC.
- **No other start of the camera.** `startCameraStream` over the production files: MV:322, PCT:1566, PL:171, and UC itself.
- **No test pins UC's text.** `\?raw`, `readFileSync` and `import\.meta\.glob` over `ui/src`: only the glob of `singleEntry.guard.ad1308.test.ts:9-12` reaches UC. By BF-1184's contract it looks for three navigation names, and this change adds none.
- **The new names are free.** `CAMERA_ENDED`, `stopped by itself` and `onmute` over `ui/src` and `ui/e2e`: 0.
- **The number is free.** `BF-1191` or `bf1191` over this tree: 0. `git log --all --grep=BF-1191`: 0.
- **The tracker anchors occur once.** `^## Era V` in `DECISIONS.md`: line 11. `# ProbOS Progress` is line 1 of `PROGRESS.md`.

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines, the mutation killers and both browser columns are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f204` on the branch `fix/bf-1191-a-camera-that-ends-by-itself-no-longer-reads-camera-live-and-the-page-says-that-it-stopped-20261231`, cut from `6bd4c238e` (the head of the HXI batch 8 branch, which was merged as #2356 on 2026-12-31 at 14:32:59Z by the merge commit `1863f13930e5`; its `ui` tree is `10c045679675a34894b19ac6559e9741ec91dc69`, which `origin/main` has too), and merged, with the other items of batch 9 (BF-1190, BF-1191 and BF-1192), into the batch branch `fix/bf-1190-bf-1191-bf-1192-the-hxi-batch-9-20261231`, cut from `origin/main` `1863f13930e5b0d34442e5a484c3a4e30656f2dd` (the merge of batch 8's pull request #2356, merged 2026-12-31 at 14:32:59Z; its `ui` tree is `10c045679675a34894b19ac6559e9741ec91dc69`) by three merge commits (`7b8eb2794` for BF-1190, `535bbc2d8` for BF-1191 and `f3a331441` for BF-1192; the batch's `ui` tree is `144746219251bb40846f191eca704db3da3194d1`, which differs from `10c045679675` only by the 7 `ui/` paths of the three items; no merge conflict arose), and then `origin/main` `d18492278a50d09eea7c22e1fa998422c5fd9860` (the main lane's pull request #2357, merged 2026-12-31 at 15:51:46Z: 20 paths, none of them under `ui/`) by a fourth merge commit, `c46cdb1f5`, also without a conflict (none of its paths is one of this batch's), which leaves the batch's `ui` tree at `144746219251`. One change for #2034 (F470): **BF-1191**: a camera that ends by itself no longer reads CAMERA LIVE, and the page says that it stopped. UI and documents only; no new AD number. The number BF-1191 was claimed on #2173 (`8253697093`, with BF-1190 and BF-1192 to BF-1195), and the main lane confirmed it (`8254208895` at 12:39Z and `8256798610` at 14:32Z); the orchestrator enumerated the BF numbers on 2026-12-31 at 14:46Z (`enum_bf_numbers.py --floor 1184`; the record is `bf-enum-b9-bf1192.txt` in the lane's files): BF-1190 and BF-1191 stood in git subjects and in prompt files only in this batch's own commits and BF-1192 only in the notes of #2173 (its contract was committed at 14:47Z), in no issue title (the highest in a title is BF-1158) and in no row of the roadmap's Bug Tracker (the highest there is BF-927); the notes of #2173 name BF-1190 to BF-1195 as the lane's and BF-1187 to BF-1189 and BF-1196 and higher as the main lane's. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1191-a-camera-that-ends-by-itself-no-longer-reads-camera-live-and-the-page-says-that-it-stopped.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised three times by the orchestrator: a formal change (the tool that reads the mutation table refused row 4, because a table cell cannot hold two bars; its `new` is written without them and the bullet under the table says so), revision 1 after contract review round 1 (five findings, two P3 and three P4, all verified and adopted: the test case E-4 held every call of `play()` with a mock that never settles, so the Architect rewrote it to hold only the first call and release it in a `finally`; the Captain's optional check with a real camera did not say that the vessel stores the pictures it admits and writes a camera-start memory; the wording of the browser row overstated what `clearPermissions()` does, which clears the permission overrides of the browser context; the sentence "its pictures go to the vessel as always" was unconditional, though the page's capture guards can keep them from going; and a sentence of the DECISIONS block dropped "by reading") and revision 2 after round 2, a review of the delta (one P4 text finding, adopted: the pull request's first bullet said as seen what was not measured). It was committed before the code, as `6d5282500` (revision 2) at 14:08:22Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1191: a camera that ends by itself stops and says so.** The camera's hook (`ui/src/hooks/useCameraStream.ts`) put no handler on the track of the camera it opens, so when the camera was unplugged or the browser ended it, the store stayed `active`, the camera's corner, the call's camera button and Settings kept saying that the camera was live, and the capture loop went on (by reading on the base; the probe below measured it in Chromium with a stand-in event). Now `_startCamera` puts `track.onended` on every track of the granted stream, right after the stream is kept. The handler does nothing unless `_stream` is still that stream, so an end that is reported after a stop or a newer start changes nothing; otherwise it calls `stopCameraStream()` and then sets the camera store's error to `The camera stopped by itself. Check that it is plugged in and allowed.` The stop comes first because its `reset()` clears the error, and the stop has no `await`, so nothing runs between it and the text. The three places that show a camera error while no camera is live (BF-1178: the strip, the call's camera button and Settings, Perception) show it, and the call goes on; a stop that the page makes ends the tracks with `stop()`, which fires no `ended`. Limits, as the contract states them: the page knows only what the browser reports; a camera that is muted and not ended still reads as live (a row of its own); the text does not name the cause; the camera is not opened again by itself when it is plugged back in; an upload that is already under way is not called back; a focus on a control of the CAMERA LIVE bar or of the camera preview falls to the page when they go (by reading); a later camera error replaces the text (one field); and only jsdom and the one Chromium row below were measured, not an unplugged camera.
- **The files.** Production (1): `ui/src/hooks/useCameraStream.ts` (333 to 343 lines, +10 and -0; three SEARCH/REPLACE pairs, UC-1 to UC-3). Tests: 1 existing file changed, `ui/src/components/perception/__tests__/cameraErrors.bf1178.test.tsx` (TA, 292 to 377 lines, +87 and -2; three blocks, TA-1 to TA-3): 4 new runs (E-1 to E-4) in a new describe at the end of the file, and an optional `onended` on its fake track type; 14 runs in the file; no existing case changes and none is retired. Two paths in all, 97 insertions and 2 deletions (the commit `714ab9b91` at 14:36:26Z). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied UC-1 to UC-3 and TA-1 to TA-3, checked by hash. The orchestrator compared the hashes itself, on the work tree and again on the commit: `useCameraStream.ts` `FEE6849FAE12735D2038051B4846E783CF163AB0FC7791FB21E452BA916A03BC` (the base's is `CE8755311AEEA2840DBD51B2C2D23561BFADDD8EDBC41ED7121B8A0417360D63`) and TA `8A6D295B18378E3171627BD33240BB2764868D827DD75A67418BBA6B92AC4F84` (the base's is `DBC21069762D09BCD8B77E1A273F54C137985680BFE235886C748EEA009C2DEA`). The block checker read revision 2 CLEAN (3 production blocks, 3 test blocks, 1 tracker block, 0 new files, 7 SEARCH/REPLACE pairs, 8 mutation rows).
- **Not changed,** as the contract's section 8 lists: the start, the stop, `reset`, the capture and the upload, and every request the hook sends while the camera runs; the three other texts and where they show, the camera indicator, the call view, Settings and every other component; the call (it is neither ended nor changed); the screen share, the microphone, the stores and the vessel; the ten earlier cases of BF-1178's file; and the files of BF-1190 and BF-1192.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (14 runs, 4 of them new); **B** = eight neighbouring files that fake a camera through the real hook (`useCameraStream.test` 3 runs, `useCameraStream.bf933` 22, `cameraBindings.bf1154` 22, `PerceptionLivePanel.bindingNotes.bf1153` 12, `PerceptionLivePanel.unbind.bf1183` 6, `PerceptionLivePanel.unnamedCameras.bf1162` 10, `CompactApp.camera.bf1153` 4 and `MobileShell.camera.bf1161` 7). **The base** is the tree of `6bd4c238e` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch9`; the candidate's TA was copied over the base's tracked file for the red table, and the file was restored from the index afterwards: 0 entries left). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is a few seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's ledger (`tsc-guarded.csv`), written when the run ended; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1191` of the lane's files; the raw logs are in `G:\hxi-tmp\hxi-capped\`). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (14:14:31Z) | exit 0 (21.5 s, peak 1,542 MB) |
| The red table (TA over the base's code, 14:14:38Z) | **A: 14 run, 4 failed and 10 passed**, exit 1 (4.3 s, peak 341 MB), with no hang and no `not wrapped in act` line, each failure at the assertion the contract names: E-1 at the store (still `active: true`: `expected { active: true, ... } to match object { active, sessionId, ... }`), and E-2, E-3 and E-4 at the missing alert (`Unable to find an accessible element with the role "alert"`) |
| Green on the candidate (14:14:57Z) | **A 14 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (4.2 s, peak 341 MB) |
| B on the base (14:15:16Z) | **86 passed** (8 files; 14.9 s, peak 394 MB), 0 `stderr |` headers, 0 `not wrapped in act` lines |
| B on the candidate (14:15:45Z) | **86 passed** (8 files; 15.0 s, peak 401 MB), each file's passed, failed and skipped counts equal to the base's (3, 22, 22, 12, 6, 10, 4 and 7), 0 headers and 0 act lines |

### Campaign of record

The mutation campaign is the 8 rows of the contract's section 6 over a baseline of 14 runs (TA; every row runs that one file). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in a scratch work tree (`D:\ProbOS-worktrees\speech-hxi-camp9`) whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change of `useCameraStream.ts` that the cases its cell names are to kill. **It ran once, as 9 runs (the baseline and 8 rows) from 14:25:27Z to 14:27:17Z (the stamps of the runs' logs): the baseline passed 14 of 14, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 336 to 376 MB, 4.0 to 4.3 s each).** The record is `campaign-bf1191.json` in the lane's files (the runner's log is `campaign-run.log`; the base tree is `6bd4c238e`). Row 1 listens for `mute` in place of `ended`, and rows 5, 7 and 8 (no stop, no text, and a reset after the text that would lose it) each fail all four new runs; row 6 clears the store but leaves the stream and the loop, which fails E-1, E-2 and E-4; row 2 takes away the stream test and fails E-3 at its first part (after a stop), row 3 narrows it to a test for no stream and fails E-3 at its second part (a newer camera), and row 4 adds a test for a running loop and fails only E-4 (the end that is reported while the video starts). Row 4's `new` is written without a bar, because a table cell cannot hold two; it has the effect of `if (_stream !== stream || _intervalId === null) return;`.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 14 runs | none (baseline) | none | 14 passed (14) | none |
| 1 | `ui/src/hooks/useCameraStream.ts` | E-1 | 4 failed, 10 passed (14) | **E-1**, E-2, E-3, E-4 |
| 2 | `ui/src/hooks/useCameraStream.ts` | E-3 | 1 failed, 13 passed (14) | **E-3** |
| 3 | `ui/src/hooks/useCameraStream.ts` | E-3 | 1 failed, 13 passed (14) | **E-3** |
| 4 | `ui/src/hooks/useCameraStream.ts` | E-4 | 1 failed, 13 passed (14) | **E-4** |
| 5 | `ui/src/hooks/useCameraStream.ts` | E-1 | 4 failed, 10 passed (14) | **E-1**, E-2, E-3, E-4 |
| 6 | `ui/src/hooks/useCameraStream.ts` | E-1, E-2 | 3 failed, 11 passed (14) | **E-1**, **E-2**, E-4 |
| 7 | `ui/src/hooks/useCameraStream.ts` | E-1 | 4 failed, 10 passed (14) | **E-1**, E-2, E-3, E-4 |
| 8 | `ui/src/hooks/useCameraStream.ts` | E-1 | 4 failed, 10 passed (14) | **E-1**, E-2, E-3, E-4 |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1190-bf-1191-bf-1192-the-hxi-batch-9-20261231` at `f3a331441` (its `ui` subtree `144746219251bb40846f191eca704db3da3194d1`; against `origin/main` `1863f13930e5` (the merge of batch 8's pull request #2356), whose `ui` subtree is `10c045679675a34894b19ac6559e9741ec91dc69`, seven `ui/` paths differ). The merge of `origin/main` `d18492278a50` into the batch branch (the main lane's pull request #2357, merged at 15:51:46Z, which holds no `ui/` path: its `ui` subtree is still `10c045679675`), made after this run (the merge commit `c46cdb1f5`, 15:57:28Z), leaves the batch's `ui` subtree at `144746219251`; that does not make this run a measurement of the merged tree: four test files of the suite (`BridgeFaults.test.tsx`, `ownedStepsApi.test.ts`, `ApprovalWave.test.tsx` and `IntentSurface.bf812.test.tsx`) start a Python process with the work tree's `src` on `PYTHONPATH`, and the merge brought in changes under `src/` (seven files, among them `src/probos/cognitive/cognitive_agent.py`, which `ownedStepsApi.test.ts` imports); the pull request's CI runs the whole UI suite on the merge ref. `npx tsc -b` on the tree at `f3a331441`: exit 0 (23.8 s, peak 1,562 MB; the ledger `tsc-guarded.csv`, 15:42:05Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, started together with the type check (the host had 32 logical processors and no gate of either lane), after the start note on the coordination issue (`8258499046`) and each after a read of that issue (shards at 15:41:44Z, 15:41:44Z and 15:41:44Z; the commit charges read at their starts: 63.1%, 63.1% and 63.1%): **628 files, 7,748 passed and 1 skipped** (shard 1: 210 files and 2,429 passed, 504.4 s, peak 1,401 MB; shard 2: 209 files and 2,800 passed, 535.1 s, peak 1,250 MB; shard 3: 209 files and 2,519 passed and 1 skipped, 487.9 s, peak 1,443 MB). The base is that `ui` subtree `10c045679675`, on which the whole-suite run of the previous batch measured **628 files, 7,729 passed and 1 skipped**; this batch adds 19 runs and no file (BF-1190 6 runs, BF-1191 4 runs and BF-1192 9 runs, each in an existing file), and 628 files and 7,729 + 19 passed are the measured 628 and 7,748. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page.** One row, P-1, run in the lab outside the repository (`D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`: the four files `e2e/bf1191-probe.spec.ts` (1,650 lines), `e2e/_helpers.bf1191.ts`, `playwright.bf1191probe.config.ts` and `vite.bf1191probe.config.ts`, written by a `general-purpose` Builder on `claude-sonnet-5.5` from the lane's probe of BF-1178, with copies in `bf1191-probe` of the lane's files; the lab's own type check `npx tsc --noEmit -p tsconfig.bf1191-e2e.json` listed the spec among 199 files and exited 0 (1.8 s)), on the base and on the candidate in Chromium 148.0.7778.96 (Playwright's full Chromium, `PROBE_CHANNEL=chromium`, with a fake camera device and the camera permission granted; project m390, the Mobile shell in a 390 x 844 window; port 5275; the API requests are answered inside the browser by the probe's fixtures, and the page's own asset requests are passed on to the dev server). The row opens the call with a live camera and waits for a frame; it calls `page.context().clearPermissions()` (Playwright's own description: it clears the permission overrides of the browser context; the probe does not record what the page's camera permission reads afterwards) and waits up to 5 s for the granted track to reach `ended`; if the track is still live then, it dispatches an `ended` event on it in the page (a stand-in); it waits 3 s and reads the page. **Result: both rows passed, with 17 premises held on each tree and no failed verdict (9 judged on the base, 14 on the candidate), no denied or escaped HTTP request and no page error (the page also tried to open the avatar-telemetry WebSocket 4 times on each side, which the probe expects, closes with a policy code and keeps out of the hygiene verdict). On both trees the granted track was still live 5 s after the permission overrides were cleared (this Chromium did not end it), so the way of the end is `stand-in` on both: the probe sent the event (`isTrusted` false), and the rows show what the page does with the event, not that this Chromium ends the track.** On the base (label `bf1191-r1-base`, the tree of `6bd4c238e`, `useCameraStream.ts` `CE875531...`; 15:33:25Z to 15:33:49Z, 23 s, peak 1,632 MB) the camera store was still active with no error (9 frames sent), the strip read CAMERA LIVE, the call was live and its button read "Camera on", the text was nowhere on the page, and frame requests went on (2 in the last 2 s, 3 after the event). On the candidate (label `bf1191-r1-cand`, the tree of `714ab9b91`, `useCameraStream.ts` `FEE6849F...`; 15:34:32Z to 15:34:54Z, 21 s, peak 1,646 MB) the store was not active and its error held the text (0 frames sent), the strip showed the error bar, whose `role="alert"` line held the whole text, and no CAMERA LIVE, the call was live (End call and the call view drawn; the only PATCH was `meeting_active: true`, so none ended it), the button read "Camera off" and was described by the text, which stood under it (it begins at 495 px, the button's lower edge is at 491 px), and no frame was asked for in the last 2 s. This is row 5 of the contract's result table (both trees read as their columns say, with the way `stand-in`). Unplugging a camera was not measured. The records are `bf1191-r1-base-m390-p1.json` and `bf1191-r1-cand-m390-p1.json`, with their PNGs and hygiene files, in `chromium-bf1191` of the lane's files, and the runs' output is `pw-bf1191-r1-base.out.txt` and `pw-bf1191-r1-cand.out.txt`.

### Review

- **Contract:** round 1 NOT READY (five findings, two P3 and three P4, `Size findings` 0; all verified and adopted as revision 1), round 2 (a delta review by the same reviewer) NOT READY (one P4 text finding, `Size findings` 0; repaired as revision 2); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 11,307 bytes), run on the staged diff (index tree `aebfae9707d9129e11e58082b99439cdd3bb5003`; no test, build, browser or server was started by it): **NOT READY with one P4 finding of ordinary reach, `Size findings` 0:** case E-4 calls `started()` outside `act` before `pass()`. I checked it against the file's own case C-2 (BF-1178, which releases its held promise in the same way), the code (`started()` is the `resolve` of a promise and runs no React code; `pass()` enters `act` synchronously, before the continuation after `_video.play()` runs) and the runs (0 `not wrapped in act` lines in both streams on the red run, where E-4's `finally` does let the camera go live, and on the green run), and put that evidence to the same reviewer, who withdrew the finding (`DOES NOT HOLD`, `READY`, `Size findings` 0).
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): the row of the contract's section 9: a camera that is muted and not ended still reads CAMERA LIVE (P4, reach not shown: the specification has a second event, `mute`, and `useCameraStream.ts` listens for neither `mute` nor `unmute`; whether a laptop's camera key or the system's camera switch mutes the track, ends it or does neither depends on the machine and was not measured). Considered and deferred by the contract: opening the camera again when it is plugged back in, and a stream test in the screen share's handler (`useScreenStream.ts:219-221` has none; injected-only). Row F470 is repaired by this change. #2034 stays open.
