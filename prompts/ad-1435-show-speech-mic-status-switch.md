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
