# AD-1435: A switch hides the normal "Speech mic" label and does not change speech detection

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24 (revision 1, after round 1 of the contract review; round 2, a delta review, read it READY with no finding)

- **Status:** ready to build
- **Dependencies:** none. Base: `refs/review/w9-base` `940915860`. Shares no file with BF-1130, BF-1132 or AD-1434.
- **Anchored on:** #2260
- **Estimated tests:** 10 new cases in two new files; one existing case and two existing browser cases edited
- **Save as:** `prompts/ad-1435-show-speech-mic-status-switch.md`

## 0. Scope

| Key | File | Blocks |
|---|---|---|
| SL | `ui/src/components/perception/speechMicLabel.ts` (new) | whole file |
| HS | `ui/src/components/perception/HearingStatus.tsx` | HS-E1 to HS-E6 |
| BE | `ui/src/components/bridge/BridgeEnvironment.tsx` | BE-E1 to BE-E3 |

UI only. No server, config or API change. The test files are in section 4; under `ui/e2e/`, only T4's file changes.

## 1. Problem

`HearingStatus.tsx:214-220` renders `Speech mic: <name>` or `Speech mic: off` whenever the store's `speech` is not null and holds no refusal. With `perception.vad_engagement_enabled` on, `App.tsx` starts the voice-activity loop, so the label is on screen from the first microphone check on. With detection on, nothing in the HXI hides it.

## 2. Solution

1. **The choice** is a boolean, on by default, kept per browser under `hxi_show_speech_mic_status`. Only `0` means off: a missing, unreadable or other value means on, because the label is a privacy indicator.
2. **It applies at once** in this page: the module holds the value and tells its readers. If the browser refuses to store it, it still holds until the page is reloaded. A refused read or write logs one warning that names the key and what applies instead. Another tab that is already open reads the stored choice at its next reload; the microphone choice does not cross tabs either.
3. **Off removes the two normal lines only**, in the corner block that `App.tsx` draws. A speech refusal, the hearing rows, the listening indicator, hearing problems and notices render under the same conditions as today; the switch is not one of them.
4. **Nothing left to show means no region**, so `useInsetProducer` publishes nothing for it, as today.
5. **The switch does not touch the loop.** The module and the toggle import nothing from `voiceActivity.ts`.

**Rejected:** a config key or a `useStore` field (the issue asks for per browser, with no config change); a field in `speechMicDevice.ts` (that module is about the device); hiding with CSS (the region would keep its inset).

## 3. The change

### SL

**SL (new file `ui/src/components/perception/speechMicLabel.ts`):** (M2)

```ts
/** AD-1435 (#2260): whether the corner shows the normal "Speech mic" line. Kept per browser, as the microphone
 *  choice is. The line is a privacy indicator, so only an explicit "off" hides it. This is about the label alone:
 *  speech detection does not read it. */
export const SHOW_SPEECH_MIC_LABEL_KEY = 'hxi_show_speech_mic_status';

function load(): boolean {
  try {
    return localStorage.getItem(SHOW_SPEECH_MIC_LABEL_KEY) !== '0';
  } catch (err) {
    console.warn('[hearing] AD-1435: hxi_show_speech_mic_status could not be read; the default applies (the line is shown).', err);
    return true; // Tier-2: an unreadable choice shows the line
  }
}

let shown = load();
const listeners = new Set<() => void>();

export function getShowSpeechMicLabel(): boolean {
  return shown;
}

export function setShowSpeechMicLabel(show: boolean): void {
  shown = show;
  try {
    if (show) localStorage.removeItem(SHOW_SPEECH_MIC_LABEL_KEY);
    else localStorage.setItem(SHOW_SPEECH_MIC_LABEL_KEY, '0');
  } catch (err) {
    // Tier-2: the choice holds until this page is reloaded
    console.warn('[hearing] AD-1435: hxi_show_speech_mic_status could not be saved; the choice holds until this page is reloaded.', err);
  }
  for (const listener of [...listeners]) listener();
}

/** For `useSyncExternalStore`. */
export function subscribeShowSpeechMicLabel(listener: () => void): () => void {
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}
```

### HS

**HS-E1** (M2)

SEARCH
```tsx
/* AD-1378 (#1935) S1-H: hearing on/muted, the listening indicator and the speech mic, always visible.
```
REPLACE
```tsx
/* AD-1378 (#1935) S1-H: hearing on/muted, the listening indicator and the speech mic, always visible, except that
 * the Captain can hide the normal "Speech mic" line (AD-1435, #2260: Bridge, Environment).
```

**HS-E2** (M2)

SEARCH
```tsx
import { useRef, type CSSProperties, type ReactNode } from 'react';
```
REPLACE
```tsx
import { useRef, useSyncExternalStore, type CSSProperties, type ReactNode } from 'react';
```

**HS-E3** (M2)

SEARCH
```tsx
import { HearingMuteButton } from './HearingMuteButton';
```
REPLACE
```tsx
import { HearingMuteButton } from './HearingMuteButton';
import { getShowSpeechMicLabel, subscribeShowSpeechMicLabel } from './speechMicLabel';
```

**HS-E4** (M2)

SEARCH
```tsx
  const speech = useHearingStore((s) => s.speech);
```
REPLACE
```tsx
  const speech = useHearingStore((s) => s.speech);
  // AD-1435: the switch hides the normal line only; a refusal always shows.
  const showLabel = useSyncExternalStore(subscribeShowSpeechMicLabel, getShowSpeechMicLabel);
  const speechLine = speech !== null && (speech.refusal !== null || showLabel) ? speech : null;
```

**HS-E5** (M2)

SEARCH
```tsx
  if (entries.length === 0 && problem === null && speech === null) return null;
```
REPLACE
```tsx
  if (entries.length === 0 && problem === null && speechLine === null) return null;
```

**HS-E6** (M2)

SEARCH
```tsx
      {speech !== null && (speech.refusal !== null ? (
        <div role="alert" data-testid="speech-mic" style={alertPanel}>{speechRefusalText(speech.refusal)}</div>
      ) : (
        <div data-testid="speech-mic" style={{ ...panel, color: STROKE_DIM }}>
          {speech.armed ? `Speech mic: ${speechMicName(speech.label)}` : 'Speech mic: off'}
```
REPLACE
```tsx
      {speechLine !== null && (speechLine.refusal !== null ? (
        <div role="alert" data-testid="speech-mic" style={alertPanel}>{speechRefusalText(speechLine.refusal)}</div>
      ) : (
        <div data-testid="speech-mic" style={{ ...panel, color: STROKE_DIM }}>
          {speechLine.armed ? `Speech mic: ${speechMicName(speechLine.label)}` : 'Speech mic: off'}
```

### BE

**BE-E1** (M2)

SEARCH
```tsx
import { Button } from '../ui/Button';
```
REPLACE
```tsx
import { getShowSpeechMicLabel, setShowSpeechMicLabel, subscribeShowSpeechMicLabel } from '../perception/speechMicLabel';
import { Button } from '../ui/Button';
```

**BE-E2** (M2)

SEARCH
```tsx
  const legend = useField({ hasDescription: false, hasError: false });
```
REPLACE
```tsx
  const legend = useField({ hasDescription: false, hasError: false });
  // AD-1435 (#2260): whether the corner shows the speech microphone's status line.
  const micLabel = useField({ hasDescription: false, hasError: false });
  const micLabelShown = useSyncExternalStore(subscribeShowSpeechMicLabel, getShowSpeechMicLabel);
```

**BE-E3** (M2)

SEARCH
```tsx
        {/* AD-705: wake-word loop toggle. Default OFF — Captain explicitly
```
REPLACE
```tsx
        {/* AD-1435 (#2260): the label only. Speech detection does not read this switch. */}
        <div style={rowStyle}>
          <Toggle
            {...micLabel.controlProps}
            checked={micLabelShown}
            onCheckedChange={setShowSpeechMicLabel}
            style={btnStyle(micLabelShown)}
            title={micLabelShown ? 'Hide the speech mic status (does not change speech detection)' : 'Show the speech mic status (does not change speech detection)'}
          >
            <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke={micLabelShown ? '#ffcc66' : '#8888aa'} strokeWidth="1.5" strokeLinecap="round">
              <rect x="6" y="2" width="4" height="7" rx="2" />
              <path d="M4 8a4 4 0 0 0 8 0" />
              <path d="M8 12v2" />
              {!micLabelShown && <path d="M3 3l10 10" />}
            </svg>
          </Toggle>
          <span id={micLabel.labelId} style={rowLabelStyle}>Show speech mic status</span>
        </div>

        {/* AD-705: wake-word loop toggle. Default OFF — Captain explicitly
```

## 4. Tests

| Key | File | Blocks |
|---|---|---|
| T1 | `ui/src/components/perception/__tests__/HearingStatus.micLabel.ad1435.test.tsx` (new) | whole file |
| T2 | `ui/src/components/bridge/__tests__/BridgeEnvironment.micLabel.ad1435.test.tsx` (new) | whole file |
| T3 | `ui/src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx` | T3-E1, T3-E2 |
| T4 | `ui/e2e/ad1202-bridge-stations.spec.ts` | T4-E1 to T4-E3 |

