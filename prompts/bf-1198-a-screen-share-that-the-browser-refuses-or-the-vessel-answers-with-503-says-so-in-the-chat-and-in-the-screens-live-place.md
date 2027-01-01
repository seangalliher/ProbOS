# BF-1198 -- a screen share that the browser refuses or the vessel answers with 503 says so in the chat and in the screen's live place

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31
**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2026-12-31: after round 1 of the contract review (the screen error bar after the live camera's bar, the browser row's one init script, the hearing read's deadline, the fixture of an accepted frame) and one sentence of section 6 after round 2. The mutation rows and the other blocks are as the Architect first wrote them.

**Status:** revision 2, after round 2 of the contract review
**Issue:** #2034 (F469). It stays open.
**Depends on:** BF-1178 and BF-1191 (the camera's places and their test file; merged). It shares no production or test file with BF-1197 or BF-1199. All three also add entries to `DECISIONS.md` and `PROGRESS.md`.
**Tests:** 10 new runs in 1 new file. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `ccd6c480ce87a08eb5af35b8899edb3e0600ace6` (read at `2b7e10904bf9c6c1d80829170bee868d0783cbca`). The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The screen store's `error` shows outside Settings, and the text of a 503 survives the stop that goes with it. UI only.

**Short names:** **US** `ui/src/hooks/useScreenStream.ts`; **SS** `ui/src/store/useScreenStore.ts`; **CI** `ui/src/components/perception/CameraLiveIndicator.tsx`; **HS** `ui/src/components/perception/HearingStatus.tsx`; **PC** `ui/src/components/profile/ProfileChatTab.tsx`; **PL** `ui/src/components/settings/sections/PerceptionLivePanel.tsx`; **RP** `src/probos/routers/perception.py`; **TA** `ui/src/components/perception/__tests__/screenErrors.bf1198.test.tsx` (new); **TC** `ui/src/components/perception/__tests__/cameraErrors.bf1178.test.tsx`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| US-1, CI-1 to CI-8, HS-1 to HS-3, PC-1 to PC-4, TA-1 | 10 | 10 fail | 1 to 22 | 629 files, 7,795 passed |

## 1. Problem

**The writers of `error`**

| Path | Text | What follows | What the Captain sees on the base |
|---|---|---|---|
| the browser refuses, or he dismisses its picker (US:204-207) | `getDisplayMedia failed: ...` | no share starts. The chat sets its mode back to `once` (PC:939-944) and makes no stop (PC:949) | a line in Settings, Perception, and nothing elsewhere |
| the vessel answers a frame with 503 (US:146-154) | `screen disabled by server: ...` | the stop, whose `reset` clears the text at once (US:246-249, SS:32) | nothing anywhere. SCREEN LIVE and the chat's LIVE go |

**The one reader** is PL:69, 755-767. CI reads only `active` (CI:72).

**When a 503 comes** (by reading): perception is off (RP:147-149), the screen source is off (RP:163-166), attachments are off or their store is full (`src/probos/routers/chat.py:1150-1151, 1232-1239`, passed on at RP:201-206). Each body is an object whose `error` is text.

**Reach.** Ordinary: a live share started from the chat, while Settings is not on screen. Not measured in a browser.

## 2. Solution

### Rules

1. **The text outlives its own stop.** The 503 branch stops first and sets the text afterwards, in the same turn. This is BF-1178's order.
2. **The live place shows it.** A bar stands where SCREEN LIVE stands, in the corner or in the strip of Compact and Mobile, with the text and DISMISS. In a strip it comes after the camera's bar, so a live camera keeps its place. It is the camera's bar: one local function draws both. A live share has no error, because its start clears the text and the 503 sets one only after the stop. So SCREEN LIVE needs no place for it.
3. **The chat shows it** in full, on a line of its own under the composer's row, which holds the screen control. The control is described by it.
4. **Settings** keeps its line, which now also shows a 503's text.
5. **Screen readers.** The bar's text is the one `role="alert"` of a screen error. The chat's line has no role. No spoken announcement is promised, as for the camera (BF-1178, Limits).
6. **The hearing block** steps clear of the bar as it does of SCREEN LIVE.
7. **With no error** every place draws what it draws today.

### What becomes of the text

| Event | The text |
|---|---|
| a new live start, from the chat or from Settings (US:196) | goes at once. A new refusal sets it again |
| DISMISS | goes, in Settings too |
| a stop that the page makes: REVOKE (CI:499), STOP in Settings (PL:693), the menu's "Capture once" (PC:2789-2791), leaving a chat that is sharing (PC:949-951) | goes. A stop leaves no text of its own |
| the browser reports the end of the share (`ended`, US:219-221) | a stop like the others: no text |
| he leaves the chat, or opens another one, after the failure | stays. No share runs, so the chat makes no stop |
| a plain press of the control (one picture, PC:3096) | stays |

**The chat's mode** goes back to `once` after a refusal and after a 503, as today (PC:943-944, 966-970). To try again he opens the control's menu and chooses "Live screen share".

### Limits

- The texts keep their technical words. A picker that he dismisses himself is expected to read as a refusal: the page gets one kind of error for both (section 14).
- There is one share and one field for the page. So the line shows in every chat that is open, also for a share that was started in Settings.
- A plain press that takes one picture has its own message above the composer (PC:2769) and leaves this text.
- A chat that was left while sharing keeps `live` stored and asks again when it is opened (PC:774, 930-946). If the browser refuses then, the text shows although he pressed nothing. It happens once, because the mode is then `once`.
- After DISMISS the focus falls to the page, as after REVOKE (by reading).
- The line makes the composer taller. A crew member's avatar window that is already placed does not move for it (`CrewAvatarPopout.tsx:160`, by reading).
- The bar has no control to move it to another corner.
- An error is not kept over a reload.

### Rejected

- **A second field, or a `reset` that keeps `error`.** Rejected in BF-1178 for the same reasons.
- **The text inside the control's own box.** The composer is one wrapping row, and the box would push the message field aside.
- **The red line above the composer** (`attachError`). It belongs to one chat's draft, and a send replaces it.
- **The text only in the chat that asked.** The store does not know who asked, and the bar shows on every view anyway.
- **A second copy of the camera's bar.** About 30 lines for one other text, place and handler.
- **New wording.** Settings shows the same field, and a test pins its beginning (`useScreenStream.test.ts:127`).

## 3. The change

Apply in this order. Each SEARCH occurs once.

**US-1.** In `ui/src/hooks/useScreenStream.ts`:

```
<<<<<<< SEARCH
      useScreenStore.getState().setError(
        `screen disabled by server: ${body.error ?? 'unknown'}`,
      );
      await stopScreenStream();
      return;
=======
      // BF-1198 (#2034 F469): the stop first, because its reset clears `error`. A stop has done all its work when the call returns,
      // so nothing comes between it and the text. A body that is `null` gives 'unknown'; a throw here would leave no text.
      void stopScreenStream().catch(() => undefined);
      useScreenStore.getState().setError(`screen disabled by server: ${body?.error ?? 'unknown'}`);
      return;
>>>>>>> REPLACE
```

**CI-1.** In `ui/src/components/perception/CameraLiveIndicator.tsx`:

```
<<<<<<< SEARCH
 * and disappears entirely when nothing is live and the camera store holds no error (BF-1178) — never decorative clutter.
=======
 * and disappears entirely when nothing is live and neither store holds an error (BF-1178, BF-1198) — never decorative clutter.
>>>>>>> REPLACE
```

**CI-2.** In the same file:

```
<<<<<<< SEARCH
 * the same place, with DISMISS.
 *
=======
 * the same place, with DISMISS. BF-1198: the screen store's `error` shows in such a bar in the screen's place. A live share has
 * none: its start clears the text, and a 503 sets one only after the stop.
 *
>>>>>>> REPLACE
```

**CI-3.** In the same file:

```
<<<<<<< SEARCH
import type { CSSProperties } from 'react';
=======
import type { CSSProperties, RefObject } from 'react';
>>>>>>> REPLACE
```

**CI-4.** In the same file:

```
<<<<<<< SEARCH
  const screenActive = useScreenStore((s) => s.active);
=======
  const screenActive = useScreenStore((s) => s.active);
  const screenError = useScreenStore((s) => s.error);
  const setScreenError = useScreenStore((s) => s.setError);
>>>>>>> REPLACE
```

**CI-5.** In the same file:

```
<<<<<<< SEARCH
  if (!active && !screenActive && cameraError === null) return null;
=======
  if (!active && !screenActive && cameraError === null && screenError === null) return null;
>>>>>>> REPLACE
```

**CI-6.** In the same file:

```
<<<<<<< SEARCH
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
=======
  // BF-1178: in a corner the text is one line, so that the bar fits the 36 px step of the stack; the title holds all of it. In a
  // strip it wraps. The call's camera button and the chat's composer (BF-1198) show the same texts without a role.
  const errorStyle: CSSProperties = flow
    ? { fontSize: 10, color: '#e0a0a0', minWidth: 0, overflowWrap: 'anywhere' }
    : { fontSize: 10, color: '#e0a0a0', maxWidth: 'min(460px, 45vw)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' };
  const errorText = (text: string) => (
    <span role="alert" title={text} style={errorStyle}>{text}</span>
  );
  // The bar of an error, where the live bar of the same source stands: the camera's (BF-1178) or the screen's (BF-1198).
  const errorBar = (text: string, ref: RefObject<HTMLDivElement | null>, testId: string, at: CSSProperties, dismiss: () => void) => (
      <div
        ref={ref} data-testid={testId}
        style={{
          ...place(at),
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
        {errorText(text)}
        <button
          onClick={dismiss} style={{ ...target,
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
  );
  const bars = (
    <>
    {!active && cameraError !== null && errorBar(cameraError, cameraRef, 'camera-error-bar', cornerStyle, () => setError(null))}
    {active && (
>>>>>>> REPLACE
```

**CI-7.** In the same file:

```
<<<<<<< SEARCH
      {errorText}{/* BF-1178 */}
=======
      {cameraError !== null && errorText(cameraError)}{/* BF-1178 */}
>>>>>>> REPLACE
```

**CI-8.** In the same file:

```
<<<<<<< SEARCH
    {/* AD-733-2: SCREEN LIVE indicator. Renders independently of the camera
=======
    {/* BF-1198: after the live camera's bar, so that in a strip the camera keeps its place. */}
    {screenError !== null && errorBar(screenError, screenRef, 'screen-error-bar', screenCornerStyle, () => setScreenError(null))}
    {/* AD-733-2: SCREEN LIVE indicator. Renders independently of the camera
>>>>>>> REPLACE
```

**HS-1.** In `ui/src/components/perception/HearingStatus.tsx`:

```
<<<<<<< SEARCH
 *  camera is live (CameraLiveIndicator.tsx, `screenCornerStyle`). This block clears both: two steps when a screen
 *  is live, one when only the camera's bar is shown (a live camera or, since BF-1178, a camera error), none otherwise.
 *  In both top corners the camera indicators themselves start one step down, below the navigation band and the BRIDGE
 *  toggle (S3c-D11, F32), so the block steps one further. */
function stackOffset(corner: IndicatorCorner, cameraShown: boolean, screenActive: boolean): number {
  const slots = screenActive ? 2 : cameraShown ? 1 : 0;
=======
 *  camera is live (CameraLiveIndicator.tsx, `screenCornerStyle`). This block clears both: two steps when the screen's
 *  bar is shown (a live screen or, since BF-1198, a screen error), one when only the camera's is (a live camera or,
 *  since BF-1178, a camera error), none otherwise. In both top corners the camera indicators themselves start one step
 *  down, below the navigation band and the BRIDGE toggle (S3c-D11, F32), so the block steps one further. */
function stackOffset(corner: IndicatorCorner, cameraShown: boolean, screenShown: boolean): number {
  const slots = screenShown ? 2 : cameraShown ? 1 : 0;
>>>>>>> REPLACE
```

**HS-2.** In the same file:

```
<<<<<<< SEARCH
  const screenActive = useScreenStore((s) => s.active);
=======
  const screenShown = useScreenStore((s) => s.active || s.error !== null);
>>>>>>> REPLACE
```

**HS-3.** In the same file:

```
<<<<<<< SEARCH
        ...cornerPlacement(corner, stackOffset(corner, cameraShown, screenActive)),
=======
        ...cornerPlacement(corner, stackOffset(corner, cameraShown, screenShown)),
>>>>>>> REPLACE
```

**PC-1.** In `ui/src/components/profile/ProfileChatTab.tsx`:

```
<<<<<<< SEARCH
import { useState, useRef, useEffect, useCallback, useSyncExternalStore, type Ref, type RefObject } from 'react';
=======
import { useState, useRef, useEffect, useCallback, useId, useSyncExternalStore, type Ref, type RefObject } from 'react';
>>>>>>> REPLACE
```

**PC-2.** In the same file:

```
<<<<<<< SEARCH
  const screenActive = useScreenStore((s) => s.active);
=======
  const screenActive = useScreenStore((s) => s.active);
  const screenError = useScreenStore((s) => s.error);
  const screenErrorId = useId();
>>>>>>> REPLACE
```

**PC-3.** In the same file:

```
<<<<<<< SEARCH
            aria-pressed={screenMode === 'live' && screenActive}
=======
            aria-pressed={screenMode === 'live' && screenActive}
            aria-describedby={screenError === null ? undefined : screenErrorId}
>>>>>>> REPLACE
```

**PC-4.** In the same file:

```
<<<<<<< SEARCH
          {sending ? '...' : 'Send'}
        </button>
      </div>
=======
          {sending ? '...' : 'Send'}
        </button>
        {/* BF-1198 (#2034 F469): why no live share runs, on a line of its own under the row. The indicator carries it as the alert;
            here it describes the screen control. */}
        {screenError !== null && (
          <span
            id={screenErrorId} data-testid="profile-chat-screen-error"
            style={{ flexBasis: '100%', minWidth: 0, color: '#e07060', fontSize: 11, lineHeight: '14px', overflowWrap: 'anywhere' }}
          >
            {screenError}
          </span>
        )}
      </div>
>>>>>>> REPLACE
```

## 4. Tests

**TA-1.** New file `ui/src/components/perception/__tests__/screenErrors.bf1198.test.tsx`. It is new because `ProfileChatTab.screenShare.test.tsx` replaces the hook for its whole file and answers any request, so no case there can cross from the hook to the chat. The two hook tests draw nothing.

```tsx
/** BF-1198 (#2034 F469): an error of the live screen share shows at the chat's screen control and in the screen's live place, and the
 * text of a 503 outlives the stop. The hook, the stores, the chat, the indicator and the hearing block are real. The browser's picker,
 * the encoder, the routes and the audio modules below are replaced. `uninstallRoutes` fails a case that asked for an unlisted request. */
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { fixtures, installRoutes, uninstallRoutes, type InstalledRoutes } from '../../../__tests__/helpers/ad1378Routes';
import { _testReset, startScreenStream, stopScreenStream } from '../../../hooks/useScreenStream';
import { useCameraStore, type IndicatorCorner } from '../../../store/useCameraStore';
import { resetHearingStoreForTests } from '../../../store/useHearingStore';
import { useScreenStore } from '../../../store/useScreenStore';
import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';
import { ProfileChatTab } from '../../profile/ProfileChatTab';
import { getInsets } from '../../ui/indicatorInset';
import CameraLiveIndicator from '../CameraLiveIndicator';
import HearingStatus from '../HearingStatus';

vi.mock('../../../audio/voice', () => ({ flushSpeechQueue: () => undefined, onSpeechEvent: () => () => {} }));
vi.mock('../../../audio/speechInput', () => ({ isSpeechRecognitionSupported: () => false }));
vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: () => () => {} }));

const AGENT = 'bf1198-crew';
const FRAME = 'POST /api/perception/camera/frame';
const ACCEPTED = { status: 200 };

type Failure = 'refused' | 'disabled';
const TEXT: Record<Failure, string> = {
  refused: 'getDisplayMedia failed: NotAllowedError: Permission denied',
  disabled: 'screen disabled by server: screen_disabled',
};

interface FakeTrack { readyState: 'live' | 'ended'; stop: () => void }
/** The track of every share that was granted, in order. */
let tracks: FakeTrack[] = [];
const shares = (): string[] => tracks.map((track) => track.readyState);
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
const frames = (): number => installed().callsTo(FRAME).length;
const live = (): boolean => useScreenStore.getState().active;
const control = (): HTMLElement => screen.getByRole('button', { name: 'share screen' });

function reset(): void {
  localStorage.clear();
  resetHearingStoreForTests();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useCameraStore.setState(useCameraStore.getInitialState(), true);
  useScreenStore.setState(useScreenStore.getInitialState(), true);
}

async function pass(ms = 0): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

/** A chat without a thread, and the indicator beside it, as in the three shells. The chat makes four reads when it opens. */
async function showChat(): Promise<void> {
  installed().route('GET /api/voice/health', { body: { primary_stt: 'browser', engine: 'browser', backend_available: true, healthy: true } });
  installed().route('GET /api/config', { body: { config: {}, section_count: 0, sections: [] } });
  installed().route(`GET /api/agent/${AGENT}/chat/history`, { body: { memories: [] } });
  installed().route(`GET /api/agent/${AGENT}/profile`, { body: { voiceProfile: null } });
  render(<><ProfileChatTab agentId={AGENT} /><CameraLiveIndicator /></>);
  await pass();
  expectGone();
}

/** The chat's way to a live share: the control's menu, then "Live screen share". */
async function shareLive(): Promise<void> {
  fireEvent.contextMenu(control());
  fireEvent.click(screen.getByTestId('profile-chat-screen-share-live'));
  await pass();
}

/** Starts a live share in the chat and lets it fail. The premises come first: the text was set, and nothing runs. */
async function fail(how: Failure): Promise<void> {
  if (how === 'refused') {
    ask = refuse;
    await shareLive();
    expect(frames(), 'premise: a refused share sends nothing').toBe(0);
  } else {
    installed().route(FRAME, { status: 503, body: { error: 'screen_disabled' } });
    await shareLive();
    expect(live(), 'premise: the share is live').toBe(true);
    await pass(1000);
    expect(frames(), 'premise: one frame was sent').toBe(1);
    expect(shares(), 'premise: the share was released').toEqual(['ended']);
  }
  expect(opened, 'premise: the picker was asked for once').toBe(1);
  expect(said, 'premise: the text was set').toContain(TEXT[how]);
  expect(live(), 'premise: no share is live').toBe(false);
}

/** The one alert is the indicator's; the chat shows the same text, and the control is described by it. */
function expectShown(text: string): void {
  const alert = screen.getByRole('alert');
  expect(alert.textContent).toBe(text);
  expect(alert.title).toBe(text);
  expect(screen.getByTestId('screen-error-bar')).toContainElement(alert);
  expect(screen.getByTestId('profile-chat-screen-error').textContent).toBe(text);
  expect(screen.getByTestId('profile-chat-screen-error').style.flexBasis).toBe('100%');
  expect(control()).toHaveAccessibleDescription(text);
}

function expectGone(): void {
  expect(screen.queryByRole('alert')).toBeNull();
  expect(screen.queryByTestId('screen-error-bar')).toBeNull();
  expect(screen.queryByTestId('profile-chat-screen-error')).toBeNull();
  expect(control()).not.toHaveAttribute('aria-describedby');
}

beforeEach(() => {
  vi.useFakeTimers();
  reset();
  ask = grant;
  opened = 0;
  said = [];
  tracks = [];
  unsubscribe = useScreenStore.subscribe((state) => { said.push(state.error); });
  Object.defineProperty(navigator, 'mediaDevices', {
    configurable: true, value: { getDisplayMedia: () => { opened += 1; return ask(); } },
  });
  vi.spyOn(HTMLMediaElement.prototype, 'play').mockResolvedValue(undefined);
  vi.spyOn(HTMLVideoElement.prototype, 'videoWidth', 'get').mockReturnValue(1280);
  vi.spyOn(HTMLVideoElement.prototype, 'videoHeight', 'get').mockReturnValue(720);
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({ drawImage: () => undefined } as never);
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done) => { done(new Blob(['frame'], { type: 'image/jpeg' })); });
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible');
  routes = installRoutes({ [FRAME]: ACCEPTED });
});

afterEach(() => {
  cleanup();
  _testReset(); // ends the capture loop, and cancels a start that still waits on the picker
  unsubscribe();
  vi.useRealTimers();
  vi.restoreAllMocks();
  Reflect.deleteProperty(navigator, 'mediaDevices');
  reset();
  const last = routes;
  routes = undefined;
  uninstallRoutes(last);
});

describe('BF-1198: an error of a live share that the chat started', () => {
  it.each(['refused', 'disabled'] as const)('R-1 [%s] shows at the control and in the live place, and stays', async (how) => {
    await showChat();
    await fail(how);
    expectShown(TEXT[how]);
    expect(screen.queryByTestId('screen-live-indicator')).toBeNull();
    expect(control()).toHaveAttribute('aria-pressed', 'false');
    expect(localStorage.getItem(`hxi_chat_screen_mode_${AGENT}`)).toBe('once');

    const before = frames();
    await pass(3000);
    expectShown(TEXT[how]);
    expect(frames()).toBe(before);
    expect(opened).toBe(1);
  });

  it.each(['refused', 'disabled'] as const)('R-2 [%s] goes when he shares again, and stays away once the share runs', async (how) => {
    await showChat();
    await fail(how);
    expectShown(TEXT[how]);

    let allow: () => void = () => {};
    const held = new Promise<void>((resolve) => { allow = () => { resolve(); }; });
    ask = () => held.then(grant);
    installed().route(FRAME, ACCEPTED);
    try {
      await shareLive();
      expect(opened, 'premise: the picker was asked for again').toBe(2);
      expect(live(), 'premise: the browser has not answered').toBe(false);
      expectGone();

      allow();
      await pass(1000);
      expect(useScreenStore.getState().framesSent, 'premise: a frame was accepted').toBe(1);
      expect(screen.getByTestId('screen-live-indicator')).toBeInTheDocument();
      expectGone();
    } finally {
      allow(); // a case that failed before the answer leaves no picker open; after the answer this does nothing
      await pass();
    }
  });

  it.each<[string, () => Promise<void>]>([
    ['DISMISS', async () => { fireEvent.click(screen.getByRole('button', { name: 'DISMISS' })); }],
    ['a stop that the page makes', async () => { await act(async () => { await stopScreenStream(); }); }],
  ])('R-3 [%s] clears it in both places', async (_way, clear) => {
    await showChat();
    await fail('disabled');
    expectShown(TEXT.disabled);

    await clear();
    expectGone();
    expect(opened).toBe(1);
  });

  it('N-1 a 503 whose body is null stops the share and says so too', async () => {
    installed().route(FRAME, { status: 503, body: null });
    await showChat();
    await shareLive();
    expect(live(), 'premise: the share is live').toBe(true);
    await pass(1000);
    expect(frames(), 'premise: one frame was sent').toBe(1);

    expect(live()).toBe(false);
    expect(shares()).toEqual(['ended']);
    expectShown('screen disabled by server: unknown');
  });
});

describe('BF-1198: the place of the error bar', () => {
  it('F-1 in a strip it is not fixed and the text wraps; on Mobile DISMISS has a minimum size', async () => {
    ask = refuse;
    render(<CameraLiveIndicator placement="flow" touch />);
    await act(async () => { await startScreenStream({ fps: 1 }); });
    expect(said, 'premise: the text was set').toContain(TEXT.refused);

    const strip = within(screen.getByTestId('camera-strip'));
    expect(strip.getByRole('alert').textContent).toBe(TEXT.refused);
    expect(strip.getByRole('alert').style.whiteSpace).toBe('');
    expect(strip.getByTestId('screen-error-bar').style.position).toBe('');
    const { minWidth, minHeight } = strip.getByRole('button', { name: 'DISMISS' }).style;
    expect([minWidth, minHeight]).toEqual(['24px', '24px']);

    // A live camera keeps its place: the screen's bar comes after it, where SCREEN LIVE stands.
    const order = (): Array<string | null> => (
      Array.from(screen.getByTestId('camera-strip').children, (bar) => bar.getAttribute('data-testid'))
    );
    act(() => { useCameraStore.setState({ active: true }); });
    expect(order()).toEqual(['camera-live-indicator', 'screen-error-bar']);
    act(() => { useScreenStore.setState({ active: true, error: null }); });
    expect(order()).toEqual(['camera-live-indicator', 'screen-live-indicator']);
  });

  it.each<[IndicatorCorner, 'top' | 'bottom', string, string, string]>([
    ['tr', 'top', '44px', '80px', '116px'],
    ['bl', 'bottom', '8px', '44px', '80px'],
  ])('G-1 [%s] it takes the screen\'s step, beside a camera error too, and the hearing block steps clear', async (corner, edge, first, second, third) => {
    installed().route('GET /api/hearing/state', { body: fixtures.hearingState });
    useCameraStore.setState({ indicatorCorner: corner });
    render(<><CameraLiveIndicator /><HearingStatus /></>);
    await pass();
    const hearing = screen.getByTestId('hearing-status');
    expect(hearing.style[edge], 'premise: the block stands at the first step').toBe(first);
    expect(getInsets().camera, 'premise: neither source is shown').toBeUndefined();

    ask = refuse;
    await act(async () => { await startScreenStream({ fps: 1 }); });
    expect(said, 'premise: the text was set').toContain(TEXT.refused);
    const bar = screen.getByTestId('screen-error-bar');
    expect(bar.style.position).toBe('fixed');
    expect(bar.style[edge]).toBe(second);
    expect(screen.getByRole('alert').style.whiteSpace).toBe('nowrap');
    expect(hearing.style[edge]).toBe(third);
    expect(getInsets().camera?.edge).toBe(edge);

    act(() => { useCameraStore.setState({ error: 'getUserMedia failed: NotFoundError: no camera' }); });
    expect(screen.getByTestId('camera-error-bar').style[edge]).toBe(first);
    expect(bar.style[edge]).toBe(second);
    expect(hearing.style[edge]).toBe(third);

    fireEvent.click(within(bar).getByRole('button', { name: 'DISMISS' }));
    expect(screen.queryByTestId('screen-error-bar')).toBeNull();
    expect(screen.getByTestId('camera-error-bar').style[edge]).toBe(first);
    expect(hearing.style[edge]).toBe(second);
  });
});
```

| Case | On the base: the first failing assertion |
|---|---|
| R-1, R-2, R-3 (6 runs) | the first `expectShown`: no element with the role `alert` |
| N-1 | `live()` after the frame: the share is still live, because the read of `body.error` throws before the text and the stop |
| F-1 | no `camera-strip` |
| G-1 (2 runs) | no `screen-error-bar` |

- **Requests.** The frame is listed for every case, the chat's four reads only by `showChat`, and the hearing read only by G-1. Any other request fails the case, also one whose failure the page catches.
- **Timers of the code under test** (by reading).
  - The capture interval is 1 s here (US:241). TA's `afterEach` ends it through `_testReset`, also after a failed assertion.
  - The 10 s limit of an upload (US:142) is cleared when the answer comes, and every frame is answered at once.
  - The 10 s deadline of the hearing read (`useHearingStore.ts:120`) starts in G-1 only, once in each run: the hearing block mounts `useHearingLifecycle` (HS:167), whose effect loads the store (`useHearingLifecycle.ts:19`). G-1's route answers at once, and the `finally` (`useHearingStore.ts:124`) clears the timer before the store takes the answer. The block is drawn only after that, so G-1's first premise shows that the timer is gone.
  - A chat that opens without a thread starts none (BF-1194's list of the chat's timers).
- **R-2** holds the picker's answer and settles it in the `finally`.
- **`said`** records each value of `error`. So the 503 runs show on the base that the text was set and then lost.
- **Already covered:** a refused start sets the text and a share is not live then (`useScreenStream.test.ts:123-128`); a 503 releases the share and leaves no timer (`useScreenStream.bf973.test.ts:381-390`); the end that the browser reports stops the share (`useScreenStream.test.ts:84-105`). All three stay green.

## 5. Enumeration

**Mounts.** The indicator: `App.tsx:156`, `CompactApp.tsx:231`, `MobileShell.tsx:244`. The chat: `AgentProfilePanel.tsx:879`, `CompactApp.tsx:260`, `MobileShell.tsx:268`. So each shell that has the chat's control also has the indicator with DISMISS.

**Starts and stops of the live share** in the production files: PC:936, 951, 2790; PL:693, 695; CI:499; US:152, 220.

**Tests that set the screen store's `error`:** they set `null`, or restore the initial state. None draws the indicator, the hearing block or the chat with a screen error, so none changes its result.

**Source-text tests.** `whisperStt.test.ts:169-170` reads CI and wants `perception-stt-badge` and `'#f0b060'`; both stay. Seven tests import PC as text, and `singleEntry.guard.ad1308.test.ts:9` globs it. None of the patterns in the seven names a changed line.

**Browser specs** (`ui/e2e`): no spec presses the chat's screen control or reads a screen error. `ad1308s3c-layout.spec.ts:333-334` sets the store to active with no error. None is run for this change.

## 6. Mutation table

22 rows. Each `old` is a part of one line and occurs once in its final file. "(none)" removes it. R-, N-, F- and G- are cases of TA; C-, K- and S- are cases of TC. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | US | `void stopScreenStream().catch(() => undefined);` | (none) | R-1 [disabled] |
| 2 | US | ``?? 'unknown'}`);`` | ``?? 'unknown'}`); useScreenStore.getState().reset();`` | R-1 [disabled], R-3 |
| 3 | US | `body?.error` | `body.error` | N-1 |
| 4 | US | `useScreenStore.getState().setError(null);` | (none) | R-2 |
| 5 | SS | `sessionId: null, error: null, framesSent: 0 })` | `sessionId: null, framesSent: 0 })` | R-3 [a stop that the page makes] |
| 6 | CI | `useScreenStore((s) => s.error)` | `useScreenStore(() => null as unknown as string)` | R-1 |
| 7 | CI | ` && screenError === null) return null;` | `) return null;` | R-1 |
| 8 | CI | `'screen-error-bar', screenCornerStyle` | `'screen-error-bar', cornerStyle` | G-1 |
| 9 | CI | `errorBar(screenError, screenRef,` | `errorBar(screenError, { current: null },` | G-1 |
| 10 | CI | `() => setScreenError(null)` | `() => setError(null)` | R-3 [DISMISS], G-1 |
| 11 | CI | `role="alert" title={text}` | `title={text}` | R-1 |
| 12 | CI | `title={text} style={errorStyle}` | `style={errorStyle}` | R-1 |
| 13 | CI | `{!active && cameraError !== null && errorBar(` | `{cameraError !== null && errorBar(` | C-4 |
| 14 | CI | `{cameraError !== null && errorText(cameraError)}` | (none) | C-4 |
| 15 | CI | `'camera-error-bar', cornerStyle` | `'camera-error-bar', screenCornerStyle` | K-1 |
| 16 | CI | `...place(at),` | (none) | G-1, K-1 |
| 17 | CI | `onClick={dismiss} style={{ ...target,` | `onClick={dismiss} style={{` | F-1, S-1 |
| 18 | HS | `stackOffset(corner, cameraShown, screenShown)` | `stackOffset(corner, cameraShown, useScreenStore.getState().active)` | G-1 |
| 19 | PC | `useScreenStore((s) => s.error)` | `useScreenStore(() => null as unknown as string)` | R-1 |
| 20 | PC | `aria-describedby={screenError === null ? undefined : screenErrorId}` | (none) | R-1 |
| 21 | PC | `id={screenErrorId} data-testid="profile-chat-screen-error"` | `role="alert" id={screenErrorId} data-testid="profile-chat-screen-error"` | R-1 |
| 22 | PC | `flexBasis: '100%', minWidth: 0` | `minWidth: 0` | R-1 |

