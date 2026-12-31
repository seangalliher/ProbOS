# BF-1178 -- a camera that the browser refuses or the vessel answers with 503 says so at the call's camera button and in the indicator

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** the HXI orchestrator, 2026-12-30, after round 1 of the contract review (fifteen findings), round 2, the review of the delta (three wording findings), and round 1 of the code review (one size finding: an unused export of the renderer mock in TA-1, deleted). The Architect wrote the code hunks of UC-1 and TA-1.

**Status:** revision 1c, after round 1 of the code review
**Issue:** #2034 (F440). It stays open.
**Depends on:** nothing. BF-1176 and BF-1177 may merge before or after it. It shares no production or test file with them; the trackers (`DECISIONS.md`, `PROGRESS.md`) and the ledger are shared, and their entries are made together at M3.
**Tests:** 10 new runs in 1 new file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `a7156692f76f727d90be434b75484062dc2e5a63` (read at `4427cee04b6d810de5d7c148698275471b7bc91f`). The orchestrator re-anchors on the merged tree.

## 0. Scope

The camera store's `error` shows outside Settings, and the text of a 503 survives the stop that follows it. UI only.

**Short names:** **UC** `ui/src/hooks/useCameraStream.ts`; **CS** `ui/src/store/useCameraStore.ts`; **CI** `ui/src/components/perception/CameraLiveIndicator.tsx`; **HS** `ui/src/components/perception/HearingStatus.tsx`; **MV** `ui/src/components/profile/MeetingView.tsx`; **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`; **PCT** `ui/src/components/profile/ProfileChatTab.tsx`; **RP** `src/probos/routers/perception.py`; **TA** `ui/src/components/perception/__tests__/cameraErrors.bf1178.test.tsx` (new).

## 1. Problem

**The writers of `error`**

| Path | Text | What follows | What the Captain sees on the base |
|---|---|---|---|
| the browser refuses (UC:281-288) | `getUserMedia failed: ...` | nothing: no stream was started | a line in Settings, Perception, and nothing elsewhere |
| the vessel answers a frame with 503 (UC:211-217) | `camera disabled by server: ...` | the stop, whose `reset` clears the text at once (UC:323-326, CS:145) | nothing anywhere. The camera goes off |
| the bindings cannot be read (UC:145, BF-1154) | `The camera bindings could not be read. No frame is sent until they are.` | the camera stays live, and the next tick reads again | a line in Settings only. The indicator says CAMERA LIVE |

`error` is cleared by a start (UC:266), by a good read of the bindings (UC:146, its own text only), and by every stop, through `reset`.

**The stops:** REVOKE (CI:393), the call view's camera button while the camera is on (MV:318), End (PCT:1580), a call that ended in another tab (PCT:1494), STOP in Settings (PL:169), leaving the page (`App.tsx:76`, `CompactApp.tsx:121`), and the 503 branch itself (UC:215). There is no stop on a change of device: `startCameraStream` returns while a stream runs (UC:251).

**The reader:** PL:43, 778-785. The indicator does not read the field, and it draws nothing when neither a camera nor a screen is live (CI:125).

**Reach.** Ordinary: any refused camera, and any 503 to a camera frame, while Settings is not on screen.

## 2. Solution

### Rules

1. **The text outlives its own stop.** The 503 branch stops first and sets the text afterwards, in the same turn. `reset` and every other stop stay as they are.
2. **When the text goes.** With the next start, with any stop, or with DISMISS. The bindings' text also goes when they are read.
3. **The indicator shows it.**
   - With no live camera it is a bar in the camera's place, with the text and DISMISS.
   - With a live camera it stands inside the CAMERA LIVE bar, without DISMISS, because the page goes on trying.
   - In a corner the text is one line, cut at 460 px or 45 % of the window's width, whichever is less. The `title` holds all of it. In the strip of Compact and Mobile it wraps.
4. **The call's camera button shows it,** in full, on lines under the button. The Captain's tile grows by them.
5. **The button** reads "Camera off" and is not pressed after a refused start or a 503: no camera runs then, and a press asks again. After a failed read of the bindings the camera stays on, and the button says so (C-4).
6. **Screen readers.** The indicator's text is the one `role="alert"` of a camera error, as the other refusals in this corner are (HS:227, 232). The button carries the same text as its description, without a role. The focus does not move. No spoken announcement is promised or measured: see Limits.
7. **The hearing block** steps clear of the error bar as it does of CAMERA LIVE. The bar is part of the `camera` inset, so the room and the Bridge clear it as they clear CAMERA LIVE: where they overlap it horizontally, and unless less than 120 px of height would remain for them (`indicatorInset.ts:67-92`, `roomPlacement.ts:1-4`, `BridgePanel.tsx:402-408`).

### What the Captain sees

- **The browser refuses the camera.** The call goes on. Under his picture the button still says "Camera off", and below it: `getUserMedia failed: NotAllowedError: Permission denied`. The same text stands in the camera's corner with DISMISS, as an alert for a screen reader (Limits).
- **The vessel answers 503.** CAMERA LIVE goes, and `camera disabled by server: camera_disabled` stands in both places.
- **It goes away** when he presses the camera button again, ends the call, or presses DISMISS. If the camera is refused again, the text comes back.

### Limits

- The texts are those of today, with their technical words.
- There is one field, so the last error replaces an earlier one, and DISMISS also clears the line in Settings.
- After DISMISS the button that had the focus is gone, and the focus falls to the page, as it does after REVOKE.
- While the camera is live the alert stands inside the bar's `role="status"`. A screen reader may say the bindings' text twice.
- **No announcement is promised.** The alert is inserted already holding its text. [MDN on the alert role](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/alert_role) says that this generally does not lead to an announcement, and advises an alert that is on the page first and then filled. The other refusals in this corner (HS:226-232) are inserted whole in the same way. A primed empty alert was not built, because the indicator draws nothing when it has nothing to say. The page offers the role and the text; what a screen reader makes of them is not measured.
- Two failures with the same text in a row are one alert for a reader unless the page drew the empty state between them. A refusal that the browser reports in a later task draws it. A page without a camera interface (no HTTPS) fails in the task of the press (UC:277-284), so two such presses do not.
- A Video call whose call-state write failed still starts the camera (`setMeetingActive` returns `null`: `ui/src/components/sidebar/threadApi.ts:573-589, 673-689`; PCT:1561-1566). If the thread stays inactive, the call view is not mounted (PCT:2876-2882); another tab's call notice can still make it active (`ui/src/store/callLiveSync.ts:11-20`). A refusal then shows in the indicator and in Settings, and at no call control (section 9).
- The error bar has no control to move it to another corner. It stands where the indicator stood last.
- An error is not kept over a reload.

### Rejected

- **A second field such as `lastError`.** Two fields for one fact. Each reader and each stop would have to choose.
- **A `reset` that keeps `error`.** End, REVOKE and the revoke from another tab would then leave an old text.
- **A 503 that does not go through the stop.** It would copy the stop's work.
- **The indicator alone, or the button alone.** The button is not on screen when he has left the chat, and the row asks for both.
- **A toast that goes after some seconds.** He may be looking at the crew member and miss it.
- **New wording.** Settings shows the same field, and tests pin its beginning.
- **A bar without DISMISS.** A refused camera has no stop to clear its text, REVOKE is drawn only while the camera is live, and Settings shows START while it is off. So, while he stays on the page and does not start the camera, nothing but DISMISS removes the bar outside a call (End ends a call; leaving or reloading the page clears it too: `App.tsx:75-79`), and a bar that stays for good is the clutter that Design Principle #9 rules out.

## 3. The change

Each SEARCH occurs once.

**UC-1.** In `ui/src/hooks/useCameraStream.ts`:

```
<<<<<<< SEARCH
      useCameraStore.getState().setError(`camera disabled by server: ${body.error ?? 'unknown'}`);
      await stopCameraStream();
      return;
=======
      // BF-1178 (#2034 F440): the stop first, because its reset clears `error`. A stop has done all its work when the call returns,
      // so nothing comes between it and the text. A fault in the stop is dropped, as the catch below did, and the text is still set.
      void stopCameraStream().catch(() => undefined);
      useCameraStore.getState().setError(`camera disabled by server: ${body.error ?? 'unknown'}`);
      return;
>>>>>>> REPLACE
```

**CI-1.** In `ui/src/components/perception/CameraLiveIndicator.tsx`:

```
<<<<<<< SEARCH
 * and disappears entirely when inactive — never decorative clutter. The
 * four-corner snap (BF-301) lets the Captain move it out of whatever menu
 * is currently active. Position persists in localStorage.
 *