- stage `tests` = T1, T2, T3-E1, T3-E2, T4-E1, T4-E2, T4-E3
- stage `final` = `tests` plus SL and all HS and BE blocks

| Cases | On the base |
|---|---|
| T1, all 8 | the file does not load: `speechMicLabel` does not exist |
| T2 B1, B2 | no switch named "Show speech mic status": red |
| T3's edited case | 4 switches, 5 expected: red |
| T4's two edited cases (in Chromium, section 12; Vitest excludes `e2e/**`) | 4 switches, 5 expected: red |

**URLs:** T1 answers `GET /api/hearing/state` (`useHearingStore.load`, called by `useHearingLifecycle`) and `GET /api/recreation/active` (made by the snapshot) through `ad1378Routes`, which fails the case on any other request. T2 answers every request with the 404 a vessel without the hearing route gives, and asserts that only the hearing read was made.

**T3-E1** (M1)

SEARCH
```tsx
  it('four switches in a group named Environment, named by their row labels; aria-checked mirrors the store; Space flips it; off-state titles unchanged', async () => {
```
REPLACE
```tsx
  // AD-1435: the group's fifth switch, "Show speech mic status", is not in the store; its own file covers it.
  it('four store switches in a group named Environment, named by their row labels; aria-checked mirrors the store; Space flips it; off-state titles unchanged', async () => {
```

**T3-E2** (M1)

SEARCH
```tsx
    expect(within(group).getAllByRole('switch')).toHaveLength(4);
```
REPLACE
```tsx
    expect(within(group).getAllByRole('switch')).toHaveLength(5);
```

**T4-E1** (M1)

SEARCH
```ts
    { name: 'switches', locator: environment.getByRole('switch'), count: 4 },
```
REPLACE
```ts
    { name: 'switches', locator: environment.getByRole('switch'), count: 5 },
```

**T4-E2** (M1)

SEARCH
```ts
  expect(controls.filter(control => control.role === 'switch')).toHaveLength(4);
```
REPLACE
```ts
  expect(controls.filter(control => control.role === 'switch')).toHaveLength(5);
```

**T4-E3** (M1)

SEARCH
```ts
  const names = ['Ambient sound', 'Voice output', 'Wake-word', 'Visual legend'];
  await expect(environment.getByRole('switch')).toHaveCount(4);
```
REPLACE
```ts
  const names = ['Ambient sound', 'Voice output', 'Show speech mic status', 'Wake-word', 'Visual legend'];
  await expect(environment.getByRole('switch')).toHaveCount(5);
```

**T1 (new file `ui/src/components/perception/__tests__/HearingStatus.micLabel.ad1435.test.tsx`):** (M1)

```tsx
/** AD-1435 (#2260): the switch hides the two normal speech-mic lines and nothing else. */
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  clone, fixtures, installRoutes, installSnapshot, SNAPSHOT_ROUTES, uninstallRoutes, type InstalledRoutes,
} from '../../../__tests__/helpers/ad1378Routes';
import { startHearingLink } from '../../../audio/hearingLink';
import { useCameraStore } from '../../../store/useCameraStore';
import { resetHearingStoreForTests, useHearingStore } from '../../../store/useHearingStore';
import { useScreenStore } from '../../../store/useScreenStore';
import { useStore } from '../../../store/useStore';
import { getInsets } from '../../ui/indicatorInset';
import HearingStatus from '../HearingStatus';
import { getShowSpeechMicLabel, setShowSpeechMicLabel, SHOW_SPEECH_MIC_LABEL_KEY } from '../speechMicLabel';

vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: vi.fn() }));

const ID = 'counselor-0';
const STATE = 'GET /api/hearing/state';
const ARMED = { label: 'Microphone (Brio)', channelCount: 1, armed: true, refusal: null };

let routes: InstalledRoutes | undefined;

function reset(): void {
  resetHearingStoreForTests();
  useCameraStore.setState({ active: false, indicatorCorner: 'tr' });
  useScreenStore.setState({ active: false });
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
  setShowSpeechMicLabel(true);
  localStorage.clear();
}

/** Renders with the hearing state the vessel answers, and waits until that answer is applied. */
async function renderWith(answer: { status?: number; body: unknown }, status: string): Promise<void> {
  routes = installRoutes({ [STATE]: answer, ...SNAPSHOT_ROUTES });
  installSnapshot();
  render(<HearingStatus />);
  // Testing Library's waitFor, not Vitest's: it lets React apply the awaited answer outside `act` without a warning.
  await waitFor(() => expect(useHearingStore.getState().status).toBe(status));
  expect(routes.callsTo(STATE).length, 'premise: the hearing state was read').toBeGreaterThan(0);
}

const setSpeech = (speech: Parameters<ReturnType<typeof useHearingStore.getState>['setSpeech']>[0]): void => {
  act(() => { useHearingStore.getState().setSpeech(speech); });
};
const line = (): string | null => screen.queryByTestId('speech-mic')?.textContent ?? null;

/** The value a reloaded page would start with. */
async function afterReload(): Promise<boolean> {
  vi.resetModules();
  return (await import('../speechMicLabel')).getShowSpeechMicLabel();
}

beforeEach(() => {
  reset();
  vi.mocked(startHearingLink).mockReset().mockReturnValue(vi.fn());
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  const installed = routes;
  routes = undefined;
  reset();
  uninstallRoutes(installed);
});

describe('AD-1435 the speech-mic line and its switch', () => {
  it('L1 on by default; off hides both normal lines at once, with the region and its inset', async () => {
    await renderWith({ status: 503, body: fixtures.hearingUnavailable503 }, 'unavailable');
    expect(getShowSpeechMicLabel()).toBe(true);
    setSpeech(ARMED);
    expect(line()).toBe('Speech mic: Microphone (Brio)');
    expect(getInsets().hearing ?? null).not.toBeNull();

    act(() => { setShowSpeechMicLabel(false); });
    expect(line()).toBeNull();
    expect(screen.queryByTestId('hearing-status')).toBeNull();
    expect(getInsets().hearing ?? null).toBeNull();
    setSpeech({ ...ARMED, armed: false });
    expect(screen.queryByTestId('hearing-status')).toBeNull();

    act(() => { setShowSpeechMicLabel(true); });
    expect(line()).toBe('Speech mic: off');
  });

  it('L2 the choice survives a reload, and only an explicit off hides', async () => {
    setShowSpeechMicLabel(false);
    expect(localStorage.getItem(SHOW_SPEECH_MIC_LABEL_KEY)).toBe('0');
    expect(await afterReload()).toBe(false);
    setShowSpeechMicLabel(true);
    expect(localStorage.getItem(SHOW_SPEECH_MIC_LABEL_KEY)).toBeNull();
    expect(await afterReload()).toBe(true);
    localStorage.setItem(SHOW_SPEECH_MIC_LABEL_KEY, 'garbage');
    expect(await afterReload()).toBe(true);
  });

  it('L3 a browser that refuses storage shows the line, and the choice still applies to this page', async () => {
    const refused = new Error('refused');
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const write = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw refused; });
    setShowSpeechMicLabel(false);
    expect(write).toHaveBeenCalledWith(SHOW_SPEECH_MIC_LABEL_KEY, '0');
    expect(getShowSpeechMicLabel()).toBe(false);
    expect(warn.mock.calls).toEqual([[expect.stringContaining(`${SHOW_SPEECH_MIC_LABEL_KEY} could not be saved`), refused]]);
    const read = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw refused; });
    expect(await afterReload()).toBe(true);
    expect(read).toHaveBeenCalledWith(SHOW_SPEECH_MIC_LABEL_KEY);
    expect(warn.mock.calls.slice(1)).toEqual([[expect.stringContaining(`${SHOW_SPEECH_MIC_LABEL_KEY} could not be read`), refused]]);
  });

  it('L4 a refusal still shows with the switch off', async () => {
    setShowSpeechMicLabel(false);
    await renderWith({ status: 503, body: fixtures.hearingUnavailable503 }, 'unavailable');
    setSpeech({ ...ARMED, armed: false, refusal: { kind: 'unchecked', label: 'Microphone (Brio)' } });
    expect(screen.getByRole('alert').textContent).toContain('Speech capture not armed');
  });

  it('L5 a hearing row still shows with the switch off, without the line', async () => {
    setShowSpeechMicLabel(false);
    await renderWith({ body: fixtures.hearingState }, 'ready');
    setSpeech(ARMED);
    expect(screen.getByTestId(`hearing-state-${ID}`).textContent).toContain('Ezri');
    expect(line()).toBeNull();
  });

  it('L6 the listening indicator still shows with the switch off', async () => {
    setShowSpeechMicLabel(false);
    const state = clone(fixtures.hearingState);
    Object.assign(state.agents[0], { listening: true, listen_id: 'listen-9' });
    await renderWith({ body: state }, 'ready');
    setSpeech(ARMED);
    expect(screen.getByRole('status', { name: /listening: ezri/i })).toBeTruthy();
    expect(line()).toBeNull();
  });

  it('L7 a hearing problem still shows with the switch off', async () => {
    setShowSpeechMicLabel(false);
    await renderWith({ status: 500, body: {} }, 'error');
    setSpeech(ARMED);
    expect(screen.getByTestId('hearing-problem').textContent).toBe('Could not read the hearing state from the vessel.');
    expect(line()).toBeNull();
  });

  it('L8 a hearing notice still shows with the switch off', async () => {
    setShowSpeechMicLabel(false);
    await renderWith({ body: fixtures.hearingState }, 'ready');
    setSpeech(ARMED);
    act(() => { useHearingStore.setState({ notice: { [ID]: 'Still muted: the unmute was not saved.' } }); });
    expect(screen.getByTestId(`hearing-notice-${ID}`).textContent).toBe('Still muted: the unmute was not saved.');
    expect(line()).toBeNull();
  });
});
```