- **Row 2** puts back what the base's order did.
- **Row 5** changes SS, which this change does not touch. It is the stop that keeps the text.
- **Row 18** takes the error out of the step. Its `new` avoids the two bars of HS-2, which a cell cannot hold.
- No row removes only `.catch(() => undefined)` of US-1: no case makes the stop fail, so that mutant would survive.
- No row moves the screen's bar before the live camera's by moving its source line: that takes a deletion and an insertion, two edits, and a row holds one. The orchestrator checks it once by hand in the scratch tree. With the `screenError` line of CI-8 moved to just before `{active && (`, F-1 is expected to fail at its first `order()` assertion.

The campaign runs once, on the reviewed tree. Its baseline is TA and TC (24 runs), and every row runs both. Record the base tree and the sha256 of US, SS, CI, HS, PC, TA and TC.

## 7. Milestones

One Builder delegation, about 12 tool calls; stop and report at 22. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in US, SS, CI, HS, PC, PL or TC since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the sha256 of US, CI, HS, PC and TA, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Runs the page of section 12 on the base.**
4. **Measures the base counts** of Run B, and the whole suite's base after batch 10.

| Run | Files |
|---|---|
| A (2) | TA and TC |
| B (36) | the 28 files other than TA and TC of `rg -l 'useScreenStore\|screenShare\|screen-share\|share screen\|CameraLiveIndicator\|HearingStatus' ui/src -g '*.test.ts' -g '*.test.tsx'` (29 on the base, with TC), and the eight tests that read PC as text: `ProfileChatTab.a2ui`, `.ad1062`, `.ad1075`, `.audioControl`, `.threadTranscript`, `.voicewave`, `voice.balancedEnd`, `singleEntry.guard.ad1308` |