=======
 * and disappears entirely when nothing is live and the camera store holds no error (BF-1178) — never decorative clutter.
 * The four-corner snap (BF-301) lets the Captain move it out of whatever menu is currently active. Position persists in
 * localStorage.
 *
 * BF-1178: the camera store's `error` shows here too: in the CAMERA LIVE bar while the camera is live, else in a bar of its own in
 * the same place, with DISMISS.
 *
>>>>>>> REPLACE
```

**CI-2.** In the same file:

```
<<<<<<< SEARCH
  const active = useCameraStore((s) => s.active);
  // AD-733-2: screen subsystem state — independent lifecycle from camera.
=======
  const active = useCameraStore((s) => s.active);
  const cameraError = useCameraStore((s) => s.error);
  const setError = useCameraStore((s) => s.setError);
  // AD-733-2: screen subsystem state — independent lifecycle from camera.
>>>>>>> REPLACE
```

**CI-3.** In the same file:

```
<<<<<<< SEARCH
  if (!active && !screenActive) return null;
=======
  if (!active && !screenActive && cameraError === null) return null;
>>>>>>> REPLACE
```

**CI-4.** In the same file:

```
<<<<<<< SEARCH
  const bars = (
    <>
    {active && (
=======
  // BF-1178: in a corner the text is one line, so that the bar fits the 36 px step of the stack; the title holds all of it. In a
  // strip it wraps. The call's camera button shows the same text without a role.
  const errorStyle: CSSProperties = flow
    ? { fontSize: 10, color: '#e0a0a0', minWidth: 0, overflowWrap: 'anywhere' }
    : { fontSize: 10, color: '#e0a0a0', maxWidth: 'min(460px, 45vw)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' };
  const errorText = cameraError !== null && (
    <span role="alert" title={cameraError} style={errorStyle}>{cameraError}</span>
  );
  const bars = (
    <>
    {!active && errorText && (
      <div
        ref={cameraRef} data-testid="camera-error-bar"
        style={{
          ...place(cornerStyle),
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          padding: '4px 10px',
          background: 'rgba(20,22,30,0.85)',
          border: '1px solid #c84030',
          borderRadius: 6,
          fontFamily: "'JetBrains Mono', monospace",
        }}
      >
        {errorText}
        <button
          onClick={() => setError(null)} style={{ ...target,
            fontSize: 9,
            padding: '2px 6px',
            background: 'transparent',
            border: '1px solid #c84030',
            color: '#e0a0a0',
            cursor: 'pointer',
            letterSpacing: 1,
            fontFamily: "'JetBrains Mono', monospace",
          }}
        >
          DISMISS
        </button>
      </div>
    )}
    {active && (
>>>>>>> REPLACE
```

**CI-5.** In the same file:

```
<<<<<<< SEARCH
        CAMERA LIVE
      </span>
=======
        CAMERA LIVE
      </span>
      {errorText}{/* BF-1178 */}
>>>>>>> REPLACE
```

**HS-1.** In `ui/src/components/perception/HearingStatus.tsx`:

```
<<<<<<< SEARCH
/** The camera indicator sits in the corner and the screen indicator STACK_STEP below it, whether or not the
 *  camera is live (CameraLiveIndicator.tsx, `screenCornerStyle`). This block clears both: two steps when a screen
 *  is live, one when only a camera is, none otherwise. In both top corners the camera indicators themselves start
 *  one step down, below the navigation band and the BRIDGE toggle (S3c-D11, F32), so the block steps one further. */
function stackOffset(corner: IndicatorCorner, cameraActive: boolean, screenActive: boolean): number {
  const slots = screenActive ? 2 : cameraActive ? 1 : 0;
=======
/** The camera indicator sits in the corner and the screen indicator STACK_STEP below it, whether or not the
 *  camera is live (CameraLiveIndicator.tsx, `screenCornerStyle`). This block clears both: two steps when a screen
 *  is live, one when only the camera's bar is shown (a live camera or, since BF-1178, a camera error), none otherwise.
 *  In both top corners the camera indicators themselves start one step down, below the navigation band and the BRIDGE
 *  toggle (S3c-D11, F32), so the block steps one further. */
function stackOffset(corner: IndicatorCorner, cameraShown: boolean, screenActive: boolean): number {
  const slots = screenActive ? 2 : cameraShown ? 1 : 0;
>>>>>>> REPLACE
```

**HS-2.** In the same file:

```
<<<<<<< SEARCH
  const cameraActive = useCameraStore((s) => s.active);
=======
  const cameraShown = useCameraStore((s) => s.active || s.error !== null);
>>>>>>> REPLACE
```

**HS-3.** In the same file:

```
<<<<<<< SEARCH
        ...cornerPlacement(corner, stackOffset(corner, cameraActive, screenActive)),
=======
        ...cornerPlacement(corner, stackOffset(corner, cameraShown, screenActive)),
>>>>>>> REPLACE
```

**MV-1.** In `ui/src/components/profile/MeetingView.tsx`:

```
<<<<<<< SEARCH
import { useState, useRef, useEffect, useCallback, type CSSProperties } from 'react';
=======
import { useState, useRef, useEffect, useCallback, useId, type CSSProperties } from 'react';
>>>>>>> REPLACE
```

**MV-2.** In the same file:

```
<<<<<<< SEARCH
  const cameraActive = useCameraStore((s) => s.active);
=======
  const cameraActive = useCameraStore((s) => s.active);
  const cameraError = useCameraStore((s) => s.error);
  const errorId = useId();
>>>>>>> REPLACE
```

**MV-3.** In the same file:

```
<<<<<<< SEARCH
      data-testid="captain-slot"
      style={{
        display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4,
        width: Math.round(120 * scale), height: Math.round(160 * scale),
      }}
=======
      data-testid="captain-slot"
      style={{
        display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4,
        width: Math.round(120 * scale),
        // BF-1178: the lines of a camera error make the tile taller, so that they do not run over what stands below it
        height: cameraError === null ? Math.round(160 * scale) : 'auto',
      }}
>>>>>>> REPLACE
```

**MV-4.** In the same file:

```
<<<<<<< SEARCH
        aria-pressed={cameraActive}
=======
        aria-pressed={cameraActive}
        aria-describedby={cameraError === null ? undefined : errorId}
>>>>>>> REPLACE
```

**MV-5.** In the same file:

```
<<<<<<< SEARCH
        {cameraActive ? 'Camera on' : 'Camera off'}
      </button>
=======
        {cameraActive ? 'Camera on' : 'Camera off'}
      </button>
      {/* BF-1178 (#2034 F440): why the camera is off, or sends nothing. The indicator carries it as the alert; here it describes the button. */}
      {cameraError !== null && (
        <span
          id={errorId} data-testid="captain-camera-error"
          style={{ width: '100%', color: '#e07060', fontSize: 10, lineHeight: '13px', textAlign: 'center', overflowWrap: 'anywhere' }}
        >
          {cameraError}
        </span>
      )}
>>>>>>> REPLACE
```

## 4. Tests

**TA-1.** New file `ui/src/components/perception/__tests__/cameraErrors.bf1178.test.tsx`:

```tsx
/** BF-1178 (#2034 F440): a camera error shows at the call's camera button and in the indicator, and the text of a 503 outlives the
 * stop. The hook, the stores, the call view, the indicator and the hearing block are real. The camera, the encoder, the routes and the
 * avatars are replaced. `uninstallRoutes` fails a case that asked for an unlisted request. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { fixtures, installRoutes, uninstallRoutes, type InstalledRoutes } from '../../../__tests__/helpers/ad1378Routes';
import { _testReset, startCameraStream, stopCameraStream } from '../../../hooks/useCameraStream';
import { useCameraMultiplexerStore } from '../../../store/useCameraMultiplexerStore';
import { useCameraStore } from '../../../store/useCameraStore';
import { resetHearingStoreForTests } from '../../../store/useHearingStore';
import { useScreenStore } from '../../../store/useScreenStore';
import { useStore } from '../../../store/useStore';
import { MeetingView } from '../../profile/MeetingView';
import { getInsets } from '../../ui/indicatorInset';
import CameraLiveIndicator from '../CameraLiveIndicator';
import HearingStatus from '../HearingStatus';

vi.mock('@react-three/fiber', () => ({ Canvas: () => null, useThree: () => null }));
vi.mock('../../profile/CrewVRM', () => ({ CrewVRM: () => null }));
vi.mock('../../../avatars/useFleetAvatarTelemetry', () => ({ useFleetAvatarTelemetry: () => {} }));
vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: () => () => {} }));

const CAMERAS = 'GET /api/perception/cameras';
const FRAME = 'POST /api/perception/camera/frame';
const HEARING = 'GET /api/hearing/state';

type Failure = 'refused' | 'disabled';
const TEXT: Record<Failure, string> = {
  refused: 'getUserMedia failed: NotAllowedError: Permission denied',
  disabled: 'camera disabled by server: camera_disabled',
};
const UNREAD = 'The camera bindings could not be read. No frame is sent until they are.';

interface FakeTrack { readyState: 'live' | 'ended'; stop: () => void }
/** The track of every camera that was granted, in order. As in a browser, each grant is a new stream with a track of its own. */
let tracks: FakeTrack[] = [];
const cameras = (): string[] => tracks.map((track) => track.readyState);
const grant = (): Promise<MediaStream> => {
  const track: FakeTrack = { readyState: 'live', stop: () => { track.readyState = 'ended'; } };
  tracks.push(track);
  return Promise.resolve({ getTracks: () => [track] } as unknown as MediaStream);
};
const refuse = (): Promise<MediaStream> => (
  Promise.reject(Object.assign(new Error('Permission denied'), { name: 'NotAllowedError' }))
);

let ask: () => Promise<MediaStream> = grant;
let opened = 0;
let routes: InstalledRoutes | undefined;
/** Every value the store's `error` took, so that a case can say that a text was set even where the base clears it at once. */
let said: Array<string | null> = [];
let unsubscribe: () => void = () => {};

const installed = (): InstalledRoutes => {
  if (routes === undefined) throw new Error('no routes installed');
  return routes;
};
const asked = (): string[] => installed().calls.map((call) => `${call.method} ${call.path}`);
const button = (): HTMLElement => screen.getByTestId('captain-camera-toggle');

function reset(): void {
  localStorage.clear();
  resetHearingStoreForTests();
  useStore.setState(useStore.getInitialState(), true);
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  useCameraMultiplexerStore.setState(useCameraMultiplexerStore.getInitialState(), true);
  useScreenStore.setState(useScreenStore.getInitialState(), true);
}

async function pass(ms = 0): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

function showCall(): void {
  useStore.setState({
    chatThreads: new Map([['t1', { id: 't1', title: 'Yeo', participants: ['captain'], created_at: 0, last_active_at: 0 }]]),
  });
  render(<><MeetingView threadId="t1" /><CameraLiveIndicator /></>);
  expectGone();
}

/** A real press on the call's camera button, which has the focus. */
async function press(): Promise<void> {
  button().focus();
  fireEvent.click(button());
  await pass();
}

/** Turns the camera on in the call and lets it fail. The premises come first: the text was set, and nothing runs. */
async function fail(how: Failure): Promise<void> {
  if (how === 'refused') {
    ask = refuse;
    await press();
    expect(asked(), 'premise: a refused camera sends nothing').toEqual([]);
  } else {
    installed().route(FRAME, { status: 503, body: { error: 'camera_disabled' } });
    await press();
    expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
    await pass(1000);
    expect(asked(), 'premise: one frame was sent').toEqual([CAMERAS, FRAME]);
    expect(cameras(), 'premise: the camera was released').toEqual(['ended']);
  }
  expect(opened, 'premise: the camera was asked for once').toBe(1);
  expect(said, 'premise: the text was set').toContain(TEXT[how]);
  expect(useCameraStore.getState().active, 'premise: no camera is live').toBe(false);
}

/** The one alert is the indicator's; the button shows the same text and is described by it. */
function expectShown(text: string): void {
  const alert = screen.getByRole('alert');
  expect(alert.textContent).toBe(text);
  expect(alert.title).toBe(text);
  expect(screen.getByTestId('captain-camera-error').textContent).toBe(text);
  expect(button()).toHaveAccessibleDescription(text);
  expect(screen.getByTestId('captain-slot').style.height).toBe('auto');
}

function expectGone(): void {
  expect(screen.queryByRole('alert')).toBeNull();
  expect(screen.queryByTestId('camera-error-bar')).toBeNull();
  expect(screen.queryByTestId('captain-camera-error')).toBeNull();
  expect(button()).not.toHaveAttribute('aria-describedby');
  expect(screen.getByTestId('captain-slot').style.height).toBe('160px');
}

beforeEach(() => {
  vi.useFakeTimers();
  reset();
  ask = grant;
  opened = 0;
  said = [];
  tracks = [];
  unsubscribe = useCameraStore.subscribe((state) => { said.push(state.error); });
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true, value: { getUserMedia: () => { opened += 1; return ask(); } },
  });
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
  vi.spyOn(HTMLVideoElement.prototype, 'videoWidth', 'get').mockReturnValue(640);
  vi.spyOn(HTMLVideoElement.prototype, 'videoHeight', 'get').mockReturnValue(480);
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage: () => undefined } as never);
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done) => { done(new Blob(['frame'], { type: 'image/jpeg' })); });
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible');
  routes = installRoutes({
    [CAMERAS]: { body: { bindings: {} } },
    [FRAME]: { body: { ok: true } },
    [HEARING]: { body: fixtures.hearingState },
  });
});

afterEach(() => {
  cleanup();
  _testReset(); // ends the capture loop, and cancels a start that still waits on the camera
  unsubscribe();
  vi.useRealTimers();
  vi.restoreAllMocks();
  Reflect.deleteProperty(navigator, 'mediaDevices');
  reset();
  const last = routes;
  routes = undefined;
  uninstallRoutes(last);
});

describe('BF-1178: a camera error in a call', () => {
  it.each(['refused', 'disabled'] as const)('C-1 [%s] shows at the button and in the indicator, and stays', async (how) => {
    showCall();
    await fail(how);
    expectShown(TEXT[how]);
    expect(screen.getByTestId('camera-error-bar')).toContainElement(screen.getByRole('alert'));
    expect(screen.queryByTestId('camera-live-indicator')).toBeNull();
    expect(button()).toHaveAttribute('aria-pressed', 'false');
    expect(button()).toHaveTextContent('Camera off');
    expect(button()).toHaveFocus();

    const before = asked();
    await pass(3000);
    expectShown(TEXT[how]);
    expect(asked()).toEqual(before);
    expect(opened).toBe(1);
  });

  it.each(['refused', 'disabled'] as const)('C-2 [%s] goes when he asks again, and stays away once the camera runs', async (how) => {
    showCall();
    await fail(how);
    expectShown(TEXT[how]);

    let allow: () => void = () => {};
    const held = new Promise<void>((resolve) => { allow = () => { resolve(); }; });
    ask = () => held.then(grant);
    installed().route(FRAME, { body: { ok: true } });
    try {
      await press();
      expect(opened, 'premise: the camera was asked for again').toBe(2);
      expect(useCameraStore.getState().active, 'premise: the browser has not answered').toBe(false);
      expectGone();

      allow();
      await pass(1000);
      expect(cameras(), 'premise: the second camera is a new one, and it is live').toEqual(how === 'refused' ? ['live'] : ['ended', 'live']);
      expect(useCameraStore.getState().framesSent, 'premise: a frame was accepted').toBe(1);
      expect(screen.getByTestId('camera-live-indicator')).toBeInTheDocument();
      expectGone();
    } finally {
      allow(); // a case that failed before the answer leaves no request open; after the answer this does nothing
      await pass();
    }
  });

  it.each<{ way: string; clear: () => Promise<void> }>([
    { way: 'DISMISS', clear: async () => { fireEvent.click(screen.getByRole('button', { name: 'DISMISS' })); } },
    { way: 'the stop that End makes', clear: async () => { await act(async () => { await stopCameraStream(); }); } },
  ])('C-3 [$way] clears it in both places', async ({ clear }) => {
    showCall();
    await fail('disabled');
    expectShown(TEXT.disabled);

    await clear();
    expectGone();
    expect(opened).toBe(1);
  });

  it('C-4 bindings that cannot be read show in the live bar, without DISMISS, until they are read', async () => {
    installed().route(CAMERAS, { status: 500, body: {} });
    showCall();
    await press();
    await pass(1000);
    expect(asked(), 'premise: the bindings were asked for and no frame was sent').toEqual([CAMERAS]);
    expect(useCameraStore.getState().active, 'premise: the camera is live').toBe(true);
    expectShown(UNREAD);
    expect(screen.getByTestId('camera-live-indicator')).toContainElement(screen.getByRole('alert'));
    expect(screen.queryByTestId('camera-error-bar')).toBeNull();
    expect(screen.queryByRole('button', { name: 'DISMISS' })).toBeNull();
    expect(button()).toHaveAttribute('aria-pressed', 'true');

    installed().route(CAMERAS, { body: { bindings: {} } });
    await pass(1000);
    expect(asked(), 'premise: the next tick read them and sent a frame').toEqual([CAMERAS, CAMERAS, FRAME]);
    expectGone();
    expect(screen.getByTestId('camera-live-indicator')).toBeInTheDocument();
  });
});

describe('BF-1178: the place of the error bar', () => {
  it('S-1 in a strip it is not fixed and the text wraps; DISMISS has a minimum size on Mobile only', async () => {
    const minimum = (): string[] => {
      const { minWidth, minHeight } = screen.getByRole('button', { name: 'DISMISS' }).style;
      return [minWidth, minHeight];
    };
    ask = refuse;
    const mobile = render(<CameraLiveIndicator placement="flow" touch />);
    await act(async () => { await startCameraStream(); });
    expect(said, 'premise: the text was set').toContain(TEXT.refused);
    const alert = within(screen.getByTestId('camera-strip')).getByRole('alert');
    expect(alert.textContent).toBe(TEXT.refused);
    expect(alert.style.whiteSpace).toBe('');
    expect(screen.getByTestId('camera-error-bar').style.position).toBe('');
    expect(minimum()).toEqual(['24px', '24px']);

    mobile.unmount();
    render(<CameraLiveIndicator placement="flow" />);
    expect(minimum()).toEqual(['', '']);
  });

  it.each([
    { corner: 'tr', edge: 'top', bar: '44px', rest: '44px', one: '80px', two: '116px' },
    { corner: 'bl', edge: 'bottom', bar: '8px', rest: '8px', one: '44px', two: '80px' },
  ] as const)('K-1 [$corner] it is one line in the corner, and the hearing block steps clear of it', async ({ corner, edge, bar, rest, one, two }) => {
    useCameraStore.setState({ indicatorCorner: corner });
    render(<><CameraLiveIndicator /><HearingStatus /></>);
    await pass();
    const hearing = screen.getByTestId('hearing-status');
    expect(hearing.style[edge], 'premise: the block stands at the first step').toBe(rest);
    expect(getInsets().camera, 'premise: nothing of the camera is shown').toBeUndefined();

    ask = refuse;
    await act(async () => { await startCameraStream(); });
    expect(said, 'premise: the text was set').toContain(TEXT.refused);
    const shown = screen.getByTestId('camera-error-bar');
    expect(shown.style.position).toBe('fixed');
    expect(shown.style[edge]).toBe(bar);
    expect(screen.getByRole('alert').style.whiteSpace).toBe('nowrap');
    expect(hearing.style[edge]).toBe(one);
    expect(getInsets().camera?.edge).toBe(edge);

    act(() => { useScreenStore.setState({ active: true }); });
    expect(screen.getByTestId('screen-live-indicator').style[edge]).toBe(one);
    expect(hearing.style[edge]).toBe(two);
  });
});
```

| Case | On the base it fails at |
|---|---|
| C-1 (2 runs), C-2 (2), C-3 (2), C-4 | the first `expectShown`: no alert. The premises before it hold |
| S-1 | `camera-strip` is not on the page |
| K-1 (2) | `camera-error-bar` is not on the page |

- **The 503 on the base.** `said` holds the text there too, because the store had it for one moment. So the case fails on what the page shows and not on its premise.
- **Timers and held requests.** The capture loop and the time limits of an upload and of a read of the bindings are UC's (UC:139, 207, 318). `_testReset` and the stop clear the loop, and each limit is cleared when its request settles. The hearing block's audio link is replaced, and the indicator's speech timer needs an event that no case sends. C-2 holds one camera request. Its `finally` answers it inside `act`, also when an assertion failed before the answer, and `_testReset` then stops the camera that it opened.
- **End itself** is a press in PCT. Its call of the stop is pinned by `ProfileChatTab.bf1027.test.tsx:731-737` for the call that ends elsewhere, and row P-2 of section 12 presses End.

## 5. Enumeration

**The mounts.** The indicator: `App.tsx:155` (corner), `CompactApp.tsx:231` (strip), `MobileShell.tsx:244` (strip, touch). The call view: PCT:2877 only, for a call with one member and for a group. So each shell that shows the camera button also mounts the indicator.

**Tests that read or set `error`, or drive a 503**

| Lines | State | After the change |
|---|---|---|
| `useCameraStream.test.ts:89`; `useCameraStream.bf933.test.ts:440` | after a refusal: the text | the same |
| `useCameraStream.bf933.test.ts:216, 311` | after a stop and a new start: `null` | the same |
| `useCameraStream.bf933.test.ts:408-417` | after a 503 on a running stream: not active, released, no timer. It does not read `error` | the same. `error` now holds the text |
| `useCameraStream.bf933.test.ts:268-288` | after a 503 whose body never arrives and is cut by the upload deadline: not active, released, no timer. It does not read `error` | the same. `error` now holds `camera disabled by server: unknown` |
| `cameraBindings.bf1154.test.tsx:242-286, 326` | a failed, a good and a cancelled read of the bindings | the same |
| `cameraBindings.bf1154.test.tsx:417, 421`; `PerceptionLivePanel.unnamedCameras.bf1162.test.tsx:209` | the line in Settings | the same |

The other tests that name `error` with this store set it to `null`. No test mounts the indicator, the hearing block or the call view with an `error` that is not `null`, so none changes its result.

**Source-text tests:** `whisperStt.test.ts:167-172` reads CI and wants `perception-stt-badge` and `'#f0b060'`. Both stay.

**Browser specs** (`ui/e2e`; CI runs none): none starts the camera through the app. `ad1308s3c-layout.spec.ts:330-331` sets the store to active with no error. `meeting-avatars.spec.ts:36-57` opens a call with no camera, and `:104-113` opens a microphone. The other hits refuse `getUserMedia` as part of the isolation. No existing spec is run for this change.

## 6. Mutation table

21 rows. Each `old` is a part of one line and occurs once in its final file. "(none)" removes it. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | UC | `void stopCameraStream().catch(() => undefined);` | (none) | C-1 [disabled] |
| 2 | UC | ``useCameraStore.getState().setError(`camera disabled by server: ${body.error ?? 'unknown'}`);`` | (none) | C-1 [disabled] |
| 3 | UC | ``?? 'unknown'}`);`` | ``?? 'unknown'}`); useCameraStore.getState().reset();`` | C-1 [disabled], C-3 |
| 4 | UC | `useCameraStore.getState().setError(null);` | (none) | C-2 |
| 5 | CI | `useCameraStore((s) => s.error)` | `(null as string \| null)` | C-1 |
| 6 | CI | ` && cameraError === null) return null;` | `) return null;` | C-1 |
| 7 | CI | `role="alert" ` | (none) | C-1 |
| 8 | CI | `title={cameraError} ` | (none) | C-1 |
| 9 | CI | `{!active && errorText && (` | `{errorText && (` | C-4 |
| 10 | CI | `{errorText}{/* BF-1178 */}` | (none) | C-4 |
| 11 | CI | `onClick={() => setError(null)}` | `onClick={() => {}}` | C-3 ['DISMISS'] |
| 12 | CI | `const errorStyle: CSSProperties = flow` | `const errorStyle: CSSProperties = !flow` | S-1, K-1 |
| 13 | CI | `...place(cornerStyle),` | (none) | K-1 |
| 14 | CI | `ref={cameraRef} data-testid="camera-error-bar"` | `data-testid="camera-error-bar"` | K-1 |
| 15 | CI | `onClick={() => setError(null)} style={{ ...target,` | `onClick={() => setError(null)} style={{` | S-1 |
| 16 | HS | `s.active \|\| s.error !== null` | `s.active` | K-1 |
| 17 | MV | `useCameraStore((s) => s.error)` | `(null as string \| null)` | C-1 |
| 18 | MV | `aria-describedby={cameraError === null ? undefined : errorId}` | (none) | C-1 |
| 19 | MV | `cameraError === null ? Math.round(160 * scale) : 'auto'` | `Math.round(160 * scale)` | C-1 |
| 20 | MV | `id={errorId} data-testid="captain-camera-error"` | `role="alert" id={errorId} data-testid="captain-camera-error"` | C-1 |
| 21 | MV | `{cameraError !== null && (` | `{cameraError !== null && !cameraActive && (` | C-4 |

`\|` stands for the bar. Row 3 puts back what the base's order did. No row removes only `.catch(() => undefined)` of UC-1: no case makes the stop fail, so that mutant would survive.

The campaign runs once, on the reviewed tree. Its baseline is TA (10 runs), and every row runs TA. Record the base tree and the sha256 of UC, CI, HS and MV.

## 7. Milestones

One Builder delegation, about 10 tool calls; stop and report at 20. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** Any hunk in UC, CS, CI, HS, MV, PL or PCT since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of UC, CI, HS, MV and TA as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Runs the pages of section 12 on the base.**
5. **Measures the base counts** of Run B, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (29) | `hooks/__tests__`: `useCameraStream.test`, `useCameraStream.bf933`, `cameraBindings.bf1154`. `perception/__tests__`: the six `CameraLiveIndicator*`, the five `HearingStatus*`. `profile/__tests__`: `MeetingView.test`, `.captain`, `.speaking`, `.reducedMotion`, `.callStatus.ad1434`, `.bodyState.ad1364s1b`, `.framing.ad1364s1a`. `src/__tests__`: `CompactApp.camera.bf1153`, `MobileShell.camera.bf1161`, `layoutCrossing.ad1308s3c`, `ad1378Labels`. `settings/sections/__tests__`: `PerceptionLivePanel.bindingNotes.bf1153`, `PerceptionLivePanel.unnamedCameras.bf1162`. `audio/__tests__/voiceActivity.ownership`. `bridge/__tests__/BridgeEnvironment.micLabel.ad1435` |

Each run is guarded: one worker, the lane's memory cap and time limit. The counts of Run B are the orchestrator's measurement on the base.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. More than 0 there, or a rise in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | 10 run, 10 fail, each where section 4 says |
| M2 | the other blocks; Runs A and B | A 10 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the pages on the candidate | exit 0; section 12's counts; 21 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- CS with its `reset`, and what every other stop does.
- PL with its line, the three texts, and the browser's own permission prompt.
- The capture loop with its limits and its pauses after a 429, the camera preview, the binding select, and REVOKE.
- The indicator, the hearing block and the call view while `error` is `null`.
- The screen share, and the vessel's routes.
- The files of BF-1171 to BF-1173.

## 9. Follow-ups (not here)

Search for duplicates before filing. The search of 2026-12-30 over the 223 comments of #2034 (`gh api --paginate`; the control `F440` finds 3) found one unrelated hit for `useScreenStream` (`8203732449`, F451: the screen stream's one-shot upload deadline) and none for `getDisplayMedia`, `unplugged` or `onended`: no duplicate is identified.

**Closed by this change,** after the merge: F440 on #2034.

**New rows for #2034:**

- **The screen share's errors show only in Settings, and a 503's shows nowhere** (P3, ordinary reach; by reading; size: no). It is the same defect in its own files.
  - `ui/src/hooks/useScreenStream.ts:149-152` sets the text and then stops, and the stop's `reset` clears it (`:246-249`, `ui/src/store/useScreenStore.ts:32`).
  - A refused share keeps its text (`:206`), but only PL reads it (PL:68, 752-764). From the chat, a refused live share only sets the mode back to `once` (PCT:933-944).
  - Cure: the order of UC-1, and the text in the SCREEN LIVE place and at the chat's screen control.
- **A camera that ends by itself still reads CAMERA LIVE** (P3, ordinary reach: the camera is unplugged, or the browser's permission is taken back during a call; by reading; size: no).
  - UC listens for no `ended` event of its track. The screen share does (`useScreenStream.ts:218-222`).
  - Cure: on `ended`, stop and then set a text, which this change shows.
- **A Video call whose state write failed still starts the camera** (P3, ordinary reach: the vessel refuses the call's state while he presses Video call; pre-existing; by reading; size: no).
  - `handleStartCall` (`ui/src/components/profile/ProfileChatTab.tsx:1545-1573`) starts the camera whatever `setMeetingActive` returned (`:1561-1566`), and that call returns `null` for every answer that is not good (`ui/src/components/sidebar/threadApi.ts:573-589, 673-689`). The call view, which holds the camera button and the error lines, is mounted only while the thread says that the meeting is active (`PCT:2876-2882`), and another tab's call notice can make it say so (`ui/src/store/callLiveSync.ts:11-20`).
  - So, if the thread stays inactive, a camera that is refused there shows in the indicator and in Settings and at no call control, and a camera that is granted runs with no call view.
  - Cure: start the camera only for a call that is live, or show the error at the chat's call control.

**For the main lane (vessel):** none new. A 503 for `explicit_share_disabled` (RP:176-181) also stops the camera after FORCE DESCRIBE. BF-1154 recorded that for the main lane, and the page now names it.

**Considered, deferred:** plain words for the three texts (what to do about a refusal); handing on the focus after DISMISS and REVOKE.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. After a 503 the stream is released, the loop has ended, and `error` holds the 503's text. No start can come between the stop and the text.
2. A 503 whose answer or body arrives after a stop still changes nothing.
3. Every way to a new start, and every stop but the 503's own, clears the text.
4. There is one `role="alert"` for a camera error in each shell, and the call view's text has none.
5. With `error` equal to `null`, the indicator, the hearing block and the call view draw what they drew on the base.
6. The error bar, the SCREEN LIVE bar and the hearing block take separate steps in all four corners.
7. TA lists every request, records the text before it asserts what the page shows, gives each granted camera a track of its own, and leaves no timer and no open camera request, also when a case fails.
8. Each `old` of section 6 occurs once in its final file.
9. The Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1178, claimed on #2173 (`8228326658`). The Architect found no other use in the commit messages of all refs, `ui/src`, `ui/e2e` or `prompts/` on 2026-12-30. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1178 -- a camera error shows at the call's camera button and in the indicator (<date>, #2034 F440)
- **The rule.** The camera store's `error` shows in three places: Settings, the camera indicator, and the lines under the call's camera button. The indicator shows it also when nothing is live, in a bar with DISMISS.
- **One field.** The 503 branch stops the stream first and sets its text afterwards. Every other stop still clears the text, and so does the next start.
- **The alert.** The indicator's text is the one `role="alert"` of a camera error. It is inserted already holding its text, so no spoken announcement is promised. The camera button carries the same text as its description.
- **The stack.** A camera error takes the camera's step of the corner stack, so the hearing block steps clear of it as it does of a live camera.
- **What it does not cover.** The texts keep their technical words. The screen share has the same defect in its own files. A camera that ends by itself still reads as live. After DISMISS the focus falls to the page, as after REVOKE.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1178 (<date>), #2034 -- a camera that the browser refuses or the vessel answers with 503 says so in the call.**`
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
  - It keeps the qualifications of the DECISIONS entry, and it says that only Chromium was measured, with a stand-in for the browser's refusal.
  - Remaining: the three new rows of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a camera that cannot be used says so in the call`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1178: a camera error shows at the call's camera button and in the indicator (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1178 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - When the browser refused the camera, only Settings said so. When the vessel refused the frames, nothing did.
  - Now the reason stands under the call's camera button and in the camera's corner. It goes when he tries again, ends the call or presses DISMISS.
  - The same places now also say that the camera bindings could not be read.
  - What it does not do: the words are still technical, the screen share is unchanged, and a camera that is unplugged still reads as live.
  - The measurement: the Chromium version, the two windows, the stand-in refusal, and what each tree showed. No other browser was measured.
- `npx tsc -b`, and the whole UI suite on the candidate: **622** files, **7,652** passed, 1 skipped on this tree. If the measured base differs from 621 files and 7,642 passed, add 1 file and 10 passed to it.

**The pages.** Lab files outside the repository, in `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`.

| File | Made from | Changes |
|---|---|---|
| `e2e/bf1178-probe.spec.ts`, `e2e/_helpers.bf1178.ts` | the two files of the lane's folder `bf1161-probe` | the rows below in place of P-1 to P-3; the tree identity is UC, CI, HS and MV. The d1280 project's window, entry and boot come from `bf1153-probe.spec.ts` |
| `playwright.bf1178probe.config.ts`, `vite.bf1178probe.config.ts` | the two `bf1161probe` configurations | their own spec, port and output folder (`chromium-bf1178`); the projects m390 and d1280 |

- **Port 5273,** from `PROBOS_BF1178_PORT` with that default, in both configurations. No lab configuration named it on 2026-12-30, and BF-1176 and BF-1177 take 5271 and 5272. Check before every run that nothing listens on it. If something does, set the variable to a free port that no lab configuration names, and note it.
- **Command,** in the lab's `ui`, through the lane's capped runner, with `PROBE_LABEL` ending in `base` or `cand`: `npx playwright test -c playwright.bf1178probe.config.ts --workers=1 --max-failures=0`. Every run has its own label.
- **The tree.** The lab's `src` equals the tree under test by hash before each run. A `cand` label needs `camera-error-bar` in CI, and a `base` label needs it absent.
- **The refusal.** An init script after the isolation's wraps `navigator.mediaDevices.getUserMedia`: while `window.__probeRefuse` is true it rejects with `new DOMException('Permission denied', 'NotAllowedError')` and counts the call. Otherwise it passes the call on to the fake camera.
- **The 503.** The frame stub answers `fixtureStatus(503, { error: 'camera_disabled' })` while the row asks for it. The row declares that one failed request, so its console echo is expected.
- **Records.** Each text, box and count is written to the row's JSON before anything is asserted on it.

| Row | Steps |
|---|---|
| **P-1** (m390) | Refuse. Tap Call, then Video call. Read the page. Allow the camera, tap the camera button, wait for a frame, and read again |
| **P-2** (m390) | Let the frames answer 503. Tap Call, then Video call. Wait until the store is not active, then 2.5 s more. Read the page. Tap End call and read again |
| **P-3** (d1280, corner tr, the hearing stub with one member) | Record the hearing block's box. Refuse. Start the camera through `startCameraStream`, imported from the page. Read the boxes. On the candidate, click DISMISS and read again |

**Premises, asserted first.** P-1: the page called `getUserMedia` once, no frame reached the stub, the call is live, the store is not active. P-2: the camera was live with the fake device's track, one frame was answered 503, and the store is then not active. P-3: the hearing block is in view and the store holds the refusal's text.

| | Expected on the base | Expected on the candidate |
|---|---|---|
| P-1, after the refusal | the text is nowhere on the page | the strip's alert is in view with the whole text; the same text stands under the camera button; the button reads "Camera off" |
| P-1, after the second try | the camera is live | the camera is live and the text is nowhere |
| P-2, after the 503 | the text is nowhere, and the store's `error` is `null` | as in P-1, with `camera disabled by server: camera_disabled`. No second frame came |
| P-2, after End | the call has ended | the call has ended and the text is nowhere |
| P-3, after the refusal | no bar; the hearing block has not moved | the bar is in view, 8 px from the right edge and at most 36 px high; it overlaps neither the hearing block nor the BRIDGE toggle; the hearing block stands 36 px lower |
| P-3, after DISMISS | not run | the bar is gone, and the hearing block has its first box again, within 1 px |

Recorded without a verdict: whether the text under the button is in view on m390 without scrolling, the number of its lines, and the width of the bar.

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a page error, a denied request, a label that does not fit the tree, or a failed premise | the page is wrong. Repair it and run the row again |
| 2 | on the base, the text shows outside Settings | stop. The premise goes back to the Architect |
| 3 | on the candidate, a text, a box or a count differs from its column | stop. The finding goes to the Architect. A second run does not replace it |
| 4 | the rows read as their columns say | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel. Block the camera for the page in the browser's site settings, then start a video call. The reason stands under "Camera off" and in the camera's corner. Allow the camera, press the button again, and the reason goes.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 21 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. Rows P-1 to P-3 end on line 4 of the result table, on both trees.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-1154's section 9 found this row. The hearing block already shows refusals as `role="alert"` in this corner (HS:226-232). BF-1153 and BF-1161 gave Compact and Mobile the strip, so one change of the indicator reaches all three shells.

**External.** One search. [MDN on the alert role](https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Reference/Roles/alert_role): for content that is shown dynamically; it also advises an alert that is on the page first and then filled, and says that one inserted already holding its text generally leads to no announcement. [W3C technique ARIA19](https://www.w3.org/WAI/WCAG21/Techniques/aria/ARIA19) keeps an empty alert container on the page and fills it. Neither is followed on that point: an indicator with nothing to say draws nothing here, and the neighbours insert theirs whole (HS:226-232). The role is used, and no announcement is promised (Limits). No entry of `docs/research/reference-projects.md` treats this.

**Blind spots that the row does not name**

- The bindings' text shows while the camera is live, so the live bar needs a place for it too (C-4).
- The hearing block would have covered the new bar (K-1).
- On a page without HTTPS the browser gives no camera interface at all. That failure takes the same path as a refusal (UC:277-284), so its text now shows as well.
- Two failures with the same text in a row are announced again only if the page drew the empty state between them. A refusal that the browser reports in a later task draws it; a missing camera interface (a page without HTTPS) fails in the task of the press (UC:277-284), so it does not. No announcement is promised either way (Limits).

## 15. Verified Against Codebase (2026-12-30, tree `4427cee04`)

| Claim | Line |
|---|---|
| a stop does all its work before its promise: no `await` in it | UC:75-98, 323-326 |
| `reset` clears `error`, and BF-301's comment is about the corner only | CS:143-145 |
| the inset is measured after every render from the elements that are drawn | `ui/src/components/ui/indicatorInset.ts:112-144` |
| the vessel's 503 bodies for a camera frame | RP:146-181 |
| types are checked for the tests too, with `strict` | `ui/tsconfig.json` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| one component reads the camera's `error` | `useCameraStore` over the production files of `ui/src` | 38 lines in 10 files; the one component that selects `error` is PL:43 |
| no other writer | `setError`, `reset()`, `BINDINGS_UNREAD` over the camera files | UC:145, 146, 214, 266, 284, 325, 330 |
| no other start or stop of the camera | `startCameraStream`, `stopCameraStream` over `ui/src` | production: `App.tsx:76`, `CompactApp.tsx:121`, CI:393, MV:318, PCT:1494, 1566, 1580, PL:169, 171, and UC itself |
| no other opening of a camera | `getUserMedia(` over the production files of `ui/src` | UC:277, and `voiceActivity.ts:684, 688`, which open audio only |
| the camera's track has no `ended` handler | `.onended`, `'ended'` over the production files of `ui/src` | `useScreenStream.ts:219`, `voiceActivity.ts:783-786`, `voice.ts:1026`, and session states of the browser workstation; none in UC |
| no source-text test pins a changed line | `?raw` and `readFileSync` of UC, CS, CI, HS, MV over `ui/src` | `whisperStt.test.ts:32` only |
| no browser spec starts the app's camera | `getUserMedia`, `fake-device`, `perception/camera`, `useCameraStore`, `camera-live`, `captain-camera` over `ui/e2e` | the hits of section 5 |
| the new names are free | `BF-1178`, `bf1178`, `camera-error` over `ui/src`, `ui/e2e` and `prompts` | no use as a new name; the hits are `perception-camera-error` in PL and its tests |
| the number is free | `git log --all --grep=BF-1178` | 0 |
| port 5273 is free | `52(6[5-9]\|7[0-9]\|8[0-9])` over the lab's `playwright*.ts` and `vite*.ts` (`\|` stands for the bar) | 5265 to 5268 only |
| the anchors of the two trackers occur once | the Era V heading in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | 1; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser. The red table, the act lines, the mutation killers and every browser column are by reading.

## Build notes

Built on 2026-12-30 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f192` on the branch `fix/bf-1178-a-camera-that-the-browser-refuses-or-the-vessel-answers-with-503-says-so-at-the-calls-camera-button-and-in-the-indicator-20261230`, cut from `106281711` (the merge of the HXI batch 5 as #2349, merged 2026-12-30 19:49:57Z; its `ui` tree is `a7156692f76f727d90be434b75484062dc2e5a63`), and merged, with the other items of batch 6 (BF-1176, BF-1177 and BF-1178), into the batch branch `fix/bf-1176-bf-1177-bf-1178-the-hxi-batch-6-20261230`, cut from `origin/main` `55aac7794f38c76cb372070294cbbec7b111fbaf` (the merge of the main lane's pull request #2350, merged 2026-12-30 22:24:36Z; its `ui` tree is `a7156692f76f727d90be434b75484062dc2e5a63`) by three merge commits (`e8ccd1011` for BF-1176, `d49e7326e` for BF-1177 and `afe52fe13` for BF-1178; the batch's `ui` tree is `0b45f77209c796feab644a191742c146a2b0678a`, which differs from `a7156692f76f` only by the 13 `ui/` paths of the three items). One change for #2034 (F440): **BF-1178**: a camera error shows at the call's camera button and in the indicator. UI and documents only; no new AD number. The number BF-1178 was claimed on #2173 (`8228326658`, with BF-1176 and BF-1177) and the main lane confirmed it as the HXI lane's (`8236552513`); the orchestrator enumerated the BF numbers again on 2026-12-30 at 22:59Z (`enum_bf_numbers.py --floor 1150`; the record is `bf-enum-b6-2259z.txt` in the lane's files): the highest number in use is BF-1180, which the main lane holds with BF-1175 and BF-1179, and BF-1176 to BF-1178 stand in this batch's own commits and contracts and in the claim notes, in no issue title and in no row of the roadmap's Bug Tracker. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1178-a-camera-that-the-browser-refuses-or-the-vessel-answers-with-503-says-so-at-the-calls-camera-button-and-in-the-indicator.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-30 and revised three times: revision 1 (the orchestrator) after contract review round 1 (fifteen findings: one P2, five P3 and nine P4, three of them tagged size; each was checked against the tree: thirteen were repaired, with the code hunks of the 503 branch and of the test's camera model written by the Architect, one became a Limit and a follow-up row (a Video call whose call-state write failed has no call view when the thread stays inactive), and one was refuted with its reason (a refused camera has no stop to clear its text, so DISMISS stays)), revision 1b after round 2, a delta review (three P4 wording findings), and revision 1c after the code review (one size finding, see Review). It was committed before the code, as `5b51f4a53` (revision 1b) and `cf4edf596` (revision 1c). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1178: a camera error shows at the call's camera button and in the indicator.** A camera that the browser refused showed its reason only in Settings (Perception), and a 503 to a camera frame showed it nowhere: the stop that follows the 503 clears the camera store's single `error` field at once (`reset`). Now the 503 branch of `useCameraStream` stops the camera first and sets the text after it, in the same turn (a fault in the stop is dropped, as the catch did before). The camera indicator shows the field: inside the CAMERA LIVE bar while the camera is live (without DISMISS, because the page goes on trying), otherwise in a bar of its own with DISMISS, one line in a corner (cut at 460 px or 45 % of the window's width, whichever is less; the `title` holds all of it) and wrapped in the strips of Compact and Mobile. The call view's camera button is described by the field and the text stands in full under the button, whose tile grows by its lines; the button still reads "Camera off" after a refused start or a 503. The hearing block steps clear of the new bar as it does of CAMERA LIVE. The indicator's text is the one `role="alert"` of a camera error. The text goes with the next start, with any stop, or with DISMISS (the bindings' text also when they are read). Limits, as the contract states them: no spoken announcement is promised (an alert that is inserted already holding its text may not be announced, and what a screen reader makes of it was not measured); the texts keep their technical words; there is one field, so the last error replaces an earlier one, and DISMISS also clears the line in Settings; after DISMISS the focus falls to the page, as after REVOKE; a Video call whose call-state write failed has no call view while the thread stays inactive (section 9); the screen share has the same defect in its own files, and a camera that ends by itself still reads as live (both in section 9); and the page of the contract's section 12 measures only Chromium, with a stand-in for the browser's refusal.
- **The files.** Production (4): `ui/src/hooks/useCameraStream.ts` (4 changed lines: +3 and -1), `ui/src/components/perception/CameraLiveIndicator.tsx` (54: +50 and -4), `ui/src/components/perception/HearingStatus.tsx` (13: +7 and -6) and `ui/src/components/profile/MeetingView.tsx` (18: +16 and -2). Tests: 1 new file, `ui/src/components/perception/__tests__/cameraErrors.bf1178.test.tsx` (TA, 292 lines, 10 runs); no existing test changes and none is retired. Five paths in all, 368 insertions and 13 deletions (the commit `8750386af`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **Commits.** The contract `5b51f4a53` and `cf4edf596`; commit 1, the code, `8750386af` (the five `ui/` paths).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied TA-1, UC-1, CI-1 to CI-5, HS-1 to HS-3 and MV-1 to MV-5 (revision 1b) and, after the code review, a second delegation of the same kind applied the one-line deletion in TA, checked by hash. The orchestrator compared the hashes itself: `useCameraStream.ts` `CE8755311AEEA2840DBD51B2C2D23561BFADDD8EDBC41ED7121B8A0417360D63`, `CameraLiveIndicator.tsx` `9AF95979592FFD3514D94F0CE7F745FBB8B64B2DAE7BF153617DBABDB5E60FD8`, `HearingStatus.tsx` `47387BB489FF8C3E4EBC3AD878BF711683D54B608DEE3BDF0678091BBDC6BF2B`, `MeetingView.tsx` `C20DC5CED5C1F19C282D8DC4738C8DD03206DF5306C983F27F9CCB16873BDE79` and TA `DBC21069762D09BCD8B77E1A273F54C137985680BFE235886C748EEA009C2DEA`, and the commit is that tree. The block checker read revision 1c CLEAN (14 production blocks, 1 test block, 1 tracker block, 15 SEARCH/REPLACE pairs, 21 mutation rows).
- **Not changed,** as the contract's section 8 lists: the camera store with its `reset` and what every other stop does; the Settings panel with its line and its three texts; the capture loop with its limits and its pauses after a 429, the camera preview, the binding select and REVOKE; the indicator, the hearing block and the call view while `error` is `null`; the screen share and the vessel's routes; and the files of BF-1176 and BF-1177.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (10 runs); **B** = 29 files that read the camera store, the indicator, the hearing block or the call view (`useCameraStream.test`, `useCameraStream.bf933`, `cameraBindings.bf1154`, the six `CameraLiveIndicator` files, the five `HearingStatus` files, seven `MeetingView` files, `CompactApp.camera.bf1153`, `MobileShell.camera.bf1161`, `layoutCrossing.ad1308s3c`, `ad1378Labels`, two `PerceptionLivePanel` files, `voiceActivity.ownership` and `BridgeEnvironment.micLabel.ad1435`), run in three calls of 12, 12 and 5 files. **The base** is the tree of `106281711` (a clean scratch tree, with the candidate's TA added as an untracked file; removed afterwards). The clock times are the starts of the Vitest runs and, for `npx tsc -b`, the stamps of the guarded wrapper's ledger (`tsc-guarded.csv`), written when each run ended; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the runs' own files are in `capped-b6`, and the records are `run-A-red.txt`, `run-AB-cand.txt` and `run-B-base.txt`, all in the lane's files).

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (22:10:57Z, before the review's one-line deletion in TA, which can add no type message) | exit 0 (25.1 s, peak 1,429 MB); the batch tree's type check below covers the final files |
| Green on the candidate, with the final TA (22:33:08Z) | **A 10 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (4.3 s, peak 349 MB) |
| The red table (the final TA over the base's code, 22:33:22Z) | **A: 10 run, 10 failed, 0 passed**: C-1, C-2 and C-3 (both runs of each) and C-4 fail at "Unable to find an accessible element with the role alert"; S-1 fails at the missing `camera-strip`; K-1 (both runs) fails at the missing `camera-error-bar`; exit 1 (4.5 s, peak 352 MB), as the contract says; 0 act lines |
| B on the candidate (three runs, started 22:11:54Z, 22:12:23Z and 22:12:56Z) | **271 passed** (29 files: 88 in 12 files, 138 in 12 files and 45 in 5 files), 0 failed; 26 `stderr |` headers (23 and 3) and 8 `not wrapped in act` lines (`layoutCrossing.ad1308s3c` 1 and `voiceActivity.ownership` 7) |
| B on the base (three runs, started 22:13:27Z, 22:13:55Z and 22:14:28Z) | **271 passed** (88, 138 and 45), each file's passed, failed and skipped counts equal to the candidate's, and the same headers and act lines (23 and 3; 1 and 7) |

### Campaign of record

The mutation campaign is the 21 rows of the contract's section 6 over a baseline of 10 runs (TA; every row runs it). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-part change in one of the four production files that the cases its cell names are to kill. **It ran twice, with the same result: 22 runs (the baseline and 21 rows), the baseline passed 10 of 10, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 337 to 365 MB).** The first run (the runner logs of its baseline and of its last row started 22:15:26Z and 22:19:40Z) was on the TA before the review's deletion, the second (22:34:13Z and 22:38:44Z) on the final TA. The records are `campaign-bf1178.json` and `campaign-bf1178-r1c.json` in the lane's files (the base tree is `106281711`, and the sha256 of the four production files are the ones above).

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 10 runs | none (baseline) | none | 10 passed (10) | none |
| 1 | `ui/src/hooks/useCameraStream.ts` | C-1 [disabled] | 4 failed, 6 passed (10) | **C-1**, C-2, C-3 |
| 2 | `ui/src/hooks/useCameraStream.ts` | C-1 [disabled] | 4 failed, 6 passed (10) | **C-1**, C-2, C-3 |
| 3 | `ui/src/hooks/useCameraStream.ts` | C-1 [disabled], C-3 | 4 failed, 6 passed (10) | **C-1**, C-2, **C-3** |
| 4 | `ui/src/hooks/useCameraStream.ts` | C-2 | 2 failed, 8 passed (10) | **C-2** |
| 5 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-1 | 10 failed, 0 passed (10) | **C-1**, C-2, C-3, C-4, K-1, S-1 |
| 6 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-1 | 9 failed, 1 passed (10) | **C-1**, C-2, C-3, K-1, S-1 |
| 7 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-1 | 10 failed, 0 passed (10) | **C-1**, C-2, C-3, C-4, K-1, S-1 |
| 8 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-1 | 7 failed, 3 passed (10) | **C-1**, C-2, C-3, C-4 |
| 9 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-4 | 1 failed, 9 passed (10) | **C-4** |
| 10 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-4 | 1 failed, 9 passed (10) | **C-4** |
| 11 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-3 ['DISMISS'] | 1 failed, 9 passed (10) | **C-3** |
| 12 | `ui/src/components/perception/CameraLiveIndicator.tsx` | S-1, K-1 | 3 failed, 7 passed (10) | **K-1**, **S-1** |
| 13 | `ui/src/components/perception/CameraLiveIndicator.tsx` | K-1 | 2 failed, 8 passed (10) | **K-1** |
| 14 | `ui/src/components/perception/CameraLiveIndicator.tsx` | K-1 | 2 failed, 8 passed (10) | **K-1** |
| 15 | `ui/src/components/perception/CameraLiveIndicator.tsx` | S-1 | 1 failed, 9 passed (10) | **S-1** |
| 16 | `ui/src/components/perception/HearingStatus.tsx` | K-1 | 2 failed, 8 passed (10) | **K-1** |
| 17 | `ui/src/components/profile/MeetingView.tsx` | C-1 | 7 failed, 3 passed (10) | **C-1**, C-2, C-3, C-4 |
| 18 | `ui/src/components/profile/MeetingView.tsx` | C-1 | 7 failed, 3 passed (10) | **C-1**, C-2, C-3, C-4 |
| 19 | `ui/src/components/profile/MeetingView.tsx` | C-1 | 7 failed, 3 passed (10) | **C-1**, C-2, C-3, C-4 |
| 20 | `ui/src/components/profile/MeetingView.tsx` | C-1 | 7 failed, 3 passed (10) | **C-1**, C-2, C-3, C-4 |
| 21 | `ui/src/components/profile/MeetingView.tsx` | C-4 | 1 failed, 9 passed (10) | **C-4** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1176-bf-1177-bf-1178-the-hxi-batch-6-20261230` at `afe52fe1365068871290a1c8a9ff82f48997c3c4` (its `ui` subtree `0b45f77209c796feab644a191742c146a2b0678a`; against `origin/main` `55aac7794`, whose `ui` subtree is `a7156692f76f727d90be434b75484062dc2e5a63`, thirteen `ui/` paths differ). `npx tsc -b` there: exit 0 (20.2 s, peak 1,570 MB; the ledger `tsc-guarded.csv`, 23:40:20Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, after the start note on the coordination issue (`8237713279`) and each after a read of that issue (shards at 23:16:09Z, 23:24:12Z and 23:32:15Z; the commit charges read at their starts: 57.1%, 54.5% and 54.6%): **624 files, 7,679 passed and 1 skipped** (shard 1: 208 files and 2,396 passed, 473.6 s, peak 1,404 MB; shard 2: 208 files and 2,783 passed, 474.1 s, peak 1,269 MB; shard 3: 208 files and 2,500 passed and 1 skipped, 444.6 s, peak 1,478 MB). The base is that `ui` subtree `a7156692f76f`, on which the whole-suite run of the previous batch measured **621 files, 7,642 passed and 1 skipped**; this batch adds 3 files and 37 runs (BF-1176 4 runs in its new file, BF-1177 23 and BF-1178 10; the helper and the comment that two of the items change add no run), and 621 + 3 and 7,642 + 37 are the measured 624 and 7,679. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page (the probe in Chromium 148.0.7778.96, 2026-12-30; port 5273; the project `m390`, the Mobile shell at 390 x 844 with a coarse pointer (rows P-1 and P-2), and the project `d1280`, the full App at 1280 wide (row P-3); every request answered by the probe's own stubs; the camera is Chromium's fake device (`--use-fake-device-for-media-stream` and `--use-fake-ui-for-media-stream`, the permission `camera` only); the lab's source made equal to each tree's by file count and SHA-1, and the lab's `e2e/_helpers.ts` the lab's own guarded copy, sha256 `54D890846A44ACD34FA82D40656D9E4153009B3F6563B5FF3F46CA65B9F00E28`).** The refusal is a stand-in: an init script wraps `navigator.mediaDevices.getUserMedia` and, while a row asks for it, rejects with `DOMException('Permission denied', 'NotAllowedError')` and counts the call; the browser's own permission prompt was not exercised. The 503 is the frame stub's answer to a request. The probe was written by a `general-purpose` agent on `claude-sonnet-5.5` from the contract's section 12 and the lane's `bf1161-probe` files, and nothing was run by it; the orchestrator type-checked it (`npx tsc --noEmit -p tsconfig.bf1178-e2e.json`, a lab file; one run, ledger stamp 22:48:16Z, exit 0 in 1.9 s with no message: the same command form found type messages in the probes of BF-1176 and BF-1177 in the same time). The run went through the orchestrator's runner on the candidate first (the first row's record starts at 22:49:18Z; 3 passed in 20.5 s by Playwright's own line) and then on the base (a scratch tree at `106281711`, the first row's record starts at 22:50:10Z; 3 passed in 19.7 s): **all three rows passed on both trees, with no failed premise and no failed verdict, and no request was denied or escaped and the page raised no error.** A verdict is true when the page reads as that tree's column says, so the raw readings are the evidence that the two trees differ:

| Row | On the base | On the candidate |
|---|---|---|
| P-1 (m390: the browser refuses the camera, Call, Video call; then the camera is allowed and the call button pressed) | the text `getUserMedia failed: NotAllowedError: Permission denied` is nowhere on the page (no alert, no error bar, no text under the button); the camera store holds it, the camera is not active and no frame was sent; the button reads "Camera off"; after the second try the camera is live | the error bar (366 x 54 px) stands in the strip, its alert (one line, 302 x 12 px) holds the whole text and the same text is its `title`; the same text stands under the button in 3 lines, and the button reads "Camera off"; after the second try the camera is live, the strip is the CAMERA LIVE bar and the text is nowhere |
| P-2 (m390: the frame stub answers 503, Call, Video call, the store not active and 2.5 s more, then End call) | the text `camera disabled by server: camera_disabled` is nowhere on the page, and the store's `error` is `null` (the stop cleared it); after End the call has ended | the text stands in the alert and under the button, the store's `error` holds it, and no second frame came; after End the call has ended, the store's `error` is `null` and the text is nowhere |
| P-3 (d1280: the hearing stub with one member, the refusal, then on the candidate DISMISS) | no bar; the hearing block has not moved (0 px) | the bar is in view (388 x 26 px), 8 px from the right edge and 26 px high, overlapping neither the hearing block nor the BRIDGE toggle; the hearing block stands 36 px lower (top 80 px, was 44); after DISMISS the bar is gone and the hearing block is back at its first box |

Only Chromium was measured, and not against the real vessel. The evidence is in the lane's files (`chromium-bf1178`, the labels `bf1178-r1-base` and `bf1178-r1-cand`).

### Review

- **Contract:** round 1 NOT READY (fifteen findings; repaired as above), round 2 (a delta review by the same reviewer) NOT READY (three P4 wording findings; repaired as revision 1b, with no third round because they were wording only); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`; nothing was run): **NOT READY with `Size findings` 1, and one P3 that is recorded.** The size finding (P4, ordinary test setup, not a regression): the test's mock of `@react-three/fiber` also named `useFrame`, which no module that the test loads imports (the call view imports `Canvas` and `useThree`, and `CrewVRM`, the one importer of `useFrame`, is mocked on the next line). The orchestrator's own enumeration of the test's import closure agrees (65 local modules reached, one of them imports the package, and the same probe finds `useFrame` where the real `CrewVRM` is loaded). **Deleted in round 1; the focused runs and the campaign were then repeated on the final TA (A 10 passed, the red table 10 failed, 21 of 21 rows killed), and the delta was reviewed (round 2),** because the written rule lets a deletion of this kind go without a second review only if a repo-wide `git grep` of the deleted name finds no other use, and `useFrame` is a name that other modules and other tests use on their own (the orchestrator's enumeration, by contrast, is of the uses that this test can reach). The P3 (injected-only, not a regression, recorded): a 503 whose JSON body is `null` makes `body.error` throw in `useCameraStream.ts` after the stop has reset the store, so the stopped camera shows no text; the base reads `body.error` in the same way, and every 503 answer of the vessel carries an object with a string `error` (`src/probos/routers/perception.py`, lines 149, 161 and 179 to 180).
- **Code, round 2** (a delta review by the same reviewer; nothing was run): **READY, no finding, `Size findings` 0.** All five properties held: the repair is exactly the one deleted property (a byte comparison of the two emitted test files: 292 CRLF lines each); the test's import closure (65 local modules, 72 with the configured global setup) has one importer of `@react-three/fiber`, `MeetingView.tsx:11`, importing `{ Canvas, useThree }`, both of which the mock still provides, with no namespace import, no dynamic import with a variable path and no reference to `useFrame` among the forms searched; the mock's shape and its ownership by this one test file (Vitest 4.1.12 keys its mocks by test file); the comments and the contract text (the contract delta is 3 insertions and 3 deletions: the mock property, `Revised by` and `Status`); and the scope (the five paths, the four production hashes unchanged).
- **The page probe** (lab files outside the repository, not committed) was not given a review of its own: the orchestrator type-checked it as above and read each row's record against the contract's result table; the staged diff of the code review did not include it.
- **Follow-ups** (by reading, to be filed on #2034 after the merge, after a search for duplicates): the three rows of the contract's section 9 (the screen share's errors show only in Settings and a 503's shows nowhere; a camera that ends by itself still reads CAMERA LIVE; a Video call whose call-state write failed still starts the camera and has no call view while the thread stays inactive) and the code review's P3 (a 503 whose body is JSON `null`).