**T2 (new file `ui/src/components/bridge/__tests__/BridgeEnvironment.micLabel.ad1435.test.tsx`):** (M1)

```tsx
/** AD-1435 (#2260), across the seam: the real switch, the real corner block, the real voice-activity loop and its
 *  guard. Fakes: the browser's microphone and the voice-activity model, as in BridgeEnvironment.mic.bf1022.test.tsx. */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../../../audio/soundEngine', () => ({
  soundEngine: { initialized: true, init: vi.fn(), setMuted: vi.fn(), setVolume: vi.fn(), volume: 0.5 },
}));
vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getServerVoiceCatalogue: vi.fn(async () => null),
  getAvailableVoices: vi.fn(() => []),
  setPreferredVoiceName: vi.fn(),
  getCurrentVoiceName: vi.fn(() => 'Default'),
  speakResponse: vi.fn(),
}));
vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: vi.fn(() => () => {}) }));

import * as silero from '../../../audio/silero-vad';
import { getSpeechMicStatus } from '../../../audio/speechMicDevice';
import { speechMicGuard } from '../../../audio/speechMicGuard';
import { _resetPcmSubscribers, startVoiceActivity, stopVoiceActivity } from '../../../audio/voiceActivity';
import { resetHearingStoreForTests } from '../../../store/useHearingStore';
import HearingStatus from '../../perception/HearingStatus';
import { BridgeEnvironment } from '../BridgeEnvironment';

class FakeTrack extends EventTarget {
  readonly label = 'Microphone A';
  readyState = 'live';
  stop = vi.fn(() => { this.readyState = 'ended'; });
  getSettings = (): Record<string, unknown> => ({ channelCount: 1 });
}

class FakeMediaDevices extends EventTarget {
  track = new FakeTrack();
  getUserMedia = vi.fn(async () => (
    { getTracks: () => [this.track], getAudioTracks: () => [this.track] } as unknown as MediaStream));
  enumerateDevices = vi.fn(async () => [{ kind: 'audioinput', deviceId: 'id-a', groupId: 'g', label: 'Microphone A' }]);
}

let devices: FakeMediaDevices;

async function settle(): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(0); });
}
const micSwitch = (): HTMLElement => screen.getByRole('switch', { name: 'Show speech mic status' });
const line = (): string | null => screen.queryByTestId('speech-mic')?.textContent ?? null;

async function renderBoth(): Promise<void> {
  render(<><HearingStatus /><BridgeEnvironment /></>);
  await settle();
  // useHearingLifecycle -> useHearingStore.load
  expect(vi.mocked(fetch).mock.calls.map(([url]) => String(url))).toEqual(['/api/hearing/state']);
}

beforeEach(() => {
  vi.useFakeTimers();
  stopVoiceActivity();
  _resetPcmSubscribers();
  resetHearingStoreForTests();
  localStorage.clear();
  devices = new FakeMediaDevices();
  Object.defineProperty(window.navigator, 'mediaDevices', { configurable: true, value: devices });
  vi.stubGlobal('fetch', vi.fn(async () => Response.json({ detail: 'Not Found' }, { status: 404 })));
  vi.spyOn(silero, 'createVadSession').mockImplementation(async () => ({ score: async () => 0, destroy: vi.fn() }));
});

afterEach(() => {
  const toggle = screen.queryByRole('switch', { name: 'Show speech mic status' });
  if (toggle?.getAttribute('aria-checked') === 'false') fireEvent.click(toggle); // the module's value outlives a case
  cleanup();
  stopVoiceActivity();
  _resetPcmSubscribers();
  resetHearingStoreForTests();
  localStorage.clear();
  Reflect.deleteProperty(window.navigator, 'mediaDevices');
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('AD-1435 the switch in Bridge, Environment', () => {
  it('B1 with the loop running, the switch hides and shows the corner line and the loop stays as it is', async () => {
    await renderBoth();
    await act(async () => {
      void startVoiceActivity({ guard: speechMicGuard }); // as App.tsx arms it
      await vi.advanceTimersByTimeAsync(0);
    });
    await settle();
    expect(getSpeechMicStatus()).toEqual({ state: 'open', label: 'Microphone A', missingChoice: null });
    expect(line()).toBe('Speech mic: Microphone A');
    expect(micSwitch().getAttribute('aria-checked')).toBe('true');

    for (const [checked, text] of [['false', null], ['true', 'Speech mic: Microphone A']] as const) {
      fireEvent.click(micSwitch());
      await settle();
      expect(micSwitch().getAttribute('aria-checked')).toBe(checked);
      expect(line()).toBe(text);
      expect(devices.getUserMedia).toHaveBeenCalledTimes(1);
      expect(devices.track.stop).not.toHaveBeenCalled();
      expect(getSpeechMicStatus().state).toBe('open');
    }
  });

  it('B2 with no loop, the switch does not arm one', async () => {
    await renderBoth();
    for (const checked of ['false', 'true']) {
      fireEvent.click(micSwitch());
      await settle();
      expect(micSwitch().getAttribute('aria-checked')).toBe(checked);
    }
    expect(devices.getUserMedia).not.toHaveBeenCalled();
    expect(getSpeechMicStatus().state).toBe('off');
  });
});
```

If the hearing read's exact URL carries a query on the base, `renderBoth`'s premise fails on its first line; use the URL that run prints and report it.

## 5. Enumeration

| What | Search | Result |
|---|---|---|
| Readers of the speech line in `HearingStatus.tsx` | read `:163`, `:179`, `:214-220` | the selector, the early return and the render; the last two now read `speechLine`, which is derived from the selector's value |
| Tests that count the Environment switches | the search of section 15 | `BridgeEnvironmentFeed.ad1202.test.tsx` (base line 189) and `ui/e2e/ad1202-bridge-stations.spec.ts` (base lines 267, 324, 405) |
| Tests that render `HearingStatus` | `rg -l "HearingStatus'" ui/src -g "*.test.tsx"` | `voiceActivity.ownership`, `CameraLiveIndicator.inset.ad1308s3c`, `HearingStatus.edges.ad1308s3c`, `HearingStatus.inset.ad1308s2b`, `HearingStatus`, `ad1378Labels`, `layoutCrossing.ad1308s3c`. The search also finds `App.unload.bf1126`, which mocks it (`:43`) and is not in Run B |
| Tests that render `BridgeEnvironment` | `rg -l "BridgeEnvironment'" ui/src -g "*.test.tsx"` | `BridgeEnvironment.mic.bf1022`, `BridgeEnvironmentFeed.ad1202`, `src/__tests__/BridgeEnvironment` |
| Source scans of `BridgeEnvironment.tsx` | `grep -rn "BridgeEnvironment.tsx" ui/src -g "*.test.ts"` | `convertedAreas.guard.test.ts` (raw controls; the new row uses `Toggle`), `tokens.test.ts` (a comment) |

## 6. Mutation table

Each `old` is one line and occurs once in its file at stage `final`.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | SL | `    return localStorage.getItem(SHOW_SPEECH_MIC_LABEL_KEY) !== '0';` | `    return localStorage.getItem(SHOW_SPEECH_MIC_LABEL_KEY) === null;` | L2 |
| 2 | SL | `    return true; // Tier-2: an unreadable choice shows the line` | `    return false; // Tier-2: an unreadable choice shows the line` | L3 |
| 3 | SL | `  shown = show;` | (none) | L1, L3, B1 |
| 4 | SL | `    else localStorage.setItem(SHOW_SPEECH_MIC_LABEL_KEY, '0');` | (none) | L2, L3 |
| 5 | SL | `  for (const listener of [...listeners]) listener();` | (none) | L1, B1 |
| 6 | HS | `  const speechLine = speech !== null && (speech.refusal !== null \|\| showLabel) ? speech : null;` | `  const speechLine = speech !== null && showLabel ? speech : null;` | L4 |
| 7 | HS | `  if (entries.length === 0 && problem === null && speechLine === null) return null;` | `  if (entries.length === 0 && problem === null && speech === null) return null;` | L1 |
| 8 | BE | `            onCheckedChange={setShowSpeechMicLabel}` | `            onCheckedChange={() => {}}` | B1, B2 |
| 9 | BE | `            onCheckedChange={setShowSpeechMicLabel}` | `            onCheckedChange={(show) => { setShowSpeechMicLabel(show); requestSpeechMicReopen(); }}` | B1 |
| 10 | SL | `    console.warn('[hearing] AD-1435: hxi_show_speech_mic_status could not be read; the default applies (the line is shown).', err);` | (none) | L3 |
| 11 | SL | `    console.warn('[hearing] AD-1435: hxi_show_speech_mic_status could not be saved; the choice holds until this page is reloaded.', err);` | (none) | L3 |

**No row for:** the glyph, the title text and the comments.