`\|` stands for the bar. Each run is guarded: one worker, the lane's memory cap and time limit. The counts of Run B are the orchestrator's measurement on the base.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. TA is expected to read 0. More than 0 there, or a rise in TC or in a file of Run B, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1 on the base; Run A | TA 10 run, 10 fail, each where section 4 says, no hang; TC 14 passed |
| M2 | the other blocks; Runs A and B | A 24 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page on the candidate | exit 0; section 12's counts; 22 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- SS with its `reset`, the start, the capture loop, its limits and its pause after a 429, and every request the hook sends.
- The chat's mode and its key, the control's menu, the one-picture share and its message.
- The camera's texts, places and bars. CI-6 and CI-7 draw them through the shared function, and TC's 14 runs guard that.
- PL, the call view, the three shells and the vessel.
- The call start (PC:1545-1573, F471). It starts the camera and no screen share.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F469 on #2034.

**Amendment to F472** (a 503 whose JSON body is `null`): its screen half is repaired here, because the new order would otherwise leave a stopped share with no text. The camera's half (`useCameraStream.ts`) stays, and so does the row.

**New row for #2034,** after a duplicate search (`attachment_store_full`, `store_full`; no hit in the lane's dump `dump-2034-b9final.txt`):

- **A full attachment store ends a live share although the vessel asks for a pause** (P4, ordinary reach when the vessel's disk is full; pre-existing; by reading; size: small). The vessel answers 503 with `Retry-After: 30` and drops the frame (`src/probos/routers/chat.py:1212-1239`). US:146 and the camera's hook treat every 503 as "disabled" and stop. After this change the page names the reason.

**For the main lane (vessel):** nothing.

**Considered, deferred:** plain words for the texts; a text when a shared window goes away (the page cannot tell it from "Stop sharing"); a stream test in the handler of `ended` (US:219-221; injected-only); a chat with `live` stored that asks for a share when it is opened (Limits).

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. After a 503 the share is released, the loop has ended, and `error` holds the 503's text, also when the body is `null`. No start can come between the stop and the text.
2. Every new start and every stop but the 503's own clears the text.
3. A live share never has an `error`, so the error bar and SCREEN LIVE are never drawn together.
4. There is one `role="alert"` for a screen error in each shell, and the chat's line has none.
5. With both errors `null`, the indicator, the hearing block and the composer draw what they drew on the base. With a camera error, the indicator draws what BF-1178 drew.
6. The camera's bar, the screen's bar and the hearing block take separate steps in all four corners. In a strip the screen's error bar comes after the camera's bar, live or not, where SCREEN LIVE stands.
7. TA lists every request, asserts each premise first, and leaves no timer and no open picker, also when a case fails.
8. TA compiles under `strict`, and each `old` of section 6 occurs once in its final file.
9. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1198, claimed on #2173 (`8264780183`). The Architect found no use in the commit messages of all refs, `prompts/`, `ui/src`, `ui/e2e`, `DECISIONS.md` or `PROGRESS.md` on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1198 -- an error of the live screen share shows in the chat and in the screen's live place (<date>, #2034 F469)
- **The rule.** The screen store's `error` shows in three places: Settings, a bar with DISMISS where SCREEN LIVE stands, and a line under the chat's composer row, which describes the screen control. The bar's text is the one `role="alert"` of a screen error; no spoken announcement is promised.
- **The order.** After a 503 the share stops first and its text is set afterwards. Every other stop still clears the text, and so does the next start. A 503 whose body is `null` gives a text too.
- **One bar for two sources.** The camera's error bar and the screen's are drawn by one function of the indicator, each in its own step of the corner stack. The hearing block steps clear of both.
- **What it does not cover.** The texts keep their technical words, and a picker that he dismisses is expected to read as a refusal. There is one share and one text for the page, so the line shows in every open chat. A chat that was left while sharing asks again when it is opened, so a text can show there without a press. A share that ends because the browser reports it leaves no text. After DISMISS the focus falls to the page (by reading).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1198 (<date>), #2034 -- a screen share that the browser refuses or the vessel answers with 503 says so in the chat.**`
  - It keeps the last bullet of the DECISIONS entry whole, and it says that the page run used stand-ins for the picker's two answers. Remaining: the row and the amendment of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a screen share that cannot run says so in the chat`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1198: an error of the live screen share shows in the chat and in the screen's live place (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1198 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - When the browser refused a live screen share, only Settings said so. When the vessel refused its pictures, nothing did.
  - Now the reason stands under the chat's composer and where SCREEN LIVE stands. It goes when he starts a live share again, when the page stops a share, or when he presses DISMISS.
  - What it does not do: the words are still technical, and the line shows in every open chat. A share that he ends with the browser's "Stop sharing" leaves no text.
  - No request body changes.
  - The browser measurement: this slot stays empty until the page has run. It then names the Chromium version, the window and the two stand-ins, and says what each tree showed.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite on the candidate: **629** files, **7,795** passed, 1 skipped with this change alone. If the measured base differs from 628 files and 7,785 passed, add 1 file and 10 passed to it.

**The page.** One row. The unit cases show the texts; jsdom has no layout, and the new layout is a full line inside a wrapping row. BF-1178's page already measured this bar in the strip and in the corner. Lab files outside the repository, in `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`, made from the four files of the lane's folder `bf1178-probe`: `e2e/bf1198-probe.spec.ts`, `e2e/_helpers.bf1198.ts`, `playwright.bf1198probe.config.ts` and `vite.bf1198probe.config.ts`, with the output folder `chromium-bf1198` and the project m390 only.

- **Port 5276,** from `PROBOS_BF1198_PORT` with that default, in both configurations. The lab's configurations name none above 5275. Check before every run that nothing listens on it.
- **Command,** in the lab's `ui`, through the lane's capped runner, with `PROBE_LABEL` ending in `base` or `cand`: `npx playwright test -c playwright.bf1198probe.config.ts --workers=1 --max-failures=0`.
- **The tree.** The lab's `src` equals the tree under test by hash before each run. The identity is US, CI, HS and PC. A `cand` label needs `screen-error-bar` in CI, and a `base` label needs it absent.
- **One init script.** Playwright does not define the order in which several init scripts run (`playwright-core/types/types.d.ts:8214-8217`), and the isolation's own script refuses `getDisplayMedia` (`_helpers.bf1178.ts:192`). So the page gets one script: the isolation's callback in the lab's copy `e2e/_helpers.bf1198.ts`, with the two additions below as its last statements before `installed = true`. They stand in the callback's own text, because Playwright sends its source to the page and a function of the spec would not reach it. The spec calls neither `addInitScript` nor `gotoApp`, which adds a script. Do not copy the two scripts of `bf1178-probe.spec.ts:568-607`, nor their comments' assumption that the registration order is the run order.
  1. `hxi_seen_intro` is set to `'true'` in a `try`. The callback has by then recorded the keys that the storage held.
  2. The stand-in replaces `navigator.mediaDevices.getDisplayMedia`. The same function is kept as `window.__probeDisplay`, and it counts its calls in `window.__probeCalls`, which starts at 0. While `window.__probeRefuse` is true (it starts false) it rejects with `new DOMException('Permission denied', 'NotAllowedError')`. Otherwise it answers with the `captureStream()` of a 640 x 360 canvas that is redrawn every 200 ms. The browser's own picker is not exercised.
- **The 503.** The frame stub answers `fixtureStatus(503, { error: 'screen_disabled' })` while the row asks for it. The row declares that one failed request, so its console echo is expected.
- **Records.** Each text, box and count is written to the row's JSON before anything is asserted on it.

**P-1** (m390), the steps:

1. In the open chat, record the boxes of the composer row and of its controls. Refuse. Right-click the screen control and choose "Live screen share". Read the page.
2. On the candidate, press DISMISS and read again.
3. Allow the share and let the frames answer 503. Choose "Live screen share" again. Wait until the store is not active, then 2.5 s more. Read the page.

**Premises, asserted first.** Before the first press: `navigator.mediaDevices.getDisplayMedia === window.__probeDisplay`, its count is 0, its refusal is off, and the storage held no key when the document started. Step 1: `getDisplayMedia` was called once, the store is not active and holds the refusal's text, and no frame reached the stub. Step 3: the share was live with the canvas's track, one frame was answered 503, and the store is then not active. After steps 1 and 3, the isolation's `blockedCapabilities` does not name `getDisplayMedia`: its own refusal was never reached.

| | Expected on the base | Expected on the candidate |
|---|---|---|
| step 1 | the text is nowhere on the page | the strip's alert holds the whole text. The same text stands in the composer, below every control of the row, between its left and right edges and inside the window. The message field is as wide as before, within 1 px, and the page does not scroll sideways |
| step 2 | not run | the text is nowhere, and the composer has its first height again, within 1 px |
| step 3 | the text is nowhere, and the store's `error` is `null` | as in step 1, with `screen disabled by server: screen_disabled`. No second frame came |

Recorded without a verdict: the number of lines of the text, and the height of the composer.

**The result table.** The first line that fits a run decides it. The base row runs before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a page error, a denied request, a label that does not fit the tree, or a failed premise | the page is wrong. Repair it and run the row again |
| 2 | on the base, the text shows | stop. The premise goes back to the Architect |
| 3 | on the candidate, a text, a box or a count differs from its column | stop. The finding goes to the Architect. A second run does not replace it |
| 4 | both trees read as their columns say | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel. In a crew member's chat, right-click the screen control, choose "Live screen share" and cancel the browser's picker. No picture is taken, so nothing is stored. The reason stands under the composer and in the screen's place. Press DISMISS and it goes.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 22 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. P-1 ends on line 4 of the result table, on both trees.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: BF-1178's order, places, bar and roles. Not adopted: BF-1191's text for a source that ends by itself, because the usual end of a share is his own "Stop sharing".

**External.** [Screen Capture](https://www.w3.org/TR/screen-capture/): `getDisplayMedia` rejects with `NotAllowedError` for a denial and with `InvalidStateError` when the page has no recent press. It does not treat a dismissed prompt separately, and a grant is never kept. So the page has no documented way to tell a dismissal from a refusal, and every start asks again.

**Blind spots that the row does not name**

- The hearing block would have covered the new bar (G-1).
- A 503 with a `null` body would have lost its text in the new order (N-1).
- A chat with `live` stored asks when it is opened, so a text can show without a press (Limits).
- A browser without `getDisplayMedia`, or a page without HTTPS, throws inside the same `try` (US:199-207). Its text now shows as well (by reading).

## 15. Verified Against Codebase (2026-12-31, tree `2b7e10904`)

| Claim | Line |
|---|---|
| a stop does all its work before its promise: no `await` in it | US:61-81, 246-249 |
| a start clears the text; a call while a share runs or a start is pending does not start | US:182-183, 196 |
| a refusal is written only if no stop came meanwhile | US:206 |
| `reset` clears `active`, `sessionId`, `error` and `framesSent` | SS:32 |
| the chat's start, its fall back to `once`, and its stop only while a share is live | PC:930-971 |
| the control, its menu, the composer's wrapping row and its last child | PC:3049-3058, 3092-3189, 3811-3828 |
| the transcript follows when its box gets shorter | PC:1686-1694 |
| the screen's step; the refs that the inset measures after every render | CI:141-147, 129; `indicatorInset.ts:112-144` |
| a strip is a wrapping flex row, and no file of `ui/src/components/perception` sets an `order` or a reversed direction, so its DOM order is what he sees | `flowStrip.ts:5-13` |
| the live camera's bar ends directly before the comment of SCREEN LIVE, which occurs once | CI:452-456 |
| the vessel's 503 bodies for a screen frame | RP:147-166, 201-206; `chat.py:1150-1151, 1232-1239` |
| an accepted frame: the hook reads the status only, and the route helper answers an entry without a `body` with an empty one | US:155-158; `ad1378Routes.ts:76-84, 105-114` |
| React 19's types; `strict`; the tests are type-checked | `ui/package.json`; `ui/tsconfig.json:14, 21` |
| the reads of a chat without a thread | PC:673, 1741, 1992; `LiveToolProgress.tsx:23` |

### Absence Verified

- **One reader of the screen's `error`.** `useScreenStore` over the production files of `ui/src`: CI:72, HS:170, `MeetingView.tsx:253`, PC:730, 934, 939, 949, PL:68-70 and US. Only PL:69 selects `error`.
- **No other opening of a live share.** `getDisplayMedia` calls in the production files: US:200 and `useScreenShare.ts:81`, which takes one picture.
- **No other alert in the chat of TA.** `role="alert"` in `EmptyChatAddPeople`, `CallMenu`, `ModulationIndicator`, `LiveToolProgress` and `MicIndicator`: 0. PC's one (`:3799`) stands in the microphone menu, which TA does not draw.
- **No browser spec uses the control.** `screen-share-`, `share screen`, `Live screen share` and `screen-live` over `ui/e2e`: only `ad1308s3c-layout.spec.ts:296, 374`, which read SCREEN LIVE.
- **The new names are free.** `BF-1198`, `bf1198`, `screen-error-bar`, `profile-chat-screen-error` and `setScreenError` over `prompts/`, `ui/src`, `ui/e2e`, `DECISIONS.md` and `PROGRESS.md`: 0. `git log --all --grep=BF-1198`: 0.
- **The tracker anchors occur once.** `^## Era V` in `DECISIONS.md`: line 11. `# ProbOS Progress` is line 1 of `PROGRESS.md`.

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines, the mutation killers and both browser columns are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f212` on the branch `fix/bf-1198-a-screen-share-that-the-browser-refuses-or-the-vessel-answers-with-503-says-so-in-the-chat-and-in-the-screens-live-place-20261231`, cut from `2b7e10904bf9c6c1d80829170bee868d0783cbca` (the head of batch 10's branch when this contract was written; its `ui` tree is `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`, which batch 10's pull request carries into `origin/main`), and merged, with the other items of batch 11 (BF-1197, BF-1198 and BF-1199), into the batch branch `fix/bf-1197-bf-1198-bf-1199-the-hxi-batch-11-20261231`, cut from `2dfb5c17777aeb5a22dcb0ba08187771b49a0a43` (batch 10's gated head, which batch 10's pull request #2362 merged into `origin/main` as `9f2a4efc6b64c4e74e06de18347731c15a18e31f` on 2026-12-31 at 23:05:54Z; its `ui` tree is `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`) by three merge commits (`ae065a987` for BF-1197, `a8998833a` for BF-1198 and `58e780442` for BF-1199; the batch's `ui` tree is `310f8d23f934a87a9d6966cbf8f91349e6b20eb9`, which differs from `ccd6c480ce87` only by the 9 `ui/` paths of the three items; no merge conflict arose). One change for #2034 (F469, with the screen half of F472): **BF-1198**: a screen share that the browser refuses or the vessel answers with 503 says so in the chat and in the screen's live place. UI and documents only; no new AD number. The number BF-1198 was claimed on #2173 (`8264780183`, 20:32:43Z, which names the range BF-1197 to BF-1202), and the main lane confirmed the range (`8266209958` at 21:46:50Z: "BF-1197 to BF-1202 are yours (I used none)"); the orchestrator enumerated the BF numbers on 2026-12-31 at 20:32Z, before this contract was committed (`enum_bf_numbers.py --floor 1184`; the record is `bf-enum-b11-2036z.txt` in the lane's files): BF-1198 stood in no git subject and in no prompt file (the highest in each is BF-1195, batch 10's), in no issue title (the highest in a title is BF-1158) and in no row of the roadmap's Bug Tracker (the highest there is BF-927), and no note of #2173 names it except through that range (the highest named there is BF-1196, the main lane's). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1198-a-screen-share-that-the-browser-refuses-or-the-vessel-answers-with-503-says-so-in-the-chat-and-in-the-screens-live-place.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised twice. Revision 1, by the Architect (13 hunks) and the orchestrator, after contract review round 1: four findings, of which all were verified and adopted, with one size finding: a P3 and a regression, that the screen error stood before the live camera's bar in the strip, so that a live camera lost its place (the bar now comes after the complete live-camera branch, which is block CI-8, and F-1 checks the order); a P3, that the browser recipe relied on an order of init scripts that Playwright does not define, so that the display stand-in could be replaced by the isolation's own refusal (the recipe now installs everything in the isolation's one init callback); a P4, that the timer census left out the hearing read's 10 s deadline (it is started in G-1 and cleared in its `finally`, `useHearingStore.ts:120-125`); and a P4 and the size finding, an accepted-frame fixture whose JSON body no code reads (it is now `{ status: 200 }`). Revision 2, by the orchestrator, after round 2, a review of the delta: one P4 text finding, adopted: the sentence that no single-line row can test the order of the bars was too general (relocating the source line takes a deletion and an insertion, which a row of one edit cannot hold, and the order is therefore checked once by hand). `Size findings` was 1 in round 1 and 0 in round 2; no round 3, under the lane's rule for text-only repairs. The contract was committed before the code, as `c5510463c` at 22:03:35Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1198: an error of the live screen share shows in the chat and in the screen's live place.** On the base the screen store's `error` had one reader, the line in Settings, Perception. When the browser refused a live share (or the Captain dismissed its picker), only that line said so; and when the vessel answered a frame with 503, the stop that goes with it (its `reset`) cleared the text at once, so that nothing showed it anywhere: SCREEN LIVE and the chat's LIVE went and nothing said why. Now (1) the 503 branch of `useScreenStream.ts` (US-1) stops the share first and sets the text afterwards, in the same turn (BF-1178's order), and reads the body with `body?.error`, so that a 503 whose body is `null` gives the text with "unknown" and no longer throws (the screen half of F472); (2) `CameraLiveIndicator.tsx` (CI-1 to CI-8) draws a bar with the text and DISMISS where SCREEN LIVE stands, in the corner or in the strip of Compact and Mobile (after the live camera's bar there), through one local function that now draws the camera's bar too, so that the camera's texts, places and bars read as before; (3) `HearingStatus.tsx` (HS-1 to HS-3) steps clear of that bar as it does of SCREEN LIVE; and (4) the chat, `ProfileChatTab.tsx` (PC-1 to PC-4), shows the whole text on a line of its own under the composer's row, which describes the screen control (`aria-describedby`; the bar's text is the one `role="alert"` of a screen error, and the chat's line has no role). A new live start (from the chat or from Settings), DISMISS, and a stop that the page makes (REVOKE, STOP in Settings, the menu's "Capture once", leaving a chat that is sharing) clear the text; the end that the browser reports (`ended`) is a stop like the others and leaves none. With no error every place draws what it drew before. Reach: ordinary (a live share started from the chat while Settings is not on screen), by reading; not measured in a browser. Limits, as the contract states them: the texts keep their technical words (a picker that he dismisses himself reads as a refusal: the page gets one kind of error for both); there is one share and one field for the page, so the line shows in every chat that is open, also for a share started in Settings; a plain press that takes one picture has its own message and leaves this text; a chat that was left while sharing keeps `live` stored and asks again when it is opened, so that if the browser refuses then the text shows although he pressed nothing (once, because the mode is then `once`); after DISMISS the focus falls to the page (by reading); the line makes the composer taller; the bar has no control to move it to another corner; and an error is not kept over a reload.
- **The files.** Production (4): `ui/src/hooks/useScreenStream.ts` (254 to 254 lines, +4 and -4; US-1), `ui/src/components/perception/CameraLiveIndicator.tsx` (517 to 524 lines, +23 and -16; CI-1 to CI-8), `ui/src/components/perception/HearingStatus.tsx` (241 to 241 lines, +8 and -8; HS-1 to HS-3) and `ui/src/components/profile/ProfileChatTab.tsx` (3,862 to 3,875 lines, +14 and -1; PC-1 to PC-4); the screen store (`useScreenStore.ts`, SS) is unchanged. Tests: 1 new file, `ui/src/components/perception/__tests__/screenErrors.bf1198.test.tsx` (TA, 290 lines; TA-1): 10 new runs in two describes (R-1, R-2 and R-3, each twice ([refused] and [disabled], or [DISMISS] and [a stop that the page makes]), N-1, F-1 and G-1 twice ([tr] and [bl])); no existing case changes and none is retired. Five paths in all, 339 insertions and 29 deletions (the commit `915bd3361` at 23:00:31Z). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it created TA, then applied US-1, CI-1 to CI-8, HS-1 to HS-3 and PC-1 to PC-4, checked by hash (40 tool calls: 1 create, 16 edits and 23 reads and checks; CI-1's SEARCH and REPLACE hold one em dash, which the file already holds at line 6, applied as written). The orchestrator compared the hashes itself, on the work tree and again after the commit: `useScreenStream.ts` `27D89B8747DD0B1FF40C0823586B5984F10A938A9F301AA1DBB47F342F0C9402` (the base's is `CE72AE573B9111ACDB1B7287D58D2C6091DDC73EF511A92C3947D463C5F74180`), `CameraLiveIndicator.tsx` `3B4DC900C2859434B34120CB9B788B1284E2BECC8351CD9E008B45904B2F18D6` (the base's is `9AF95979592FFD3514D94F0CE7F745FBB8B64B2DAE7BF153617DBABDB5E60FD8`), `HearingStatus.tsx` `F7D774F03DCC4DA8C2283728C6504F0AE19AF6515618275E56C67A88D0F8D370` (the base's is `47387BB489FF8C3E4EBC3AD878BF711683D54B608DEE3BDF0678091BBDC6BF2B`), `ProfileChatTab.tsx` `6E9DCE1A4D28225730728093D42B1439FADB539B5FAF0B5948D67E97B1A756EA` (the base's is `645A0426AE045A1A779D7D7E7B7A5467A24FB1EB9467D907668C336A14A71342`) and TA `7BEA283CF7CFFBA78BE3F5057689A8ED63518E6712BE997FCF2569F82D9A4963` (a new file). The block checker read revision 2 (the committed one) CLEAN.
- **Not changed,** as the contract's section 8 lists: the screen store with its `reset`, the start, the capture loop, its limits and its pause after a 429, and every request the hook sends; the chat's mode and its key, the control's menu, the one-picture share and its message; the camera's texts, places and bars (CI-6 and CI-7 draw them through the shared function, and TC's 14 runs guard that); the Settings panel, the call view, the three shells and the vessel; and the call start (F471), which starts the camera and no screen share.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA and TC (24 runs: TA's 10 new runs and the 14 runs of the existing `cameraErrors.bf1178.test.tsx`); **B** = 36 neighbouring files, in three groups of 12 (the 28 files other than TA and TC that match `useScreenStore|screenShare|screen-share|share screen|CameraLiveIndicator|HearingStatus` among the UI test files, and the eight tests that read `ProfileChatTab.tsx` as text; 468 runs). **The base** is the tree of `2b7e10904` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch9`, whose `ui` tree `ccd6c480ce87` equals the contract commit's; the candidate's TA, a new file, was copied into the base tree for the red table and removed again afterwards: 0 entries left). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is a few seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1198` of the lane's files; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b11` of the lane's files). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (22:46:07Z) | exit 0 (23.0 s, peak 1,476 MB) |
| The red table (TA over the base's code, 22:46:40Z) | **A: 24 runs, TA 10 failed and TC 14 passed**, exit 1 (8.4 s, peak 449 MB), with no hang and no `not wrapped in act` line, each failure at the assertion the contract names: the six runs of R-1, R-2 and R-3 at their first `expectShown` (`Unable to find an accessible element with the role "alert"`), N-1 at `live()` after the frame (`expected true to be false`: the share is still live, because the read of `body.error` throws before the text and the stop), F-1 with no `camera-strip`, and both G-1 runs with no `screen-error-bar` |
| Green on the candidate (22:46:59Z) | **A 24 passed** (TA 10 and TC 14), 1 `stderr` header (Three.js's own warning that more than one instance is imported, printed when TA's file loads; not an act line) and 0 `not wrapped in act` lines (8.1 s, peak 459 MB) |
| B on the base (22:47:19Z, 22:47:53Z and 22:48:32Z) | **468 passed** (36 files in three runs: 70, 142 and 256 passed; 27.5, 30.2 and 26.9 s, peaks 422, 475 and 542 MB), 9 `stderr |` headers and 10 `not wrapped in act` lines in 3 files (`layoutCrossing.ad1308s3c.test.tsx` 1, `voiceActivity.ownership.test.tsx` 7 and `AgentProfilePanel.escape.ad1308s2.test.tsx` 2) |
| B on the candidate (22:49:11Z, 22:49:44Z and 22:50:23Z) | **468 passed** (the same three runs: 70, 142 and 256 passed; 26.2, 30.2 and 27.4 s, peaks 433, 453 and 518 MB), each file's passed, failed and skipped counts equal to the base's, the same 9 headers and the same 10 act lines in the same 3 files |

### Campaign of record

The mutation campaign is the 22 rows of the contract's section 6 over a baseline of 24 runs (TA and TC; every row runs both files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f212`, at the contract's commit `c5510463c` with the candidate's five files staged, which the commit `915bd3361` holds exactly; the files equal the oracle, hash-checked first and restored by hash after every row), each row a one-line `old` to `new` change of one production file that the cases its cell names are to kill. **It ran once, as 23 runs (the baseline and 22 rows) from 22:51:13Z to 22:56:18Z (the campaign's start and exit stamps in the chain's log): the baseline passed 24 of 24, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 377 to 478 MB, 6.9 to 8.4 s each).** The record is `campaign-bf1198.json` in the lane's files (the runner's log is `campaign-run.log`). By file: rows 1 to 4 change `useScreenStream.ts`: row 1 drops the stop of the 503 branch (R-1 [disabled]; 5 runs fail), row 2 puts the base's reset back after the text (R-1 [disabled] and R-3; 5 fail), row 3 reads `body.error` (N-1 only) and row 4 drops the clearing at a start (R-2 only, both runs); row 5 changes the screen store's `reset` so that it keeps the text (R-3 [a stop that the page makes] only); rows 6 to 17 change `CameraLiveIndicator.tsx` (a bar that reads no error, an early return that ignores it, a wrong corner style or step, a DISMISS that clears the other error, no `role="alert"`, no `title`, a camera bar that shows beside a live camera or without its text, or in the screen's corner, no place for the bar, and a DISMISS without its minimum size), and each fails the cases its cell names (rows 11 and 12, which change the shared function of both bars, fail 24 and 18 of the 24 runs, TC's runs among them; rows 6 and 7 fail 10); row 18 changes the hearing block's step (G-1 only, both runs); and rows 19 to 22 change `ProfileChatTab.tsx` (the chat reads no error, loses `aria-describedby`, gains a `role="alert"` or loses `flexBasis: '100%'`) and each fails 7 runs, among them R-1.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA and TC 24 runs | none (baseline) | none | 24 passed (24) | none |
| 1 | `ui/src/hooks/useScreenStream.ts` | R-1 [disabled] | 5 failed, 19 passed (24) | N-1, **R-1**, R-2, R-3 |
| 2 | `ui/src/hooks/useScreenStream.ts` | R-1 [disabled], R-3 | 5 failed, 19 passed (24) | N-1, **R-1**, R-2, **R-3** |
| 3 | `ui/src/hooks/useScreenStream.ts` | N-1 | 1 failed, 23 passed (24) | **N-1** |
| 4 | `ui/src/hooks/useScreenStream.ts` | R-2 | 2 failed, 22 passed (24) | **R-2** |
| 5 | `ui/src/store/useScreenStore.ts` | R-3 [a stop that the page makes] | 1 failed, 23 passed (24) | **R-3** |
| 6 | `ui/src/components/perception/CameraLiveIndicator.tsx` | R-1 | 10 failed, 14 passed (24) | F-1, G-1, N-1, **R-1**, R-2, R-3 |
| 7 | `ui/src/components/perception/CameraLiveIndicator.tsx` | R-1 | 10 failed, 14 passed (24) | F-1, G-1, N-1, **R-1**, R-2, R-3 |
| 8 | `ui/src/components/perception/CameraLiveIndicator.tsx` | G-1 | 2 failed, 22 passed (24) | **G-1** |
| 9 | `ui/src/components/perception/CameraLiveIndicator.tsx` | G-1 | 2 failed, 22 passed (24) | **G-1** |
| 10 | `ui/src/components/perception/CameraLiveIndicator.tsx` | R-3 [DISMISS], G-1 | 3 failed, 21 passed (24) | **G-1**, **R-3** |
| 11 | `ui/src/components/perception/CameraLiveIndicator.tsx` | R-1 | 24 failed, 0 passed (24) | C-1, C-2, C-3, C-4, E-1, E-2, E-3, E-4, F-1, G-1, K-1, N-1, **R-1**, R-2, R-3, S-1 |
| 12 | `ui/src/components/perception/CameraLiveIndicator.tsx` | R-1 | 18 failed, 6 passed (24) | C-1, C-2, C-3, C-4, E-1, E-2, E-3, E-4, N-1, **R-1**, R-2, R-3 |
| 13 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-4 | 1 failed, 23 passed (24) | **C-4** |
| 14 | `ui/src/components/perception/CameraLiveIndicator.tsx` | C-4 | 1 failed, 23 passed (24) | **C-4** |
| 15 | `ui/src/components/perception/CameraLiveIndicator.tsx` | K-1 | 4 failed, 20 passed (24) | G-1, **K-1** |
| 16 | `ui/src/components/perception/CameraLiveIndicator.tsx` | G-1, K-1 | 4 failed, 20 passed (24) | **G-1**, **K-1** |
| 17 | `ui/src/components/perception/CameraLiveIndicator.tsx` | F-1, S-1 | 2 failed, 22 passed (24) | **F-1**, **S-1** |
| 18 | `ui/src/components/perception/HearingStatus.tsx` | G-1 | 2 failed, 22 passed (24) | **G-1** |
| 19 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 | 7 failed, 17 passed (24) | N-1, **R-1**, R-2, R-3 |
| 20 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 | 7 failed, 17 passed (24) | N-1, **R-1**, R-2, R-3 |
| 21 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 | 7 failed, 17 passed (24) | N-1, **R-1**, R-2, R-3 |
| 22 | `ui/src/components/profile/ProfileChatTab.tsx` | R-1 | 7 failed, 17 passed (24) | N-1, **R-1**, R-2, R-3 |

The one check that a row cannot hold, the order of the bars (a deletion and an insertion, which are two edits), is made once by hand, as the contract says: the screen error's line of `CameraLiveIndicator.tsx` (line 460) was moved to just before `{active && (` (line 196), the same lines in a new order, in the slice tree `D:\ProbOS-worktrees\speech-hxi-f212` (the file's sha256, the premises and the index tree proved first), and TA (10 runs) ran through the guarded wrapper (one worker, a 1,024 MB cap; started 2026-12-31 23:58:10Z, 9.0 s, peak 472 MB): **1 failed and 9 passed, and the one that failed is F-1 (`F-1 in a strip it is not fixed and the text wraps; on Mobile DISMISS has a minimum size`), at TA:253, its first `order()` assertion (`expected [ 'screen-error-bar', ... ] to deeply equal [ 'camera-live-indicator', ... ]`), as the contract expects.** The file was restored from a byte copy and is the candidate's again (sha256 `3B4DC900C2859434B34120CB9B788B1284E2BECC8351CD9E008B45904B2F18D6`, no unstaged entry, the index tree `f8bb01e2c3a6e484cf3717a4937b33f52a8b4c14`). The orchestrator's tool is `order_mutant_bf1198.ps1`; its record is `order-mutant.txt` and the runner's log `order-mutant.log.txt` in `bf1198` of the lane's files.

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53052380562`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), because the host was closed to this lane: the main lane's pre-start note on the coordination issue (`8267415814`, 22:54:02Z) allows no new Vitest, `tsc` or browser process of this lane from its lead until the END of its broad gate `ad1445`, which started at 23:03:28Z (its START note, `8267605647`), and by the lanes' rule none runs beside a gate. The pull request is a draft (opened 23:01:22Z only for this CI run) whose head is the batch branch `fix/bf-1197-bf-1198-bf-1199-the-hxi-batch-11-20261231` at `58e780442952bc420d424ab1acdbc08108356b57` (its `ui` subtree is `310f8d23f934a87a9d6966cbf8f91349e6b20eb9`; against batch 10's gated head `2dfb5c177` and its `ui` subtree `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`, nine `ui/` paths differ, the nine production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`cdea3e1a0dc3d5a26ad51cc0f434c65913e8c311`, made at 23:01Z over `95c3a5695`). **`npm run test` read 629 test files passed and 7,802 tests passed with 1 skipped (7,803 in all) in 467.79 s (Vitest's `Start at` 23:02:27), and `npm run build` ran its type check and the Vite build to the end (`built in 41.23s`): the job's conclusion is success (23:01:34Z to 23:11:24Z).** The base is batch 10's measured suite on the same base `ui` subtree `ccd6c480ce87`: 628 files, 7,785 passed and 1 skipped; this batch adds 17 runs and one file (BF-1197 4 runs and BF-1199 3 runs, each in an existing file, and BF-1198 10 runs in one new file), and 629 files and 7,785 + 17 passed are the measured 629 and 7,802. No test failed. The retained record is `ci-ui-tests-b11-draft.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path, so the `ui` tree is still this branch's.

**The page.** One row (P-1, the contract's section 12) in a real Chromium, on the base and on the candidate, in the lab outside the repository (`D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`, port 5276; four lab files made from BF-1178's probe): it ran once on each tree, and **both read as the contract's table says (line 4 of its result table)**. Chromium 148.0.7778.96 (Playwright's own build, launched with `--use-angle=d3d11`), the project m390 (a 390 x 844 window, a coarse pointer, the Mobile shell), one worker. The vessel was stubbed by the row: the frame route answered 200 until step 3 asked for a 503 with `{ error: 'screen_disabled' }`, the row's one deliberate failed request, whose console echo was the one console error of each run. **The picker's two answers were stand-ins**: the row replaced `navigator.mediaDevices.getDisplayMedia` in the isolation's one init script, with a refusal (`NotAllowedError: Permission denied`) or the `captureStream()` of a 640 x 360 canvas redrawn every 200 ms, so the browser's own picker was not exercised and no real vessel was used. The four lab files (`e2e/bf1198-probe.spec.ts` sha256 `B8A433C8...`, `e2e/_helpers.bf1198.ts` `A06B4325...`, `playwright.bf1198probe.config.ts` `FE607DCA...` and `vite.bf1198probe.config.ts` `D02B8968...`) were written by a Builder (`general-purpose` on `claude-sonnet-5.5`, with no run in its brief) and ran without a repair; the lab's `src` was proved equal to each tree by file count and SHA-1 first. **The base** (the scratch tree, `ui` tree `ccd6c480ce87`, 1,041 files; label `bf1198-r1-base`; 2026-12-31 23:58:47Z to 23:59:02Z; exit 0): 25 premises and 5 verdicts held. After the refusal the store held `getDisplayMedia failed: NotAllowedError: Permission denied` and the text was nowhere on the page. After the frame was answered 503 the store went `active` with the text and then, in the same millisecond, to not active with no error (the stop cleared it), so the text was nowhere; the composer was 79 px tall and the message field 172 px wide. **The candidate** (the batch tree, `ui` tree `310f8d23f934`, 1,042 files; label `bf1198-r1-cand`; 2027-01-01 00:00:01Z to 00:00:21Z; exit 0): 25 premises and 24 verdicts held. After the refusal the strip's `role="alert"` held the whole text and the same text stood in the composer's line (two lines, named by the screen control's `aria-describedby`), below every control of the row (6 px under the lowest), between the composer's edges and inside the window; the composer was 113 px tall, the message field 172 px wide as at rest, and the page did not scroll sideways (scroll width 390, client width 390). After DISMISS the text was nowhere and the composer had its 79 px again (within 1 px). After the share was allowed and the frame was answered 503 the store went to not active first and then set `screen disabled by server: screen_disabled` (the new order), the alert and the composer's line (one line; the composer 99 px tall) held that text, and no second frame came (one frame, 2,929 bytes, source `screen`, answered 503). Neither run had a page error or a denied request. **Not measured:** the browser's own picker, a real vessel, any other browser or window, and the corner place of the bar (the strip's place is what m390 draws; BF-1178's page row measured the bar in both places). The records are `bf1198-r1-base-m390-p1.json` and `bf1198-r1-cand-m390-p1.json`, with their hygiene files and PNGs, in `chromium-bf1198` of the lane's files, and the runs' outputs `pw-bf1198-r1-base.out.txt` and `pw-bf1198-r1-cand.out.txt`. A pytest process ran beside the candidate's run (every sample that saw its Chromium also saw one, at most two: by the main lane's END note, `8268480418`, its announced single-process runs) and none beside the base's.

### Review

- **Contract:** round 1 NOT READY (two P3 and two P4 findings, `Size findings` 1; all verified and adopted as revision 1), round 2 (a delta review by the same reviewer) NOT READY (one P4 text finding, `Size findings` 0; repaired as revision 2); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 12,216 bytes), run on the staged diff (index tree `f8bb01e2c3a6e484cf3717a4937b33f52a8b4c14`; no test, build, browser or server was started by it): **READY with no finding, `Size findings` 0.** It checked by reading that the track release, the cancellation of the interval and the reset run before the text is set and that `body?.error` handles a `null` body (`useScreenStream.ts:61-81, 146-153, 246-249`); that a genuine start clears the text and the stops reset it, over the enumerated production callers; that the one indicator of each shell shows the bar and that the chat's line has no role and a matching `aria-describedby` (`ProfileChatTab.tsx:3833-3840`); that the corner steps (44, 80 and 116 px from the top; 8, 44 and 80 px from the bottom) and the order of the bars hold; the order of Vitest 4.1.12's hooks in the installed runner (`chunk-artifact.js:2608-2638`, `:2974`); and the timers (the capture interval, the upload deadline and the hearing read's deadline). It executed the census of section 12 (30 matching test files, less TA and TC, are 28, and the eight tests that read `ProfileChatTab.tsx` as text add 8 without overlap: Run B has 36 files) and found each of the 22 mutation rows' `old` exactly once. It did not run a test.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): the one new row of the contract's section 9: a full attachment store ends a live share although the vessel asks for a pause (P4, ordinary reach when the vessel's disk is full: the vessel answers 503 with `Retry-After: 30` and drops the frame, `src/probos/routers/chat.py:1212-1239`, and the hook treats every 503 as "disabled" and stops; after this change the page names the reason). The amendment of F472 (a 503 whose JSON body is `null`) is repaired for the screen here; the camera's half (`useCameraStream.ts`) stays, and so does that row. Row F469 is repaired by this change. #2034 stays open.
