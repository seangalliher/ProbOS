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