Row 9 is the claim "the switch does not touch the loop". If it survives, or any other row does, report it to the Architect.

## 7. Milestones

Apply blocks byte for byte. No `git stash`. Stage by path.

| Run | Files | Largest |
|---|---|---|
| A | T1, T2, T3, `BridgeEnvironment.mic.bf1022`, `src/__tests__/BridgeEnvironment` | `BridgeEnvironmentFeed.ad1202` |
| B | the seven `HearingStatus` files of section 5, `convertedAreas.guard`, `tokens` | `HearingStatus` |

| Step | Do | Oracle |
|---|---|---|
| Base runs | A without T1 and T2, and B, on the base | all pass; record the `not wrapped in act` counts |
| M1 | T1, T2, T3, T4; Run A | T1 does not load; B1, B2 and T3's edited case are red. T4 is not in Run A: the orchestrator runs it (section 12) |
| M2 | SL, HS, BE; Runs A and B; `tsc -b` | all pass |
| Campaign | the orchestrator, section 6 | all 11 rows killed |
| M3 | tracking, section 11 | ledger check exits 0 |

**Warning lines:** no change from the base's counts expected in any existing file. T1 and T2 are expected to print no `not wrapped in act` line (T1 waits with Testing Library's `waitFor`; T2 advances its timers inside `act`) and no AD-1435 warning (L3 captures its two). This is by reading: if a line prints, report it with its case.

## 8. What does not change

- The voice-activity loop, its guard, the microphone choice, calls and press-to-talk.
- The hearing rows, the listening indicator, problems, notices and refusals.
- `App.tsx` as a file. It is the one place that renders `HearingStatus` (`:154`), so the choice shows there.
- `CompactApp.tsx`: it renders no hearing state and no corner label (it only calls `useHearingLifecycle`, `:58-59`), so there is nothing to hide.

## 9. Follow-ups

- **Recorded, not built (P2, injected-only):** `setShowSpeechMicLabel` calls its listeners without a guard, so a listener that throws would keep the later ones from hearing of the choice. The only listeners are React's `useSyncExternalStore` subscriptions in HS and BE, and no supported path was found in which one throws. Repair, owed when a listener of another kind is added: the guarded loop of `speechMicDevice.ts:88-94`, with a test that a later listener still runs.

## 10. Review brief

1. With the switch off, only the two normal lines are gone.
2. With nothing else to show, no region renders and no `hearing` inset is published.
3. A missing, unreadable or unknown stored value shows the line; a refused read or write logs one warning.
4. No code path from the switch reaches `voiceActivity.ts`.

## 11. Tracking

- **Build notes:** append to this prompt.
- **PROGRESS.md:** a top entry: `**AD-1435 (<date>), #2260 -- a switch in Bridge, Environment hides the "Speech mic" label; speech detection, refusals and hearing indicators are unchanged.**`
- **DECISIONS.md**, under `## Era V`, ASCII: `### AD-1435 -- the speech mic label can be hidden per browser; it is shown by default and the switch never hides a refusal (<date>, #2260)`. Check: `grep -c -F "### AD-1435 -- " DECISIONS.md` prints 1.
- `gen_ad_ledger.py` without `--online`, then `--check` exits 0.
- A comment on #2260 with what was built.

## 12. PR text and checks

- One PR and one gate with AD-1434, by the Captain's direction of 2026-12-24 ("please take #2261 ... in your next batch, together with #2260"). The two changes share no file and neither depends on the other; the direction is the reason for the pairing, not a coupling. The orchestrator records it on #2260 and #2261 before the push.
- Title, body ending, pre-push scan and merge check are in AD-1434's section 12. The body ends with `Refs #2261` and `Refs #2260`, with no closing line.
- UI only: the Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R); no vessel restart.

**Orchestrator, in Chromium:**

- With the label as the block's only content, in each corner, switch it off: the label goes and what had made room for it (the Bridge, the Navigate list) takes the space back; reload: still hidden.
- `ui/e2e/ad1202-bridge-stations.spec.ts` with T4 applied, on base and candidate. On the base its two edited cases are red (`every 1b control is at least 24x24 and keeps the intended face`; `Environment: switches, range and select are named and operable`). On the candidate both are green, and no other case differs from the base.
- `ui/e2e/ad1308s3c-layout.spec.ts` on base and candidate: no case differs. It asserts nothing about the label or the switch.

**The Captain:** in the main HXI window: Bridge, Environment, "Show speech mic status" off. The normal corner label goes at once and is still hidden after a reload, and speech detection works as before. A notice that the speech microphone was refused would still show.

## 13. Acceptance criteria

- [ ] The switch on (the default) and off, and surviving a reload, are covered (L1, L2).
- [ ] A refusal, a hearing row and the listening indicator still render with it off (L4, L5, L6).
- [ ] The switch neither arms nor stops the loop (B1, B2).
- [ ] A refused storage read or write logs one warning and degrades as section 2 says (L3).
- [ ] T4's two edited cases are red on the base and green on the candidate, in Chromium.
- [ ] All 11 campaign rows are killed; Runs A and B, `tsc -b` and the whole UI suite pass; the broad gate is green with a receipt.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- **Internal:** BF-1022 (a per-browser choice with a guarded read and write, applied at once) is the pattern for the module. Its storage failures are silent, so the warnings follow BF-1025's `conversationTuning.ts`, a per-browser setting that logs and degrades. AD-1378 made the label a privacy indicator, which is why it is shown by default. No external search: this is ProbOS-specific plumbing.
- **Blind spots:** a hidden label must not hide a refusal (rule 3, L4); a hidden region must give its space back (rule 4, L1). The browser's own microphone indicator is unaffected and keeps showing that a microphone is in use.

## 15. Verified Against Codebase (2026-12-24, base `940915860`)

```
HearingStatus.tsx:163   const speech = useHearingStore((s) => s.speech);
HearingStatus.tsx:169   useInsetProducer('hearing', ... () => [regionRef.current]);
HearingStatus.tsx:179   if (entries.length === 0 && problem === null && speech === null) return null;
HearingStatus.tsx:214   {speech !== null && (speech.refusal !== null ? (
BridgeEnvironment.tsx:219-254   the Speech microphone field
BridgeEnvironment.tsx:256       {/* AD-705: wake-word loop toggle. Default OFF ...
speechMicGuard.ts:114   useHearingStore.getState().setSpeech({ label, channelCount, armed: ..., refusal });
speechMicDevice.ts:33   loadSpeechMicChoice (Tier-2 read of hxi_speech_mic_device)
speechMicDevice.ts:88-94   the guarded listener loop
conversationTuning.ts:38, :56   console.warn on a refused read and a refused write
App.tsx:154             <HearingStatus />   (the only render outside tests)
CompactApp.tsx:58-59    renders no hearing state; calls useHearingLifecycle()
ad1202-bridge-stations.spec.ts:267, :324, :404-405   the three counts of 4 and the name list
vitest.config.ts:15     exclude: [...configDefaults.exclude, 'e2e/**']
```

`BridgeEnvironmentFeed.ad1202.test.tsx` was read on the base itself: the title is at line 184 and the count at line 189.

### Absence Verified

```
CLAIM: only T3's and T4's files count the Environment switches
RUN:   search ui/src and ui/e2e (*.ts, *.tsx) for  ByRole\('switch'\)|=== 'switch'|role="switch"|four switches
FOUND: BridgeEnvironmentFeed.ad1202.test.tsx:184, :189 (title and count: T3)
       ad1202-bridge-stations.spec.ts:267, :324, :405 (counts: T4); :332, :457, :526 (scans, no fixed count)
       ad1202-bridge-shell.spec.ts:442 (a scan, no fixed count)
       CapabilityPanel.inspect.ad1312s1a.test.tsx:84 (another panel, expects none)
       Toggle.tsx, Toggle.test.tsx (the primitive and its own tests)
HOLDS: yes
```

## Build notes

Written at M3 on 2026-12-24 (the host's local date; the clock times below are UTC) from the branch `feat/ad-1434-1435-call-status-and-the-speech-mic-label-switch-20261224` (the code is `410acf826`, one commit over the tests `3a197af15`, which sits over `98a7d5fdd`, AD-1434's contract, which sits over this contract `4cf9966f1`, revision 1; all over `267615180`, main after pull request #2263 (BF-1130) merged), the Builders' file work and the orchestrator's own runs. The branch carries two changes by the Captain's direction of 2026-12-24 ("please take #2261 ... in your next batch, together with #2260"), one pull request and one gate; AD-1434 is the other change, shares no file with this one, and is not described here. Counts are section 4's and section 6's (10 new test instances in 2 new files, T1 with 8 and T2 with 2; 5 edit blocks in 2 existing test files; 11 mutation rows; 17 blocks in all: 9 production edit blocks, 5 test edit blocks and 3 new files); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-24 (wave 9 of the HXI queue: the consult `w22-w9`, one call for both changes, 20:35:54 to 20:55:03Z by the stamps of its files), written against `refs/review/w9-base` (`940915860`) and revised once (revision 1). The build took two review rounds of the contract and one review of the built candidate: round 1 `NOT READY` with seven findings (two P2 and four P3 of ordinary reach, one P2 injected-only), round 2 (the delta) `READY` with no finding, and the candidate review `READY`, no finding; each with `Size findings: 0` (Review).

### What was built

- `4cf9966f1` AD-1435: the build prompt (a switch in Bridge, Environment hides the normal "Speech mic" label and does not change speech detection) (c0; 720 lines; revision 1; 21:41:18Z)
- `3a197af15` AD-1435: tests for the switch that hides the speech mic label (red on the base; M1; 4 test-side files, 276 insertions and 6 deletions; 23:52:52Z)
- `410acf826` AD-1435: a switch in Bridge, Environment hides the speech mic label, and speech detection does not change (M2; 3 production files, 72 insertions and 6 deletions; 23:53:10Z)

The commit messages are `msg-c0-ad1435.txt`, `commit-ad1435-m1.msg.txt` and `commit-ad1435-m2.msg.txt`. `git diff --shortstat 267615180 410acf826 -- ui` prints 7 files changed, 348 insertions and 12 deletions, which is the staged change that the candidate review read (7 files, 348 and 12). `git diff --name-only 267615180 410acf826` lists those 7 files, this contract and AD-1434's contract, and nothing else.

The contract's header names `940915860` (BF-1132's c0) as its base, and the branch sits on main `267615180`. `940915860` is not an ancestor of `267615180` (`git merge-base --is-ancestor` exits 1), but `git rev-parse 940915860:ui 267615180:ui` prints the same tree id twice, so the base blobs of the 7 files are the same at both. The c0 message records the orchestrator's check in a clean tree at `267615180`: the 17 blocks each apply once, the 11 rows' `old` texts each occur once, and the emitted files' sha256 equal those of the same check against `940915860` (0 differences). The committed contract (blob `5b8f2dd381f1a19cd21996906dc88b0fd8498d14`, 34,817 bytes) equals the saved revision 1 (`prompt-ad1435.md`) by `git hash-object --path=`.

What each production file does (the contract's section 3):

- `speechMicLabel.ts` (SL, new, 38 lines) holds the choice: a boolean kept under `hxi_show_speech_mic_status`, on by default, where only the stored string `0` means off (a missing, unreadable or other value shows the line, because the line is a privacy indicator). `setShowSpeechMicLabel` sets the page's value at once, stores `0` (off) or removes the key (on), and iterates its subscribers without a guard (see "Findings recorded"); `getShowSpeechMicLabel` and `subscribeShowSpeechMicLabel` serve `useSyncExternalStore`. A refused read logs one warning that names the key and says the default applies; a refused write logs one warning that says the choice holds until the page is reloaded. The module imports nothing.
- `HearingStatus.tsx` (HS, 11 insertions and 6 deletions) reads the choice and derives `speechLine`: the speech state when it holds a refusal or the choice is on, and null otherwise; the early return and the render use it. So off removes the two normal lines (`Speech mic: <name>` and `Speech mic: off`) and nothing else; the hearing rows, the listening indicator, problems and notices keep their conditions. With nothing left, the component returns null, so no region renders and `useInsetProducer` publishes nothing for it, as before.
- `BridgeEnvironment.tsx` (BE, 23 insertions): a fifth `Toggle`, "Show speech mic status", in its own row between the Speech microphone field and the Wake-word toggle, wired to `setShowSpeechMicLabel` only. Its title says "(does not change speech detection)" in both states; the glyph is a microphone, struck through when off.

Unchanged, as the contract's section 8 lists: the voice-activity loop, its guard, the microphone choice, calls and press-to-talk; the hearing rows, indicator, problems, notices and refusals; `App.tsx` as a file; and `CompactApp.tsx`, which renders no hearing state and no corner label. `<HearingStatus` is rendered by one production file, `App.tsx:154`, and `<BridgeEnvironment` by one, `bridge/stations.tsx:205` (a search of `*.tsx` under `ui/src` when these notes were drafted; the other matches are test files). No route, config key, store field or server file changes.

What each case proves (the contract's section 4). T1, `HearingStatus.micLabel.ad1435.test.tsx` (new, 154 lines, 8 cases), renders the real `HearingStatus` with its routes answered through `ad1378Routes`, which fails the case on any other request: **L1** on by default, and off hides both normal lines at once, with the region and its `hearing` inset; **L2** the choice survives a reload (a fresh module import) and only an explicit off hides (a stored `garbage` shows); **L3** a browser that refuses storage keeps the choice for the page and logs one warning on the refused write and one on the refused read, each with the original error; **L4** a speech refusal still shows, as an alert, with the switch off; **L5 to L8** a hearing row, the listening indicator, a hearing problem and a hearing notice each still show with it off, and the line does not. T2, `BridgeEnvironment.micLabel.ad1435.test.tsx` (new, 115 lines, 2 cases), renders the real corner block and Environment station together, with the microphone and the voice-activity model faked: **B1** starts the real loop with the real guard, flips the switch off and on, and checks that the corner line goes and returns while `getUserMedia` stays at one call, the track is not stopped and the status stays `open`; **B2** flips the switch with no loop and checks that it arms none. T3 has one case of `BridgeEnvironmentFeed.ad1202.test.tsx` edited (the group's switches are five; its title now says "four store switches"). T4, `ui/e2e/ad1202-bridge-stations.spec.ts`, has its three counts of four made five and its name list gains "Show speech mic status"; Vitest excludes `e2e/**`, so T4 runs only in Chromium.

The seven files, by `Get-FileHash` (sha256) in the branch work tree at `410acf826` (clean) against the oracle `oracle-w9a2\hashes.json`, `stages.final`: 7 of 7 equal (the four test-side files hash the same at stage `tests` and at stage `final`). The base column is the oracle's `base` map (the working-tree CRLF file) with the committed blob's bytes at `267615180`; the working tree is CRLF and the blobs LF (`git ls-files --eol`: `i/lf w/crlf`).

| File | At the base | At `410acf826` (sha256 of the working-tree file; its bytes; the committed blob's id and bytes) |
|---|---|---|
| `speechMicLabel.ts` (SL, new) | none | `7F6FF0718554758060BBB877438B18FD32851E6822114782694E7B8E84B3BE63` (1,517 bytes; blob `4638361aa`, 1,479) |
| `HearingStatus.tsx` (HS) | `0DC9394221212645BABDB872990E9A763A58DF6CFAC9AA9C48E90D13DCB438BB` (blob 10,118) | `54FDDDD8C63C3B58835EA6BF50C1231173AA5BFB1A54963EB78FE8BDC24554E3` (10,850 bytes; blob `240053f4b`, 10,622) |
| `BridgeEnvironment.tsx` (BE) | `846CB0C7C82B9DB70972A84F695BA88E5E149FB7850F7B4EA28A692380858048` (blob 14,067) | `F471305908396AE53311388D47DC7BB006B03ABC6BB1DD0E44FC15664A6F2255` (15,774 bytes; blob `f878d56a3`, 15,442) |
| `HearingStatus.micLabel.ad1435.test.tsx` (T1, new) | none | `B7A83A68DB063C62762D68423E2B6BEB50A15C885A23AF00A1978E4F76E0E790` (7,337 bytes; blob `7b180926f`, 7,183) |
| `BridgeEnvironment.micLabel.ad1435.test.tsx` (T2, new) | none | `4A6D1AD6FA081B59A2C8F4F6DFF3833BB7D5E178D1EAE1322E8FD08B2E15B4A2` (5,112 bytes; blob `3954fb1ee`, 4,997) |
| `BridgeEnvironmentFeed.ad1202.test.tsx` (T3) | `FBE648D694BEBDFA5D2486820E2C25665125AE91D1794E2D9191783602D2A8C5` (blob 26,570) | `989B637408026E33FCAFE4773522036B84AA3438F07FC8D16FD6911C5EC43BEF` (27,236 bytes; blob `9ae3cca07`, 26,687) |
| `ad1202-bridge-stations.spec.ts` (T4) | `508DE1C453410E916008B2A4F19BACFA53145048698F58D105FC8B581A9CBB3E` (blob 30,383) | `94EEEB0222D431869D53BE3B443E9355E0D4DBDF52A6E6A7DEBE27DF03C1D163` (30,984 bytes; blob `899a09406`, 30,409) |

### Red first (M1) and the focused set (M2)

The Vitest runs were made by the orchestrator, one at a time, through `tools\vitest_guarded.ps1` (one worker, a 1,024 MB tree cap, at most 12 files and 290 s): the base and red-first runs through `tools\measure_base_runs.ps1` (`run-w9-base.ps1` and `run-w9-red.ps1`; logs `w9-base.run.log` and `w9-red.run.log`; summaries under `w9-prep\`) and the green runs through `run-w9-green.ps1` with `--reporter=verbose` (log `w9-green.run.log`). Each run's own log is under `C:\Users\seang\AppData\Local\Temp\hxi-capped`, and the start charge of the five is 40.7% to 42.3% in `vitest-guarded.csv` (bound 85%). The time in each row is the run's UTC end time. Run A is T3, `BridgeEnvironment.mic.bf1022.test.tsx`, `src/__tests__/BridgeEnvironment.test.tsx` and, once they exist, T1 and T2 (5 files); Run B is the seven `HearingStatus` consumers of the contract's section 5, `convertedAreas.guard` and `tokens` (9 files).

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run A on the base (`runA-base-ad1435`, 21.9 s, peak 436 MB; without T1 and T2) (ended 23:09:08Z) | work tree `speech-hxi-f143` at `267615180`, clean (0 overlays) | 3 | 21 passed; 7 lines with `not wrapped in act` |
| Run B on the base (`runB-base-ad1435`, 25.5 s, peak 425 MB) (ended 23:09:41Z) | work tree `speech-hxi-f143` at `267615180`, clean | 9 | 183 passed; 8 such lines |
| Red first (`red-A-ad1435`, 25.4 s, peak 442 MB; T1, T2 and T3 over the base's production files, Run A's 5 files) (ended 23:14:55Z) | work tree `speech-hxi-f143` at `267615180`, the 3 test files laid over it (each hash equal to the oracle's); restored after the run (0 changes left) | 5 | 3 failed, 20 passed (23; exit 1); 3 test files failed and 2 passed; 8 such lines |
| Run A with the change (`green-A-ad1435`, 20.8 s, peak 446 MB) (ended 23:18:40Z) | scratch tree `speech-hxi-f141` at HEAD `267615180` with the 7 files of the candidate in place (`git status --porcelain`: 7 changed or new files) | 5 | 31 passed (the base's 21, T1's 8 and T2's 2); 7 such lines |
| Run B with the change (`green-B-ad1435`, 26.6 s, peak 423 MB) (ended 23:19:13Z) | scratch tree `speech-hxi-f141`, as above | 9 | 183 passed; 8 such lines |

The red run's 3 failures are the ones the contract's section 4 table names: T1 does not load (`Failed to resolve import "../speechMicLabel"`, so its 8 cases did not run); B1 and B2 fail at `Unable to find an accessible element with the role "switch" and name "Show speech mic status"`; and T3's edited case fails at the count, `to have a length of 5 but got 4`. The other 20 cases pass. The red run prints 8 `not wrapped in act` lines against the base's 7: the first line of its stderr log is in T3's edited case (`four store switches in a group named Environment`, the start of its title), for which the base run prints none, and the other 7 are the base's; the cause was not examined. With the change the stderr of Run A is byte-identical to the base's (sha256 `321DDC02FEDC904B6906FFA9C88B14814AE0967AF713AB945902CF7A1E5E2283`, 4,109 bytes, 7 such lines) and so is Run B's (`D5E208BE4561C1FA58B848085B6D1558A92AC845F4C592CD8BB96FA6D409F888`, 4,278 bytes, 8 such lines), so T1 and T2 print no `not wrapped in act` line and no AD-1435 warning, as the contract's section 7 expected, and no existing file's count changed. Peaks were 423 to 446 MB against the 1,024 MB cap.

### Campaign of record

The orchestrator's runner `tools\run_rows_w9.py` (the wave-9 copy of the BF-1128 runner: a row counts as killed only when each case its cell names fails, one failing instance of an id being enough; the run must be complete, its stderr log found and no timeout; the baseline needs exit 0), one guarded run per row through `vitest_guarded.ps1` (one worker, a 1,024 MB tree cap and 290 s; a row runs the test file of its killers once: T1 alone for rows 1, 2, 4, 6, 7, 10 and 11, T2 alone for rows 8 and 9, and both for rows 3 and 5, as the baseline does), the file restored and hashed after each run, on the scratch tree `speech-hxi-f141` with the candidate's 7 files in place, not beside a gate (the console's first line reads `beside: False`; the start charge of the 12 runs is 39.3% to 42.1% in `vitest-guarded.csv`) (23:25:59Z to 23:27:47Z on 2026-12-24, the console's start and end lines; record `campaign-ad1435.json`, console `w9-campaign-1435.run.log`, spec `rows-ad1435.json`, oracle `oracle-w9a2\hashes.json`). 12 runs, one at a time: the BASE (T1 and T2) passed 10 of 10, and each of the 11 rows of section 6 was killed by every case its cell names; 0 restore failures (`restored True` in all 12 lines), and no run timed out or reported an unhandled error (the console's last line reads `12 runs; restore failures: 0; runs not as expected: []`). Each row run took 3.7 s to 6.0 s, the baseline 7.0 s, and the highest peak was 408 MB (the baseline's; the rows' peaks run from 337 to 401 MB).

The 11 rows are the contract's section 6 (SL rows 1 to 5, 10 and 11; HS rows 6 and 7; BE rows 8 and 9), each a one-line scratch edit of the file the row names; their `old` text occurs once in the emitted file (the c0 message). Row 9 is the contract's claim that the switch does not touch the loop (the toggle also reopens the microphone): B1 kills it. Rows 10 and 11 remove the read warning and the write warning: L3 kills both. 22 failed instances in all; 7 rows fail one case. **Row 3 and row 5 fail more cases than their cell names:** row 3 (the setter no longer sets the page's value) names L1, L3 and B1 and fails B2, L5, L6, L7 and L8 as well, and row 5 (the listeners are not told) names L1 and B1 and fails B2 as well; by reading, those cases each set the choice, or flip the switch, and expect the screen to follow. The table is `campaign-table-ad1435.md`, made from the record by `tools\campaign_table_w9.py` (12 records; problems: 0): one row per run, with the cases that failed (the named killer in bold).

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline: T1 and T2 (the new test files)) | none | 10 passed (10) | none |
| 1 | `ui/src/components/perception/speechMicLabel.ts` | L2 | 1 failed, 7 passed (8) | **L2** |
| 2 | `ui/src/components/perception/speechMicLabel.ts` | L3 | 1 failed, 7 passed (8) | **L3** |
| 3 | `ui/src/components/perception/speechMicLabel.ts` | L1, L3, B1 | 8 failed, 2 passed (10) | **B1**, B2, **L1**, **L3**, L5, L6, L7, L8 |
| 4 | `ui/src/components/perception/speechMicLabel.ts` | L2, L3 | 2 failed, 6 passed (8) | **L2**, **L3** |
| 5 | `ui/src/components/perception/speechMicLabel.ts` | L1, B1 | 3 failed, 7 passed (10) | **B1**, B2, **L1** |
| 6 | `ui/src/components/perception/HearingStatus.tsx` | L4 | 1 failed, 7 passed (8) | **L4** |
| 7 | `ui/src/components/perception/HearingStatus.tsx` | L1 | 1 failed, 7 passed (8) | **L1** |
| 8 | `ui/src/components/bridge/BridgeEnvironment.tsx` | B1, B2 | 2 failed, 0 passed (2) | **B1**, **B2** |
| 9 | `ui/src/components/bridge/BridgeEnvironment.tsx` | B1 | 1 failed, 1 passed (2) | **B1** |
| 10 | `ui/src/components/perception/speechMicLabel.ts` | L3 | 1 failed, 7 passed (8) | **L3** |
| 11 | `ui/src/components/perception/speechMicLabel.ts` | L3 | 1 failed, 7 passed (8) | **L3** |

### Type check, the whole UI suite and the browser

- `npx tsc -b`: exit 0 in 24.3 s through `tools\tsc_guarded.ps1` (milestone `w9-1435`, label `tsc-w9-1435`; the wrapper's defaults, a 2,048 MB tree cap and 300 s, the call's arguments not being saved; peak 1,469 MB; the start charge read 40.9% and the highest charge 45.3%; the row of `tsc-guarded.csv` is stamped 2026-12-24 23:39:59 UTC and the run started at 23:39:35Z by `treewalk.csv`; `tsc-w9-1435-20261224-163935.out.txt` and its `.err.txt` under `C:\Users\seang\AppData\Local\Temp\hxi-capped` are both empty). The run was over the staged candidate in `D:\ProbOS-worktrees\speech-hxi-f141`, whose 7 files equal the committed ones (sha256, 7 of 7, above); the row names the milestone and the label, not the tree, and no console of the run was saved, so the tree is the orchestrator's statement. The M2 commit message records the same result.
- **The whole UI suite, two shards, on the branch tree before the second merge of main:** both shards passed, one worker each, through the orchestrator's runner (`run_suite_bf1089.ps1`, which also compares the live archive file before and after) under `suite_beside.ps1`, beside the other lane's broad gate `ad1390-s01` (one guarded Vitest process, the runner's own 2,560 MB tree cap and 900 s wall, and the wrapper's watcher on that gate's guard log with a 1,700 MB limit; the START note is comment `8053969516` on #2173 and the END note `8054514940`; the guard log never warned), on the branch tree `speech-hxi-f142` at HEAD `3ae6e34fa`, which holds both changes of the pair (the `ui/` tree `c3fe2a3f162368b37a1af69323bff7471def988a`, which the first merge of `origin/main`, at `3c85daf08`, left as it was, the merged changes touching nothing under `ui/`; the second merge, described next, does change it): shard 1 of 2 293 files and 3,677 tests passed in 773.6 s by the runner's report (Vitest's own duration 764.29 s; peak 1,368 MB by the runner and 1,537 MB by the wrapper's samples of the whole process tree; 02:54:28Z to 03:07:25Z on 2026-12-25) and shard 2 of 2 293 files, 3,449 tests passed and 1 skipped in 680.3 s (Vitest 672.54 s; peak 1,485 MB and 1,659 MB; 03:07:26Z to 03:18:50Z); together all 586 test files under `ui/src` (a count by name of the `.test.ts`, `.test.tsx`, `.spec.ts` and `.spec.tsx` files made with `git ls-files` after the runs) and 7,126 tests passed with 1 skipped (the base's 580 files and 7,077 tests passed with 1 skipped, in the Build notes of BF-1130, plus the six new files and 49 new cases of the two changes: this change's 2 files and 10 cases and AD-1434's 4 files and 39); the live archive file was unchanged each time. A first attempt at this chain, with no gate running (`run-w9-measure.ps1`, 02:36Z), was stopped by the orchestrator at 02:39:40Z when the other lane's pre-start note named its quiet period: its `tsc -b` of the merged branch tree (exit 0 in 30.6 s, peak 1,374 MB; the row `w9-cand` of `tsc-guarded.csv`) stands as the type check of the merged tree, and the shard it had started, after about 2.5 minutes, was discarded.
- **The second merge of main (BF-1132).** After the runs above, main moved by one pull request: #2266 (BF-1132, the Personnel and Profile writes send the page's crew-scope token), merge commit `138cdf167528edd7f8481cec32d524f80935a508`. It was merged into the branch as `2864fffa418daf60c3cf6403d4869f494006eb84`, before the documents commits (`git merge-tree` reported it clean; no conflict, because this branch had added no tracker entry yet). Against `3c85daf08`, the first merge's main, it changes 23 files: 18 under `ui/` (the Personnel panels, `AgentProfilePanel.tsx`, `CapabilityPanel.tsx`, `ProfileHealthTab.tsx`, `accessDraft.ts` and their tests: 10 production files and 8 test files), BF-1132's build prompt, PROGRESS.md, DECISIONS.md and the ledger pair. None of those 23 paths is one of the 18 that the branch changed against the same base before the documents commits (16 under `ui/` and the two contracts). The merge does change the `ui/` tree, from `c3fe2a3f162368b37a1af69323bff7471def988a` to `6e24214a31e813b8b47325ec5fc97a904169c1ab`, so **the type check, the two whole-suite shards and the Chromium runs described here are of the tree before this merge**, and the documents commits leave the merged `ui/` tree as it is. The merged tree's own evidence is in the pull request text (a type check of the merged tree and a Vitest run of every test that imports a file either side changed, made after the merge) and in CI's `ui-tests` job, which runs `npm run test` (the whole suite) and `npm run build` on the pull request's merge ref.
- **A real browser.** The orchestrator's Chromium runs of the contract's section 12, "Orchestrator, in Chromium", on the base and on the candidate: with the label as the block's only content, in each corner, the switch turned off (the label goes, what had made room for it takes the space back, and it stays hidden after a reload); `ui/e2e/ad1202-bridge-stations.spec.ts` with T4 applied (on the base its two edited cases, `every 1b control is at least 24x24 and keeps the intended face` and `Environment: switches, range and select are named and operable`, are expected red; on the candidate both are expected green and no other case differs from the base); and `ui/e2e/ad1308s3c-layout.spec.ts` (no case expected to differ, since it asserts nothing about the label or the switch): The runs were one Playwright process at a time through `playwright_beside.ps1` (it stops the run above 3,800 MB, after 12 minutes or at a new warning of the watched gate's guard log, and never did), in the lab tree `speech-hxi-lab1312s3`, whose `ui/src` and `ui/e2e` were made equal to the tree under test by `sync_lab_s4.ps1` (it proves every file by SHA-1): the candidate at HEAD `c4ddab86c` (980 and 51 files; the `ui/` tree `c3fe2a3f162368b37a1af69323bff7471def988a`, the tree before the second merge of `origin/main`) and the base, main `267615180` (971 and 51 files; the `ui/` tree `f883a084ef4c54231e1e9c91a552f5b9519e160b`), the base lab holding this change's `ad1202-bridge-stations.spec.ts` (T4 applied; sha256 beginning `94EEEB0222D4`). The application's API requests were answered inside the browser (stubs) and the isolation helper let the page's own assets through to the lab's dev server (`ui/e2e/_helpers.ts`); it records no denied and no escaped request, socket or browser error in any of the ten probe tests. **The label alone in each corner:** a probe of the orchestrator's own, `ad1435-probe.spec.ts` (829 lines; sha256 beginning `8BDF7A48E7DB`; a lab file, not part of the change), 10 tests in two projects (390x844 and 1440x900): a premise test and one test per corner, on port 5234. On the candidate (run `ad1435-cand`, started 01:04:50Z on 2026-12-25, 81 s by the wrapper (Playwright's own report is 1.3 minutes, inside it), peak 2,501 MB of the process tree; the START note is comment `8051558044` on #2173) all 10 passed. The line is the block's only content (the region's box equals the label's, 280.4 x 22 px, its one child is the `speech-mic` line, and the published `hearing` inset equals the box). What made room for it, reference to shown: at 390 px in the top corners the Bridge's scroll area top 47 to 74 px (its height 734 to 707), the Navigate list top 40 to 74 and the room top 44 to 74 (its height 800 to 770); in the bottom corners the Bridge footer bottom 844 to 806 and its scroll bottom 781 to 743, the room bottom 844 to 806 and the composer 801 to 763; at 1440 px the room only at top-left (top 44 to 74) and bottom-left (bottom 900 to 862, composer 891 to 853), and the Bridge too at top-right (scroll top 47 to 74) and bottom-right (footer bottom 900 to 862). The Bridge launcher did not move in any state. Off by Space on the focused switch: `aria-checked` false, the key `hxi_show_speech_mic_status` stored as `'0'`, and the line, its region and the inset gone while the speech slot still holds the armed microphone; every measured box equals the reference (the largest difference 0.000 px over 56 numbers at 390 px and 44 at 1440 px, against a tolerance of 0.5). After a reload the line stays hidden with the switch off and the Bridge and launcher equal the reference; switched on again, the same line text returns, the inset returns, the key is removed and every box is where it was when the line first showed. The "Speech mic: off" line shows with the switch on and is gone with it off. A refusal (a stubbed two-channel microphone) still shows with the switch off, as one line with `role="alert"`, and displaces more (a 46 px block: the Bridge's scroll top 47 to 98 and the room top 44 to 98 in both top corners at 390 px and at top-right at 1440 px, the room top alone at top-left at 1440 px; 62 px up for the Bridge footer's bottom and the room's bottom in both bottom corners at 390 px and at bottom-right at 1440 px, the room's bottom alone at bottom-left at 1440 px); replaced by an armed microphone it is hidden again and the Bridge equals the reference. I opened frames `w1440-br-shown` and `w1440-br-hidden` and `w390-tr-shown`, `w390-tr-hidden` and `w390-tr-refusal` in `chromium-w9\ad1435`: the label at the corner, the Environment group with the fifth switch focused and no label, and the amber refusal. **Control:** on the base the probe's premise test fails at its first premise in both projects (the Environment group holds one switch named "Show speech mic status": expected count 1, received 0; run `ad1435-base-p0`, 02:18:50Z to 02:19:52Z, 62 s). **Marginal and not reached:** at 390 px in the top-right and bottom-right corners the Navigate list meets the block by only 90.4 px, because the line is 47 characters (a microphone name under about 18 characters would clear it); at 1440 px the Bridge does not meet the block at the left corners, and the Navigate list does not exist; the voice-activity loop and the microphone are not run (the slot is filled by the real `speechMicGuard.check` fed a stub one- or two-channel stream, so only the multichannel refusal is exercised, not `hearing_input`, `unchecked` or `not_understood`), and the camera and screen indicators and the storage-refusal warnings are not covered (jsdom covers the warnings). **`ad1202-bridge-stations.spec.ts` with T4 applied:** on the candidate all 20 cases passed (run `w9-ad1202-cand`, started 00:56:24Z, 63 s, peak 2,202 MB, with the other lane's finished gate guard log as the watcher input because no gate was running); on the base the two edited cases, `every 1b control is at least 24x24 and keeps the intended face` and `Environment: switches, range and select are named and operable`, failed in each of the four projects (8 failed) and the other three cases passed in each (12 passed; run `w9-ad1202-base`, started 02:11:52Z beside this lane's gate `hxi-bf1132`, 159 s, peak 2,289 MB): so no other case differs. **`ad1308s3c-layout.spec.ts`:** 26 passed and 2 skipped on the candidate (run `w9-s3c-cand`, started 00:57:27Z, 102 s, peak 2,407 MB) and 26 passed and 2 skipped on the base (run `w9-s3c-base`, started 02:14:32Z, 114 s, peak 2,704 MB). A first attempt at the base runs in a scratch tree whose `node_modules` is a junction was stopped by the orchestrator after 9 minutes because every page was blank (the dev server served the junction's files by `/@fs/` paths, which the isolation refuses); its results were discarded and the runs above were taken in the lab, which has its own `node_modules`.
- **Reach.** Ordinary: the main HXI window (`App.tsx`) shows the corner's "Speech mic" lines unless the Captain turns "Show speech mic status" off in Bridge, Environment; the choice is per browser and applies at once in the page, and another open tab reads it at its next reload. A refusal still shows, and speech detection is not changed (the module imports nothing and the switch only calls its setter: the candidate review's search; B1, B2 and row 9). Validated in jsdom (the cases fake the microphone and the voice-activity model, so real capture was not exercised), with the Chromium result in the paragraph above; live reach was not measured, and the Captain's live check (the contract's section 12: the switch off, the corner label goes at once and is still hidden after a reload, and speech detection works as before) is his to run after he rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R; no vessel restart).

### Review

Each review is a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders, `claude-sonnet-5.5`, and from the Architect, `claude-opus-5-6`), read-only, by reading and searches: two of the contract and one of the built candidate. Each report's header, or the brief of this change, holds its agent id and its seconds.

- **The design and draft** (the Architect, one read-only consult for both changes, call `w22-w9`; `claude-opus-5-6`, effort high, exit 4 because 9 read commands were denied, and the answer stands; request of 15,776 bytes, answer `architect-wave22-w9.out.txt` of 128,148 bytes): a small module holds the choice, `HearingStatus` drops only the two normal lines, and a `Toggle` row follows the microphone picker (the rejected alternatives are in the DECISIONS entry). `scripts/ad_ceiling.py` printed ceiling AD-1433, and AD-1434 and AD-1435 were claimed on #2173 (comment `8046146693`, 20:56:53Z). The saved draft is `prompt-ad1435.r0.md` (29,145 bytes, 655 lines; 14 blocks and 9 mutation rows; saved 20:56:01Z).
- **Round 1** (the whole contract, revision 0; brief `review-ad1435-contract-brief.md`, report `review-ad1435-contract-report.md` saved at 21:22:38Z; agent `b7db83ac-fd0c-4f7a-82c1-465e0a99c5bd`, 840 s): `NOT READY`, seven findings, `Size findings: 0`. 1 (P2, ordinary): two existing Playwright cases still expected four switches (`ui/e2e/ad1202-bridge-stations.spec.ts` at base lines 267, 324 and 405), and the contract forbade `ui/e2e/` changes. 2 (P2, ordinary; section 12): the pairing with AD-1434 had no documented qualifying coupling under the batching rule. 3 (P3, ordinary; T1): it awaited the hearing read with Vitest's `waitFor` outside `act`, which was expected to print `not wrapped in act` warnings. 4 (P3, ordinary; BE-E3): the title said "speech detection stays on" when detection can be off. 5 (P3, ordinary; section 8): `CompactApp` does not render `HearingStatus`, so the contract promised a presentation path it did not build. 6 (P3, ordinary; SL): the read and write catches swallowed storage failures silently. 7 (P2, injected-only; SL): a listener that throws would keep later listeners from hearing of the choice. Of its nine properties four held, four held in part, and one (that the enumeration of consumers was complete) did not hold: it is finding 1.
- **The Architect's revision 1** (`w22-w9-ad1435-rev1`, 21:23:38 to 21:27:51Z by its console file `consult-w22-w9-ad1435-rev1.console.txt`, `claude-opus-5-6`, effort high, exit 4 because 4 commands were denied; request `architect-wave22-w9-ad1435-rev1.req.md`, answer `architect-wave22-w9-ad1435-rev1.out.txt`; all seven findings accepted, 35 exact-text patches applied mechanically, each OLD text once; the saved result `prompt-ad1435.md`): 1 repaired (T4's three edit blocks, annotated M1, and the spec in the contract's scope and its section 12 checks). 2 kept: the batching rule is the Captain's own, so his explicit direction is a valid exception, and section 12 now cites it and asks the orchestrator to record it on #2260 and #2261. 3 repaired (T1 uses Testing Library's `waitFor`, which turns the `act` environment off while it awaits; section 7 still expects no warning and asks for a report of one). 4 adopted in both states ("does not change speech detection"). 5 text only (no renderer added). 6 repaired (a contextual `console.warn` on a refused read and on a refused write, L3 capturing both, and rows 10 and 11). 7 recorded in section 9. The counts went from 14 to 17 blocks and from 9 to 11 rows.
- **Round 2, the delta** (revision 1 against revision 0; brief `review-ad1435-contract-r1-brief.md`, report `review-ad1435-contract-r1-report.md` saved at 21:37:30Z; agent `3afe984f-6c08-4d6e-b304-13190c169604`, 469 s): `READY`, no finding, `Size findings: 0`. Its six properties held: the seven decisions of round 1 are in the revised text; T4 and the other switch consumers (the wider enumeration found fixed Environment counts only in T3 and T4); L3 and the warning isolation; the waiting semantics (`@testing-library/react` 16.3.2); the counts (17 blocks, 8 and 2 cases, 11 rows); and the scope. It retained section 9's follow-up as injected-only, not a regression.
- **The built candidate** (the staged change in `speech-hxi-f141` on HEAD `267615180`, 7 files, 348 insertions and 12 deletions, index tree `d2e25c355acf7634f13053bac521bcea95f3040e`, before M1 and M2 were committed in `speech-hxi-f142`; brief `review-ad1435-candidate-brief.md`, report `review-ad1435-candidate-report.md` saved at 23:52:06Z; agent `800d9020-05ed-470b-8837-728e1a901a6e`, 427 s as the docs brief gives it): `READY`, `Size findings: 0`, no finding. The report holds nine properties, all holding: only the two normal lines disappear; empty output releases the region and its inset; the stored-value and failure semantics; the switch cannot change speech detection (the new module has no imports; a UI-wide enumeration of its identifiers found the module, `HearingStatus`, `BridgeEnvironment` and T1 only); the subscriptions; the fifth-switch consumers (fixed counts only in T3 and T4); the production reach and the other importers of `HearingStatus`; the test premises; and the scope (exactly the 7 files, no unused binding). It ran no test, build, mutation, browser or server; its list of what it did not verify (keyboard behaviour, computed geometry, live capture, the supplied hashes, warning counts and the red-first and mutation results) is in the report.
- **The checks of the draft before any build** (the orchestrator, by command; not a review): the 17 blocks each apply once and the 11 rows' `old` texts each occur once (`check_blocks_w9.py`, the c0 message).

### Departures

None from the contract's blocks: the 7 files equal the oracle's stage final. Two Builders (fresh `claude-sonnet-5.5` agents, one phase each: M1, the test-side files, `builder-ad1435-m1-brief.md` (15,274 bytes), agent `ee6ed65e-70a0-4dce-a96b-55a72485119e`; M2, the production blocks, `builder-ad1435-m2-brief.md` (16,575 bytes), agent `edb8cec1-63f3-47f0-bca9-bda262b24632`) worked in the scratch tree `speech-hxi-f141`, and the files were copied into the branch tree by `tools\copy_verified.ps1` after their sha256 equalled the oracle's. The Builders' own reports were not saved as files, so what these notes say of their work comes from the saved records and from commands run when the notes were drafted.

Departures of the process. First, every focused Vitest, campaign and type-check run of this change was made by the orchestrator, none by the Builders; the Chromium probe was written and run by a Builder (`claude-sonnet-5.5`) in a host window the orchestrator opened, and the existing specs' runs were the orchestrator's. Second, the host was shared with the main lane: the START note of this window (its draft file is stamped 23:08:26Z) says the other lane's gate `vision1` had ended at 22:33Z, that the host read about 38% committed, and that a `pytest` over `tests/test_ad1346_*` and two Architect consults of the other lane were running; the runs went through `vitest_guarded.ps1`, one at a time, not through a beside-a-gate wrapper, and no later record of a gate in the window was read. Third, the pairing with AD-1434 in one pull request and one gate is the Captain's direction, not a coupling, as the contract's section 12 says. Fourth, the committed contract is 178 bytes longer than the text round 2 read (its brief names 34,639 bytes; the saved file and the committed blob are 34,817, stamped 21:40:00Z, after round 2's report at 21:37:30Z); the emitted files hash the same in the two oracles, and the likely difference is the committed `Revised by` line, which names round 2's verdict; the two texts were not compared.

### Findings recorded

- **Nothing from the candidate review is left to file:** it returned no finding. The findings of round 1 (seven) were repaired or recorded by the Architect (Review), and round 2 returned none.
- **Recorded, not built (the contract's section 9; P2, injected-only; none filed as a new issue here):** `setShowSpeechMicLabel` calls its listeners without a guard, so a listener that throws would keep the later ones from hearing of the choice. The only listeners are React's `useSyncExternalStore` subscriptions in `HearingStatus` and `BridgeEnvironment`, and no supported path was found in which one throws (round 1 found no ordinarily throwing production callback). Repair, owed when a listener of another kind is added: the guarded loop of `speechMicDevice.ts:88-94`, with a test that a later listener still runs.
- **Open for the Captain:** #2260 stays open for his live check, so the pull request says `Refs #2260` and carries no closing line.
- **The number.** AD-1435 was allocated by the Architect in the consult `w22-w9` after `scripts/ad_ceiling.py` (ceiling AD-1433), claimed on #2173 (comment `8046146693`) and recorded on #2260 (plan comment `8046895599`, 21:30:12Z). It is a capability, so no BF number is involved.
- **Stated limits** (the contract's sections 2, 8, 9 and 14): the switch hides the label only; the choice is per browser and another open tab reads it at its next reload; a browser that refuses storage keeps the choice until the page is reloaded and logs one warning for each refused read or write; the real-capture path is not in the cases (they fake the microphone and the voice-activity model); and external prior art was not searched, because this is ProbOS-specific plumbing that follows BF-1022's per-browser choice and BF-1025's `conversationTuning.ts` warnings (section 14).
