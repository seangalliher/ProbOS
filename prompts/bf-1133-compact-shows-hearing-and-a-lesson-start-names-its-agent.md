# BF-1133 and BF-1134: Compact shows the hearing block, and a lesson-start answer is checked for its crew member

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-25

- **Status:** ready for a contract review
- **Dependencies:** none. Base: main plus AD-1364 S1 (#2270). S1 touches none of this batch's production, test and hearing-document files. It did add entries to `DECISIONS.md` and `PROGRESS.md` and regenerate the two ledger files; this batch's tracker blocks go above S1's entries (section 11)
- **Anchored on:** #1990 (rows UH-F5, UH-F22, UH-F25; documentation for UH-F8 and UH-F15)
- **Estimated tests:** 12 new test runs (11 new cases, one of them run twice), one existing case replaced; net +11
- **Save as:** `prompts/bf-1133-compact-shows-hearing-and-a-lesson-start-names-its-agent.md`

## 0. Scope

| Key | File | Blocks | Part |
|---|---|---|---|
| CA | `ui/src/CompactApp.tsx` | CA-E1 to CA-E3 | BF-1133 |
| HS | `ui/src/components/perception/HearingStatus.tsx` | HS-E1 to HS-E5 | BF-1133 |
| HL | `ui/src/components/perception/useHearingLifecycle.ts` | HL-E1 (comment) | BF-1133 |
| LK | `ui/src/audio/hearingLink.ts` | LK-E1 (comment) | BF-1133 |
| ML | `ui/src/components/perception/speechMicLabel.ts` | ML-E1 (comment) | BF-1133 |
| LA | `ui/src/components/profile/lessons/lessonsApi.ts` | LA-E1 to LA-E3 | BF-1134 |
| LS | `ui/src/components/profile/lessons/LessonStart.tsx` | LS-E1 | BF-1134 |
| HD | `docs/architecture/hearing.md` | HD-E1 | documents |

UI and documentation only. Nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist` or `ui/e2e/`.

## 1. Problem

**BF-1133 (UH-F5; #2034 F77).** Compact arms the same speech microphone as the full HXI, with the same guard (`CompactApp.tsx:142`), but renders no hearing state (`:58`). There the Captain cannot see that a crew member is listening, cannot mute her, and is not told when the guard refuses his microphone.

**BF-1134 (UH-F22, UH-F25).** A lesson-start answer is applied without comparing its crew member with the one the lesson was started for (`lessonsApi.ts:392`, `LessonStart.tsx:70-74`). And when the vessel answered but the answer was not understood, the tab does not read the status again (`LessonStart.tsx:77-79`), so a lesson that did start would stay unseen until an event or a later read. 
**Reach of BF-1134.** UH-F22 is injected-only: the vessel does not answer a start for another crew member. UH-F25 is reached by an injected answer that is not understood, and also by a success answer whose body is cut off on the way: `readJson` reads that body as null (`crewScopeFetch.ts:36-42`), and `postRoute` calls it not understood (`lessonsApi.ts:361-364`). That is an ordinary transport failure, and rare.

## 2. Solution

### BF-1133

1. `HearingStatus` takes `placement?: 'corner' | 'flow'`. The default, `corner`, is today's behaviour.
2. `flow` is a strip where it is mounted: a wrapping row in the page's column. It has no fixed position, no z-index, no `data-corner`, it publishes no inset, and it has no scroll box.
3. Both placements show the same rows, texts, buttons and alerts, and return nothing when there is nothing to show.
4. Compact mounts it once, between the title bar and the chat surface, outside the crew-member condition, so it also shows before Yeo is online.
5. Compact's own `useHearingLifecycle()` call is removed. `HearingStatus` calls the hook above its early return, and Compact mounts it without a condition, so the lifecycle runs once, also while nothing shows.

**Limits.** The chat moves down by the strip's height when the strip appears, and again when a listen starts or ends; the newest message may then need a scroll. A single unbroken word wider than the window would be cut. The sidebar's menus and the project dialogs can cover the strip while they are open. The switch "Show speech mic status" (AD-1435) now also applies to Compact, for the same browser.

**A change the Captain sees at rest.** The shipped configuration turns the speech loop on (`config/system.yaml:1804`). So Compact shows `Speech mic: <name>` once the browser has opened the microphone, also with hearing off. That switch hides it.

### BF-1134

6. A start answer is understood only when its snapshot's `agent_id` equals the id the lesson was started for. Otherwise nothing of it is applied, and the form says "The vessel's answer was not understood."
7. After an answer that was not understood (the vessel answered, with any success status) the tab reads the lesson status again, as it already does after 409 `lesson_in_progress`. A failure to obtain an HTTP response (`kind: 'error'` with `status: null`) does not cause another read.

After that read:

| The status reports | What shows |
|---|---|
| her open lesson | it replaces the form |
| another member's open lesson | it is named under the form, the alert stays, and Start is disabled |
| no open lesson | the alert stays, and Start is enabled under its ordinary conditions: it stays disabled while her hearing is muted, with no thread, or while a start is pending (`LessonStart.tsx:57`) |
| lessons are off, or she is no longer listed | the Lessons view goes, and the form and its alert with it (`AgentProfilePanel.tsx:460-470`, `:897-899`) |

The first three rows hold while the Lessons view is available: lessons are enabled and the status lists her.

### Rejected

- **The corner block as it is:** in a 480 px window it covers the title bar button or the chat.
- **A component for Compact:** a second copy of the texts and the mute control.
- **A scroll box or a `max-height`:** an indicator that is scrolled away is hidden.
- **Reserved space when idle:** it takes chat height for nothing.
- **Both lifecycle calls:** two reads and two playback signals.
- **Comparing the agent in `LessonStart` or in `readStartAnswer`:** the API layer already compares for lesson actions (BF-1098), and `readStartAnswer` does not know the requested id.
- **Reading again after a failure to obtain an HTTP response (`kind: 'error'` with `status: null`):** nothing says the vessel answered.
- **Clearing the alert after the re-read:** with no lesson open it is the only account of what happened.

## 3. The change

### CA

**CA-E1** (M2)

```
<<<<<<< SEARCH
import { useHearingLifecycle } from './components/perception/useHearingLifecycle';
=======
import HearingStatus from './components/perception/HearingStatus';
>>>>>>> REPLACE
```

**CA-E2** (M2)

```
<<<<<<< SEARCH
  useWebSocket();
  // AD-1378 S1-H: the compact root renders no hearing state, but its speech mic needs the same lifecycle.
  useHearingLifecycle();
=======
  useWebSocket();
>>>>>>> REPLACE
```

**CA-E3** (M2)

```
<<<<<<< SEARCH
      {/* Chat surface — sidebar (left) + chat (right) fill the rest of the window. */}
=======
      {/* BF-1133 (#1990): the hearing block, as a strip above the chat. It has no condition here, so it shows before
          Yeo is online, and the hearing lifecycle it runs is there whenever this root arms the speech mic. */}
      <HearingStatus placement="flow" />

      {/* Chat surface — sidebar (left) + chat (right) fill the rest of the window. */}
>>>>>>> REPLACE
```

### HS

**HS-E1** (M2)

```
<<<<<<< SEARCH
 * speech microphone opened. Every state shown is the server's: a GET, an event, or the answer to a
 * mute route. 503 `hearing_unavailable` (hearing disabled) hides the hearing block entirely. */
=======
 * speech microphone opened. The mute state in the hearing rows, and the listening indicator, are the vessel's:
 * a GET, an event, or the answer to a mute route. The speech microphone line and its refusal are the browser's own,
 * from the speech-mic guard (`speechMicGuard.ts`), not the vessel's.
 * 503 `hearing_unavailable` (hearing disabled) hides the hearing rows; the speech line can stay.
 *
 * Compact mounts it in the `flow` placement (BF-1133): a strip in the page's column, with the same rows. There it has no
 * corner and publishes no rect, because nothing beside it is covered. */
>>>>>>> REPLACE
```

**HS-E2** (M2)

```
<<<<<<< SEARCH
function placement(corner: IndicatorCorner, offset: number): CSSProperties {
=======
function cornerPlacement(corner: IndicatorCorner, offset: number): CSSProperties {
>>>>>>> REPLACE
```

**HS-E3** (M2)

```
<<<<<<< SEARCH
export default function HearingStatus() {
=======
/** BF-1133: the `flow` placement. No scroll box: an indicator that is scrolled away is hidden. */
const FLOW_STYLE: CSSProperties = {
  flex: '0 0 auto',
  display: 'flex',
  flexWrap: 'wrap',
  alignItems: 'flex-start',
  gap: 6,
  padding: '6px 12px',
  borderBottom: '1px solid rgba(240, 176, 96, 0.15)',
};

interface HearingStatusProps {
  /** `corner` (the default): fixed in the camera's corner. `flow`: a strip where it is mounted. */
  placement?: 'corner' | 'flow';
}

export default function HearingStatus({ placement = 'corner' }: HearingStatusProps) {
  const flow = placement === 'flow';
>>>>>>> REPLACE
```

**HS-E4** (M2)

```
<<<<<<< SEARCH
  // Above the early return below, so every render reaches it.
  useInsetProducer('hearing', corner === 'tl' || corner === 'tr' ? 'top' : 'bottom', () => [regionRef.current]);
=======
  // Above the early return below, so every render reaches it. In `flow` it publishes nothing.
  useInsetProducer('hearing', corner === 'tl' || corner === 'tr' ? 'top' : 'bottom', () => [flow ? null : regionRef.current]);
>>>>>>> REPLACE
```

**HS-E5** (M2)

```
<<<<<<< SEARCH
      data-corner={corner}
      style={{
        position: 'fixed',
        ...placement(corner, stackOffset(corner, cameraActive, screenActive)),
=======
      data-corner={flow ? undefined : corner}
      style={flow ? FLOW_STYLE : {
        position: 'fixed',
        ...cornerPlacement(corner, stackOffset(corner, cameraActive, screenActive)),
>>>>>>> REPLACE
```

### HL, LK and ML (comments only)

**HL-E1** (M2)

```
<<<<<<< SEARCH
 * re-check and the TTS playback signal. HearingStatus (the full root) and CompactApp both call it, so the
 * safety behaviour does not depend on which root is mounted; only HearingStatus renders anything. */
=======
 * re-check and the TTS playback signal. HearingStatus calls it, also while it has nothing to show, and each root
 * that arms the speech mic mounts one HearingStatus: the full root in a corner, CompactApp in its column (BF-1133).
 * A root that called it as well would read twice and post the playback signal twice. */
>>>>>>> REPLACE
```

**LK-E1** (M2)

```
<<<<<<< SEARCH
 * (HearingStatus and the compact root both call it).
=======
 * (HearingStatus calls it, in the full root and in CompactApp).
>>>>>>> REPLACE
```

**ML-E1** (M2)

```
<<<<<<< SEARCH
/** AD-1435 (#2260): whether the corner shows the normal "Speech mic" line. Kept per browser, as the microphone
=======
/** AD-1435 (#2260): whether HearingStatus shows the normal "Speech mic" line. Kept per browser, as the microphone
>>>>>>> REPLACE
```

### LA

**LA-E1** (M3)

```
<<<<<<< SEARCH
const q = (value: string): string => encodeURIComponent(value);
=======
/** BF-1134 (#1990 UH-F22): a start answer is understood only when its snapshot names the agent the lesson was started for. */
const acceptStartFor = (agentId: string) => (body: unknown): StartAnswer | null => {
  const answer = readStartAnswer(body);
  return answer !== null && answer.snapshot.agent_id === agentId ? answer : null;
};
const q = (value: string): string => encodeURIComponent(value);
>>>>>>> REPLACE
```

**LA-E2** (M3)

```
<<<<<<< SEARCH
    { thread_id: body.thread_id, phrase_label: label, retention_check: body.retention_check },
    readStartAnswer,
=======
    { thread_id: body.thread_id, phrase_label: label, retention_check: body.retention_check },
    acceptStartFor(agentId),
>>>>>>> REPLACE
```

**LA-E3** (M3)

```
<<<<<<< SEARCH
 *  (`extra="forbid"`); the label is checked first and nothing is posted when it is refused. */
=======
 *  (`extra="forbid"`); the label is checked first and nothing is posted when it is refused. An answer whose snapshot
 *  names another agent is not understood. */
>>>>>>> REPLACE
```

### LS

**LS-E1** (M3)

```
<<<<<<< SEARCH
    if (result.kind === 'refused' && result.status === 409 && result.code === 'lesson_in_progress') {
      void useLessonsStore.getState().load();
    }
=======
    // Read the status again when the vessel answered but the answer was not understood (BF-1134, #1990 UH-F25): a lesson
    // may have started. And when it says that a lesson is open already.
    const notUnderstood = result.kind === 'error' && result.status !== null;
    const alreadyOpen = result.kind === 'refused' && result.status === 409 && result.code === 'lesson_in_progress';
    if (notUnderstood || alreadyOpen) void useLessonsStore.getState().load();
>>>>>>> REPLACE
```

### HD

**HD-E1** (M4)

```
<<<<<<< SEARCH
### If your interface shows the microphone and the instrument as one stereo device
=======
### Where the hearing block shows

- **The full HXI** shows it over the page, in the camera's corner.
- **Compact** (the tray window, or `#compact` in a browser) shows it as a strip between the title bar and the chat (BF-1133, `CompactApp.hearing.test.tsx`). The rows, the Mute and Unmute buttons, the listening indicator, the notices and the speech line are the same. It takes its height from the chat, so the chat moves down when it appears. It has no scroll box, because an indicator that is scrolled away is hidden.
- **The mobile shell** shows no hearing block. It also does not start the always-on speech loop: `startVoiceActivity` is called from `App.tsx` and `CompactApp.tsx` only.

In both places the switch "Show speech mic status" (Bridge, Environment; kept per browser) hides only the normal line `Speech mic: ...`. A refusal still shows.

### Two limits of the browser's own speech functions

**The guard does not see the browser's speech recognizer.** `ui/src/audio/speechInput.ts` uses the browser's `SpeechRecognition`, which opens its own microphone. The page gives it no device and is told of none, so the guard refuses nothing there, also while hearing is enabled. Three things use it: the wake word, the microphone button of the command bar, and press-to-talk in a chat when it uses the browser's recognizer. If the browser's default microphone is the instrument's input, the recognizer can transcribe the instrument. ProbOS does not refuse it: without knowing the device, the only possible refusal is "whenever hearing is enabled", and that would take the wake word and press-to-talk from the Captain while he plays (S-1). **Set the browser's default microphone to the speech microphone.**

**The browser's own voice can overlap the start of a listen.** While she listens, new spoken replies wait (`ui/src/audio/speechHold.ts`). For the browser's voice that wait is applied before `speechSynthesis.speak()`. Between that call and the first sound there is no hold, so a listen that begins in that moment can overlap the first sound. `cancel()` would drop the reply, and whether `pause()` holds an utterance that has not started was not verified. The vessel's own voices do not have this gap.

### If your interface shows the microphone and the instrument as one stereo device
>>>>>>> REPLACE
```

`docs/architecture/lessons.md` does not change: it does not describe how the HXI checks a start answer.

## 4. Tests

| Key | File | Part |
|---|---|---|
| T1 | `ui/src/__tests__/CompactApp.hearing.test.tsx` (replaced) | BF-1133 |
| TP | `ui/src/components/perception/__tests__/HearingStatus.placement.bf1133.test.tsx` (new) | BF-1133 |
| T2 | `ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx` (T2-E1) | BF-1134 |

- stage `tests` = T1, TP, T2-E1

**One existing case is replaced, and why.** `the_compact_root_renders_no_hearing_state` pinned the deferral that AD-1378 S1-H recorded as its follow-up F3. That was a gap, not a rule, and UH-F5 ends it. What stays true of it, that hearing off with no speech line shows no region, is C-4. The other three cases of the file keep their names and assertions. They wait with Testing Library's `waitFor`, because the page now has a mounted reader of the hearing store.

| Case | Proves | On the base |
|---|---|---|
| `the_compact_root_reads_hearing_on_mount_and_after_a_repair` | one read at mount, one per repair | passes |
| `the_compact_root_stops_speech_when_hearing_now_names_its_device` | the re-check runs in Compact | passes |
| `the_compact_root_posts_the_tts_signal` | exactly one lifecycle: one speech listener, one post | passes (Compact's own call) |
| C-1 | from the guard Compact passes to `startVoiceActivity` to the refusal text on the page, with Yeo online | red: no region |
| C-2 | the listening indicator | red: no indicator |
| C-3 | Mute posts and the row follows the answer | red: no button |
| C-4 | hearing off and no speech line: no region | passes: a guard |
| C-5 | before a crew member is online: a strip between the title bar and the chat surface | red: no region |
| P-1 | `flow` has no position, z-index, scroll box, corner or inset, also with a live camera | red: `position` is `fixed` |
| P-2 | the default is unchanged, and an inset can be seen | passes: a guard |
| F22-S1 | an answer about another crew member is said and not applied | red: no alert |
| F25-S1 (two runs) | the status is read again, and her lesson replaces the form | red: one status read, not two |
| F25-S2 | the re-read reports no lesson: the alert stays, Start is enabled | red: one status read |
| F25-S3 | a failure to obtain an HTTP response (`kind: 'error'` with `status: null`) does not cause another read | passes: a guard |

jsdom has no layout. Where the strip lies on a real page, and that it covers nothing, is the Chromium table of section 12.

**T1 (new file `ui/src/__tests__/CompactApp.hearing.test.tsx`):** (M1; it replaces the existing file)

```tsx
/**
 * AD-1378 (#1935) S1-H, review finding F4, and BF-1133 (#1990 UH-F5): the compact root arms the same speech mic as the
 * full one, so it carries the same lifecycle (the hearing read on mount and after a repair, the speech-mic re-check and
 * the TTS playback signal) and shows the same hearing block. Everything heavy is mocked; the hearing store, the link, the
 * signal, the guard and the block are real.
 */
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { installRoutes, installSnapshot, SNAPSHOT_ROUTES, uninstallRoutes, fixtures, clone, type InstalledRoutes } from './helpers/ad1378Routes';
import { startVoiceActivity, stopVoiceActivity } from '../audio/voiceActivity';
import { resetHearingStoreForTests, useHearingStore } from '../store/useHearingStore';
import { useStore } from '../store/useStore';

const hoisted = vi.hoisted(() => ({ listeners: new Set<(event: unknown) => void>(), snapshot: null as unknown }));

vi.mock('../audio/voice', () => ({
  flushSpeechQueue: vi.fn(), getServerVoiceCatalogue: vi.fn(async () => null), setSpeechPlaybackHold: vi.fn(),
  speakResponse: vi.fn(), stripMarkdownForSpeech: (text: string) => text,
  onSpeechEvent: (listener: (event: unknown) => void) => {
    hoisted.listeners.add(listener);
    return () => { hoisted.listeners.delete(listener); };
  },
}));
vi.mock('../audio/speechInput', () => ({ isSpeechRecognitionSupported: () => false, startListening: vi.fn() }));
vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../hooks/useCameraStream', () => ({ stopCameraStream: vi.fn() }));
vi.mock('../audio/voiceActivity', () => ({
  startVoiceActivity: vi.fn(),
  stopVoiceActivity: vi.fn(),
  subscribePcm: vi.fn(() => () => {}),
}));
vi.mock('../store/useSettingsStore', () => {
  const state = () => ({ snapshot: hoisted.snapshot, loadSnapshot: async () => {} });
  return { useSettingsStore: Object.assign((sel: any) => sel(state()), { getState: state }) };
});
vi.mock('../components/profile/ProfileChatTab', () => ({ ProfileChatTab: () => null }));
vi.mock('../components/YeoStarterChips', () => ({ YeoStarterChips: () => null }));
vi.mock('../components/YeoEmptyGreeting', () => ({ YeoEmptyGreeting: () => null }));
vi.mock('../components/sidebar/ThreadSidebar', () => ({ ThreadSidebar: () => null, loadSidebarCollapsed: () => false }));
vi.mock('../components/artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));

import CompactApp from '../CompactApp';

const STATE = 'GET /api/hearing/state';
const MUTE = 'POST /api/hearing/counselor-0/mute';
const PLAYBACK = 'POST /api/audio/tts-playback';
const LABEL = 'Microphone (Brio)';

let routes: InstalledRoutes | undefined;

function reset(): void {
  hoisted.snapshot = null;
  resetHearingStoreForTests();
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0, agents: new Map() });
}

/** Renders Compact and waits until the hearing read is applied. */
async function renderCompact(status = 'ready'): Promise<void> {
  render(<CompactApp />);
  await waitFor(() => expect(useHearingStore.getState().status).toBe(status));
}

const region = (): HTMLElement => screen.getByRole('region', { name: 'Hearing' });

beforeEach(() => {
  reset();
  vi.mocked(startVoiceActivity).mockClear();
  vi.mocked(stopVoiceActivity).mockClear();
});

afterEach(() => {
  cleanup();
  hoisted.listeners.clear();
  const installed = routes;
  routes = undefined;
  reset();
  uninstallRoutes(installed);
});

describe('the compact root carries the hearing lifecycle', () => {
  it('the_compact_root_reads_hearing_on_mount_and_after_a_repair', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState }, ...SNAPSHOT_ROUTES });
    installSnapshot();
    render(<CompactApp />);
    await waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(1));
    await waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));

    act(() => { useStore.setState({ liveRepairEpoch: useStore.getState().liveRepairEpoch + 1 }); });
    await waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    await waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));

    act(() => { useStore.setState({ liveGeneration: 'c'.repeat(32) }); });
    await waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(3));
  });

  it('the_compact_root_stops_speech_when_hearing_now_names_its_device', async () => {
    const elsewhere = clone(fixtures.hearingStateLabelDiffers);
    elsewhere.input.device = 'Some other device';
    const names = clone(fixtures.hearingStateLabelDiffers);
    names.input.device = LABEL;
    routes = installRoutes({ [STATE]: [{ body: elsewhere }, { body: names }] });
    await renderCompact();
    act(() => { useHearingStore.getState().setSpeech({ label: LABEL, channelCount: 1, armed: true, refusal: null }); });
    // The mount's own stop (the vad setting is off) is not the re-check's.
    vi.mocked(stopVoiceActivity).mockClear();

    act(() => { useStore.setState({ liveRepairEpoch: 1 }); });

    await waitFor(() => expect(vi.mocked(stopVoiceActivity)).toHaveBeenCalledTimes(1));
    expect(useHearingStore.getState().speech).toEqual({
      label: LABEL, channelCount: 1, armed: false, refusal: { kind: 'hearing_input', label: LABEL },
    });
  });

  it('the_compact_root_posts_the_tts_signal', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState }, [PLAYBACK]: { status: 204 } });
    await renderCompact();
    // One lifecycle: the hearing block runs it, and the root does not run it as well (BF-1133).
    expect(hoisted.listeners.size).toBe(1);

    for (const listener of [...hoisted.listeners]) {
      listener({ type: 'start', agent_id: 'counselor-0', source: 'server', utterance_id: 7, expected_ms: 2500 });
    }

    await waitFor(() => expect(routes!.callsTo(PLAYBACK)).toHaveLength(1));
    expect(routes!.callsTo(PLAYBACK)[0].body).toEqual({
      agent_id: 'counselor-0', utterance_id: '7', state: 'start', expected_s: 2.5,
    });
  });
});

describe('BF-1133 the compact root shows the hearing block', () => {
  it('C-1 a speech mic the guard refuses is said on the page', async () => {
    const device = fixtures.hearingState.input.device;
    hoisted.snapshot = { config: { perception: { vad_engagement_enabled: true } } };
    useStore.setState({ agents: new Map([['yeo', { id: 'yeo', callsign: 'Yeo', displayName: 'Yeo' } as any]]) });
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
    await renderCompact();
    expect(vi.mocked(startVoiceActivity), 'premise: Compact arms the speech mic').toHaveBeenCalledTimes(1);
    const { guard } = vi.mocked(startVoiceActivity).mock.calls[0]![0]!;
    expect(guard, 'premise: with a guard').toBeDefined();

    // The browser opened the instrument's input.
    const stream = {
      getAudioTracks: () => [{ label: device, getSettings: () => ({ channelCount: 1 }) }],
    } as unknown as MediaStream;
    let armed: boolean | undefined;
    await act(async () => { armed = await guard!.check(stream); });
    expect(armed, 'premise: the guard refuses it').toBe(false);

    expect(within(region()).getByRole('alert').textContent).toBe(
      `Speech capture not armed: the speech path opened ${device}, which is the hearing input. `
      + "Choose your speech microphone in the browser's site settings, then reload.",
    );
  });

  it('C-2 a crew member who is listening is shown', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingStateListening } });
    await renderCompact();
    expect(screen.getByRole('status', { name: /listening: ezri/i })).toHaveTextContent('LISTENING');
  });

  it('C-3 the Captain can mute her here, and the row follows the vessel', async () => {
    const muted = clone(fixtures.hearingState);
    Object.assign(muted.agents[0], { hearing: 'muted', muted: true, mute_changed_at: '2026-12-01T18:00:05Z' });
    routes = installRoutes({ [STATE]: [{ body: fixtures.hearingState }, { body: muted }], [MUTE]: { body: fixtures.hearingMute200 } });
    await renderCompact();
    fireEvent.click(screen.getByRole('button', { name: 'Mute hearing for Ezri' }));
    expect(await screen.findByRole('button', { name: 'Unmute hearing for Ezri' })).toBeInTheDocument();
    expect(routes.callsTo(MUTE)).toHaveLength(1);
    // The store reads the state again after a mute: let that answer arrive before the page goes.
    await waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    expect(screen.getByTestId('hearing-state-counselor-0')).toHaveAttribute('data-muted', 'true');
  });

  // This replaces `the_compact_root_renders_no_hearing_state`. That case pinned the gap AD-1378 S1-H had recorded as its
  // follow-up F3, not a rule. What stays true is that a vessel with hearing off shows no hearing block.
  it('C-4 hearing off shows nothing', async () => {
    routes = installRoutes({ [STATE]: { status: 503, body: fixtures.hearingUnavailable503 } });
    await renderCompact('unavailable');
    expect(routes.callsTo(STATE).length, 'premise: the state was read').toBeGreaterThan(0);
    expect(screen.queryByRole('region', { name: 'Hearing' })).toBeNull();
  });

  it('C-5 before a crew member is online it is a strip between the title bar and the chat', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
    await renderCompact();
    expect(screen.getByText('Connecting to Yeo…'), 'premise: nobody is online').toBeInTheDocument();
    const strip = region();
    expect(within(strip).getByTestId('hearing-state-counselor-0')).toHaveTextContent('Ezri');
    expect(strip.style.position).toBe('');
    expect(strip.previousElementSibling).toContainElement(screen.getByRole('button', { name: 'FULL HXI' }));
    expect(strip.nextElementSibling).toContainElement(screen.getByTestId('compact-conversation'));
  });
});
```

**TP (new file `ui/src/components/perception/__tests__/HearingStatus.placement.bf1133.test.tsx`):** (M1)

```tsx
/** BF-1133 (#1990 UH-F5): the two placements of the hearing block. */
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { fixtures, installRoutes, uninstallRoutes, type InstalledRoutes } from '../../../__tests__/helpers/ad1378Routes';
import { startHearingLink } from '../../../audio/hearingLink';
import { useCameraStore } from '../../../store/useCameraStore';
import { resetHearingStoreForTests, useHearingStore } from '../../../store/useHearingStore';
import { useScreenStore } from '../../../store/useScreenStore';
import { useStore } from '../../../store/useStore';
import { getInsets } from '../../ui/indicatorInset';
import HearingStatus from '../HearingStatus';

vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: vi.fn() }));

let routes: InstalledRoutes | undefined;

function reset(): void {
  resetHearingStoreForTests();
  useCameraStore.setState({ active: false, indicatorCorner: 'tr' });
  useScreenStore.setState({ active: false });
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
  localStorage.clear();
}

/** Renders the block with one crew member and returns its region. */
async function renderBlock(element: React.ReactElement): Promise<HTMLElement> {
  routes = installRoutes({ 'GET /api/hearing/state': { body: fixtures.hearingState } });
  render(element);
  await waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));
  return screen.getByRole('region', { name: 'Hearing' });
}

beforeEach(() => {
  reset();
  vi.mocked(startHearingLink).mockReset().mockReturnValue(vi.fn());
});

afterEach(() => {
  cleanup();
  const installed = routes;
  routes = undefined;
  reset();
  uninstallRoutes(installed);
});

describe('BF-1133 the placement of the hearing block', () => {
  it('P-1 in the flow placement it is a wrapping strip that covers nothing, also with a live camera', async () => {
    useCameraStore.setState({ active: true, indicatorCorner: 'tr' });
    const strip = await renderBlock(<HearingStatus placement="flow" />);
    const { position, zIndex, overflow, overflowX, overflowY, maxHeight, flexWrap } = strip.style;
    expect([position, zIndex, overflow, overflowX, overflowY, maxHeight]).toEqual(['', '', '', '', '', '']);
    expect(flexWrap).toBe('wrap');
    expect(strip).not.toHaveAttribute('data-corner');
    expect(getInsets().hearing ?? null).toBeNull();
  });

  it('P-2 by default it is fixed in the corner and publishes its rect', async () => {
    const block = await renderBlock(<HearingStatus />);
    expect(block.style.position).toBe('fixed');
    expect(block.style.top).toBe('44px');
    expect(block.style.zIndex).toBe('999');
    expect(block).toHaveAttribute('data-corner', 'tr');
    expect(getInsets().hearing ?? null).not.toBeNull();
  });
});
```

If `tsc -b` refuses the `React` namespace in `renderBlock`, import `type ReactElement` from `react` and use that name; record it as a departure.

**T2-E1** (M1), in `ProfileLessonsTab.test.tsx`

```
<<<<<<< SEARCH
  it('start_is_disabled_while_the_post_is_in_flight', async () => {
=======
  it('F22-S1 a start answer about another crew member is not understood and is not applied', async () => {
    const answer = { ...clone(lf.lessonsStart200Amber), agent_id: OTHER };
    expect(isLessonSnapshot(answer), 'premise: a well-formed snapshot').toBe(true);
    const user = await openTab({ routes: { [START]: { body: answer } } });
    await typeAndStart(user, PHRASE);
    expect((await screen.findByRole('alert')).textContent).toBe("The vessel's answer was not understood.");
    expect(postsTo(START)).toHaveLength(1);
    expect(useLessonsStore.getState().lesson).toBeNull();
    expect(screen.queryByTestId('start-check')).toBeNull();
    expect(screen.queryByText(/^A lesson is open with/)).toBeNull();
    expect(startButton()).toBeEnabled();
  });

  it.each([
    ['a 200 that is not a snapshot', { ok: true }],
    ['a snapshot for another crew member', { ...clone(lf.lessonsStart200), agent_id: OTHER }],
  ])('F25-S1 after a start answer that is not understood the tab reads the status again and shows her lesson: %s', async (_name, body) => {
    const user = await openTab({ routes: { [START]: { body } } });
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    const held = heldRoute();
    routes!.route(STATUS, held.route);
    try {
      await typeAndStart(user, PHRASE);
      await waitFor(() => expect(postsTo(START)).toHaveLength(1));
      await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
      expect((await screen.findByRole('alert')).textContent).toBe("The vessel's answer was not understood.");
      expect(screen.queryByTestId('lesson-live'), 'premise: the second read has not answered').toBeNull();
    } finally {
      held.answer({ body: lf.lessonsStatusOpen });
    }
    expect(await screen.findByTestId('lesson-state')).toHaveTextContent(/^awaiting_model$/);
    expect(screen.queryByRole('button', { name: 'Start lesson' })).toBeNull();
  });

  it('F25-S2 when the second read reports no lesson the alert stays and Start can be pressed again', async () => {
    const user = await openTab({ routes: { [START]: { body: { ok: true } } } });
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    const before = useLessonsStore.getState().agents;
    await typeAndStart(user, PHRASE);
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(2));
    await waitFor(() => expect(useLessonsStore.getState().agents, 'the second answer is applied').not.toBe(before));
    expect(screen.getByRole('alert').textContent).toBe("The vessel's answer was not understood.");
    expect(startButton()).toBeEnabled();
  });

  it('F25-S3 a start that could not reach the vessel does not read the status again', async () => {
    // Her own start route fails as a refused connection does, after the call is recorded; the status route still answers.
    const user = await openTab({ routes: { [START]: () => { throw new TypeError('Failed to fetch'); } } });
    await waitFor(() => expect(routes!.callsTo(STATUS)).toHaveLength(1));
    await typeAndStart(user, PHRASE);
    expect((await screen.findByRole('alert')).textContent).toBe('Could not reach the vessel.');
    expect(postsTo(START)).toHaveLength(1);
    expect(routes!.callsTo(STATUS)).toHaveLength(1);
  });

  it('start_is_disabled_while_the_post_is_in_flight', async () => {
>>>>>>> REPLACE
```

## 5. Enumeration

| What | Search (over `ui/src`, outside `__tests__`) | Result |
|---|---|---|
| Mounts of `HearingStatus` | Grep `<HearingStatus` | `App.tsx:154`; this change adds `CompactApp.tsx` |
| Callers of the lifecycle | Grep `useHearingLifecycle()` | `CompactApp.tsx:59` (removed), `HearingStatus.tsx:154` |
| Who starts the speech loop | Grep `startVoiceActivity(` | `App.tsx:123`, `CompactApp.tsx:142`; the other hits are its definition and a comment |
| Callers of `startLesson` | Grep `startLesson(` | `LessonStart.tsx:68` |
| Mounts of `LessonStart` | Grep `<LessonStart` | `ProfileLessonsTab.tsx:214` |
| Readers of the `hearing` inset | `useInsets` | `BridgePanel`, `AgentProfilePanel`, `ShipNav`; Compact mounts none of them |

Tests that mount `CompactApp`: `CompactApp.hearing` (T1), `CompactApp.shell.ad1308s3b`, `CompactApp.sidebar-integration`, `liveToolProgress.shells`, `shellJourney.ad1308s3b`, `conversationShell.roomLinks.ad1308s3d`. The doubles of the last five answer 404 to the hearing read, so nothing renders. The exception is tests 2 and 3 of `CompactApp.sidebar-integration`: their answer has no `status`, so the block says "Could not read the hearing state from the vessel." They assert test ids and need no edit. If one goes red, answer 404 for `/api/hearing/state` in its double and record it; change no assertion.

**Why the equality of rule 6 refuses no supported start.** The tab is mounted only when the lessons status lists the id it passes (`AgentProfilePanel.tsx:460-461`). The vessel lists `agent.id` (`src/probos/routers/lessons.py:227`), starts with `agent.id` (`:346`) and stores it in the record the snapshot reads. The route also takes a certificate UUID or DID and answers the runtime id; no HXI caller sends one.

## 6. Mutation table

17 rows. Each `old` is one line and occurs once in its file at stage `final`, ignoring leading spaces. "(none)" means the line is removed. Rows 1 to 4, 6 and 7, 13 and 14, and 15 and 17 change the same line in different ways. The cases named must go red; others may too.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | CA | `      <HearingStatus placement="flow" />` | (none) | C-1, C-2, C-3, C-5, `the_compact_root_posts_the_tts_signal` |
| 2 | CA | `      <HearingStatus placement="flow" />` | `      {derivedAgentId && <HearingStatus placement="flow" />}` | C-5 |
| 3 | CA | `      <HearingStatus placement="flow" />` | `      {!derivedAgentId && <HearingStatus placement="flow" />}` | C-1 |
| 4 | CA | `      <HearingStatus placement="flow" />` | `      <HearingStatus />` | C-5 |
| 5 | CA | `    void startVoiceActivity({ guard: speechMicGuard });` | `    void startVoiceActivity({});` | C-1 |
| 6 | HS | `  useHearingLifecycle();` | `  useHearingLifecycle(); useHearingLifecycle();` | `the_compact_root_posts_the_tts_signal` |
| 7 | HS | `  useHearingLifecycle();` | (none) | `the_compact_root_posts_the_tts_signal`, `the_compact_root_reads_hearing_on_mount_and_after_a_repair` |
| 8 | HS | `      style={flow ? FLOW_STYLE : {` | `      style={{` | P-1, C-5 |
| 9 | HS | `  useInsetProducer('hearing', corner === 'tl' \|\| corner === 'tr' ? 'top' : 'bottom', () => [flow ? null : regionRef.current]);` | `  useInsetProducer('hearing', 'top', () => [regionRef.current]);` | P-1 |
| 10 | HS | `export default function HearingStatus({ placement = 'corner' }: HearingStatusProps) {` | `export default function HearingStatus({ placement = 'flow' }: HearingStatusProps) {` | P-2 |
| 11 | HS | `  flexWrap: 'wrap',` | (none) | P-1 |
| 12 | HS | `      data-corner={flow ? undefined : corner}` | `      data-corner={corner}` | P-1 |
| 13 | LA | `  return answer !== null && answer.snapshot.agent_id === agentId ? answer : null;` | `  return answer;` | F22-S1, F25-S1 (a snapshot for another crew member) |
| 14 | LA | `  return answer !== null && answer.snapshot.agent_id === agentId ? answer : null;` | `  return answer !== null && answer.snapshot.agent_id !== agentId ? answer : null;` | `start_body_exact`, `start_check_green_and_amber` |
| 15 | LS | `    const notUnderstood = result.kind === 'error' && result.status !== null;` | `    const notUnderstood = false;` | F25-S1 (both runs), F25-S2 |
| 16 | LS | `    const alreadyOpen = result.kind === 'refused' && result.status === 409 && result.code === 'lesson_in_progress';` | `    const alreadyOpen = false;` | `a_lesson_already_open_makes_the_tab_read_the_vessel_again` |
| 17 | LS | `    const notUnderstood = result.kind === 'error' && result.status !== null;` | `    const notUnderstood = result.kind === 'error';` | F25-S3 |

In row 9 the two `\|` of the `old` cell are the table's escape for `|`; the file has `||`. Row 6 stands for a root that keeps its own lifecycle call beside the block. Rows 1 to 12 are BF-1133's, 13 to 17 are BF-1134's. If a row survives, report it to the Architect; do not weaken a test.

The campaign runs once, on the candidate that holds both parts. Record the base tree and the sha256 of each production file. If BF-1134 is dropped, run rows 1 to 12 only.

## 7. Milestones

One Builder delegation for M1 to M3; about 80 tool calls expected. If M1 ends with more than 90 used, stop there and report. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

| Run | Files |
|---|---|
| A | T1, TP, T2 |
| B (11 files) | in `ui/src/components/perception/__tests__/`: `HearingStatus.test.tsx`, `HearingStatus.edges.ad1308s3c.test.tsx`, `HearingStatus.inset.ad1308s2b.test.tsx`, `HearingStatus.micLabel.ad1435.test.tsx`, `CameraLiveIndicator.inset.ad1308s3c.test.tsx`; in `ui/src/__tests__/`: `layoutCrossing.ad1308s3c.test.tsx`, `ad1378Labels.test.tsx`; in `ui/src/audio/__tests__/`: `voiceActivity.ownership.test.tsx`, `speechMicGuard.test.ts`; `ui/src/components/bridge/__tests__/BridgeEnvironment.micLabel.ad1435.test.tsx`; `ui/src/store/__tests__/useLessonsStore.test.ts` |
| C (5 files) | in `ui/src/__tests__/`: `CompactApp.shell.ad1308s3b.test.tsx`, `CompactApp.sidebar-integration.test.tsx`, `liveToolProgress.shells.test.tsx`, `shellJourney.ad1308s3b.test.tsx`; `ui/src/navigation/__tests__/conversationShell.roomLinks.ad1308s3d.test.tsx` |

Each run: guarded, one worker, a 1,024 MB cap and about 290 s. By reading, Run C is the largest (it mounts the real chat tab), then `layoutCrossing` in Run B. Measure their peaks on the base first and split a run that nears the cap. `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` and `BridgeFaults.test.tsx` are not run focused.

| Step | Do | Oracle |
|---|---|---|
| Base | the orchestrator, before any change: Runs A, B and C with the existing files (Run A without TP) | all pass; record per file the test count and the `not wrapped in act` lines. T1's file has 4 tests |
| M1 | reproduce the base counts; write T1, TP and T2-E1; Run A | T1: 4 fail (C-1, C-2, C-3, C-5) and 4 pass. TP: P-1 fails, P-2 passes. T2: 4 fail (F22-S1, F25-S1 twice, F25-S2), and the rest passes with F25-S3 |
| M2 | BF-1133: CA, HS, HL, LK, ML; Runs A, B and C | T1 8 pass, TP 2 pass, T2's four still red; B and C as on the base |
| M3 | BF-1134: LA, LS; Run A, and `ad1378Labels` and `useLessonsStore` of Run B; `tsc -b` | A passes: T1 8, TP 2, T2 its base count plus 5; no type error |
| Campaign | the orchestrator, section 6 | 17 rows killed |
| M4 | the documents, after merging `origin/main` | ledger check exits 0 |

**Commits:** BF-1133 (T1, TP, CA, HS, HL, LK, ML), then BF-1134 (T2-E1, LA, LS), then the documents. BF-1134 can be dropped without touching BF-1133.

**`not wrapped in act` lines.** T1 and TP should print none; T2 and Runs B and C should print what the base printed. This is by reading. Report a difference; do not silence one.

**Every measurement names its tree** in the Build notes. If main is merged after a check, say which checks are of the earlier tree.

## 8. What does not change

- The full HXI: the corner, the stack below the camera and screen indicators, the inset, the texts.
- The guard, its refusals and its texts; the voice loop; the hearing store; the audio link.
- `HearingStatus` as an indicator: the switch still never hides a refusal.
- The lesson routes, the start body and the refusal texts.
- The mobile shell.

## 9. Follow-ups (not here)

- **UH-F12:** a worklet load that never answers would keep the microphone open after a stop (`voiceActivity.ts:746-747`; P3, injected-only). It moves to #2034.
- **Compact has no camera indicator** (P3, by reading): only `App.tsx:152` mounts `CameraLiveIndicator`, though a video call can start the camera in Compact (`ProfileChatTab.tsx:1542`). The call view shows the picture while it is mounted. To be filed on #2034.
- **UH-F7** goes with #2034 F289.

## 10. Review brief

Verify these properties, and class each finding as ordinary reach or injected-only.

1. Whenever Compact arms the speech microphone, one hearing lifecycle runs: not none, not two.
2. In Compact a refusal, a listening indicator and each row are on the page whenever the full HXI would show them for the same state.
3. The strip covers nothing beside it, publishes no inset and cannot scroll its content away.
4. The full HXI renders the same style, attributes and inset as before.
5. A start answer about another agent changes nothing in the lessons store and hands no start check to the tab.
6. The status is read again exactly after an answer that was not understood and after 409 `lesson_in_progress`.
7. Every start the HXI can make with the vessel as it is still passes rule 6.
8. The comments of HL, LK, ML and HS say what the code does, with the same conditions as section 2.

## 11. Tracking

- **Build notes:** append to this prompt.
- **DECISIONS.md**, directly under the Era V heading. If BF-1134 is dropped, leave DC-E2 out.

**DC-E1** (M4)

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1133 -- Compact shows the hearing block as a strip in its column (2026-12-25, #1990 UH-F5, #2034 F77)
- **The rule.** `HearingStatus` has two placements. `corner`, the default, is the full HXI's: fixed, stacked away from the selected corner, clear of the camera and screen indicators, its rect published as an inset. `flow` is Compact's: a wrapping strip between the title bar and the chat, with the same rows, Mute buttons, listening indicator, notices and speech line. It publishes no inset, because it covers nothing beside it.
- **Why.** Compact arms the same speech microphone with the same guard, but it said nothing: no indicator while a crew member listened, no Mute, and no word when the guard refused the microphone. AD-1378 S1-H had recorded that gap as its follow-up F3.
- **One lifecycle.** `HearingStatus` runs `useHearingLifecycle` above its early return, and Compact mounts it without a condition, so Compact's own call is gone. Two calls would read twice and post the playback signal twice.
- **No scroll box.** The block is a privacy indicator, and an indicator that is scrolled away is hidden. The strip takes its height from the chat instead, so the chat moves when it appears.
- **AD-1435's switch now reaches Compact.** That entry says Compact has no corner label and so nothing to hide. Now it shows the same line, and the same per-browser switch hides it there. A refusal still shows.
- **Rejected.** The corner block in a 480 px window, which covers the title bar button or the chat; a second component for Compact; space reserved when idle.
>>>>>>> REPLACE
```

**DC-E2** (M4)

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1134 -- a lesson-start answer must name the crew member it was asked for (2026-12-25, #1990 UH-F22, UH-F25)
- **The rule.** `startLesson` accepts an answer only when its snapshot's `agent_id` equals the id the lesson was started for; any other answer is "not understood" and nothing of it is applied. After an answer that was not understood the tab reads the lesson status again, because a lesson may have started. A failure to obtain an HTTP response (`kind: 'error'` with `status: null`) does not cause another read.
- **Reach.** An answer about another crew member is injected-only: the vessel does not send one. An answer that is not understood can also be a success answer whose body was cut off on the way, which is ordinary in kind and rare.
- **Why the equality is safe.** The tab passes the id the lessons status lists, which is the runtime id the vessel stores in the lesson and answers with. The route also takes a certificate UUID or DID and answers the runtime id, so a later caller that sends one of those must compare differently.
- **Where.** In the API layer, where BF-1098 already compares the lesson id of an action's answer.
- **Rejected.** Comparing in `LessonStart`; refusing in `readStartAnswer`, which does not know the requested id; clearing the alert after the re-read, because with no lesson running it is the only account of what happened.
>>>>>>> REPLACE
```

- **PROGRESS.md:** two top entries directly under `# ProbOS Progress`, BF-1134 above BF-1133, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers of the Build notes. Headings: `**BF-1133 (<date>), #1990 -- Compact shows the hearing block.**` and `**BF-1134 (<date>), #1990 -- a lesson-start answer is checked for its crew member.**` Neither heading may hold the word `open` in its first 120 characters. Reach: BF-1133 ordinary. BF-1134 in two parts: UH-F22 (an answer about another crew member) injected-only; UH-F25 (an answer that is not understood) injected, and also a success answer whose body is cut off on the way, which is ordinary in kind and rare.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0. It regenerates `docs/development/ad-ledger-snapshot.json` and `docs/development/open-ads-report.md`.
- The roadmap gets no row.
- **On #1990 after the merge**, one comment: F5 repaired (BF-1133); F22 and F25 repaired (BF-1134); F8 and F15 documented as limits; F11, F17 and F19 closed without code, with the Architect's reasons of 2026-12-25 12:40Z; F7 folded into #2034 F289; F12 moved to #2034. Then close #1990 by hand.
- **On #2034:** the F12 row, the camera-indicator row of section 9, F77 marked repaired for Compact (the mobile shell shows no block and does not start the always-on speech loop), and the two further token readers for F289 (`threadApi.ts:106-110`, `BridgeNotifications.tsx:38-44`).

## 12. PR text and checks

- One pull request, one gate. Title: `HXI: the Compact window shows the hearing block, and a lesson start answer is checked for its crew member`. The body ends with `Refs #1990` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- The body says: the Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R), no vessel restart; Compact now shows the `Speech mic` line at rest, and "Show speech mic status" hides it; the chat moves down when the strip appears.
- `npx tsc -b` and the whole UI suite on the candidate: against the base, one test file more and 11 tests more.

**Orchestrator, in Chromium, before the pull request.** The lab tree, made equal to the candidate and proved by hash; a stubbed page. The viewports are 390 x 844 and 480 x 760, both at `#compact`.

*Stubs, answered inside the browser*

| Route | Answer |
|---|---|
| `GET /api/hearing/state` | four crew members in the form of `hearing-state.json` with distinct ids and callsigns, and `input.device` equal to the label of the track the page opens. A second form has the first member listening. The idle form is 503 `{"detail":"hearing_unavailable"}` |
| `GET /api/config` | 200 with the whole of `ui/e2e/fixtures/ad1312s3-config-snapshot.json` and one field changed: `config.perception.vad_engagement_enabled` from `false` to `true`. The page accepts the answer only when `config` is an object, `section_count` is a number and `sections` is an array of valid section descriptors (`isConfigSnapshot`, `useSettingsStore.ts:149-155`). It drops any other body, and then the speech loop never starts |
| threads and messages | one chat with enough messages to scroll |

*The refusal.* Start Chromium with its fake audio device and fake permission prompt. The probe first opens an audio track, reads its label, and answers `input.device` with it. The speech loop loads its detector before it opens the microphone and gives up silently without it (`voiceActivity.ts:659-664`). Read the configuration premise of the table below first. If it fails, repair the stub and inject nothing. If it holds and no refusal appears, set it with `setSpeech({ label, channelCount: 1, armed: false, refusal: { kind: 'hearing_input', label } })` on the page's own store module, and **say in the notes that the refusal was injected**, and that the configuration premise held. An injected refusal must not stand in for a configuration the page did not accept.

| Check | Must hold, at both widths | A failure reads like |
|---|---|---|
| Configuration premise, before any refusal is considered | in the page, `(await import('/src/store/useSettingsStore.ts')).useSettingsStore.getState().snapshot?.config?.perception?.vad_engagement_enabled` is `true` (the store module the app itself imports, served by the Vite development server). And the speech loop has started: the page requested its detector, `/data/silero-vad/silero_vad.onnx` (`silero-vad.ts:47`), whatever the answer was | the configuration stub was refused, or the loop did not start: repair that first |
| Premise | the page shows four rows, one LISTENING box and the alert's full text | a stub was not reached: the other rows of this table mean nothing |
| Control | with the idle form and no speech line there is no region, and the boxes of the title bar and the chat surface equal the base's within 1 px | the strip takes space when idle |
| The composer | the element at the centre of `input[placeholder="Message..."]` is that input, and its box is inside the viewport | the strip pushed it out, or something covers it |
| FULL HXI | the element at the button's centre is the button or inside it | the block covers the title bar |
| The sidebar | the same for the sidebar's `Expand sidebar` control | the block covers the rail |
| Mute | the same for each of the four Mute buttons | rows overlap or are cut |
| No overlap | the strip's bottom edge is at or above the chat surface's top edge (0.5 px) | it is not in the column |
| Height | with four rows, one LISTENING box and the refusal, the strip is at most 30% of the window's height | too much of the chat is gone |
| No cut | the strip's and each row's `scrollWidth` is at most its `clientWidth` plus 1 | a text does not wrap |
| Recorded, no limit | how far the chat's top edge moves when LISTENING appears and goes, and the transcript's distance from its end before and after | |

My estimate of the strip's height is about 190 px, from the font sizes; it is not measured. **If a row fails, stop and report the numbers and a frame to the Architect. Add no scroll box and no `max-height`.**

Then run the existing specs that show Compact, against their base results: `ad1308s3b-shells`, `ad1308s3d-rooms`, `conversation-viewport`, `live-tool-progress` and `consulted-evidence`. BF-1134 needs no browser check.

**The Captain:**

1. Open Compact, from the tray or with `#compact`. With hearing off, the line `Speech mic: <name>` stands under the title bar. It is absent if he turned off "Show speech mic status" (Bridge, Environment) or the browser has not opened the microphone.
2. With hearing on, there is one row for each crew member the vessel lists, with Mute. While she listens, a red LISTENING box shows and the chat is a little shorter.
3. A refusal needs hearing and `vad_engagement_enabled` on. In the same window, press FULL HXI, choose the instrument's input as the speech microphone in Bridge, Environment, and go back to Compact. An amber box says that speech capture is not armed and names the device. Choose the speech microphone again and reload.

BF-1134 leaves him nothing to do. The vessel does not answer a start for another crew member. An answer that is cut off on the way is possible but rare; the tab then says that it was not understood and reads the lesson status again by itself.

## 13. Acceptance criteria

- [ ] The new cases pass; the replaced case has its reason inline; no other existing assertion changed.
- [ ] All 17 campaign rows are killed.
- [ ] Runs B and C have the base's test counts and `not wrapped in act` lines.
- [ ] `tsc -b` and the whole UI suite pass; the broad gate is green with a receipt.
- [ ] The Chromium table is recorded with its numbers, at both widths, and says how the refusal was made.
- [ ] No file outside sections 0 and 4 and the trackers changed.
- [ ] Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** AD-1378 S1-H (the block, the guard, the recorded gap F3), AD-1308 S2b and S3c (the corner and its insets), AD-1435 (the switch), BF-1098 (the same comparison for lesson actions), BF-1115 (the same re-read for lesson actions).

**External** (read for the triage of 2026-12-25 12:40Z, not searched again). `SpeechRecognition.start(audioTrack)` would let the page give the recognizer a device it had checked (MDN, Can I use, the Chromium intent to ship). Considered, deferred: it is experimental, and a design of its own. Whether `speechSynthesis.pause()` holds an utterance before its first sound is not settled by MDN or by Mozilla bug 1751621, so the document says "not verified". The rest is ProbOS plumbing with no outside analogue.

**Blind spots**

- The strip changes Compact at rest, because the shipped configuration turns the speech loop on. Section 2 and the pull request say so.
- A listen that starts moves the chat. The Chromium run records by how much; no limit is set yet.
- The guard's alert tells the Captain to use the browser's site settings. The Electron tray window may have none, but the Bridge's own choice works there. The text is the guard's, pinned and unchanged here.
- Two members listening at once show two boxes. The strip wraps; that height is not in the table.

## 15. Verified Against Codebase (2026-12-25, tree `272ec3bc4`)

```
CompactApp.tsx:26        import { useHearingLifecycle } from './components/perception/useHearingLifecycle';
CompactApp.tsx:58-59     // AD-1378 S1-H: the compact root renders no hearing state, ...  useHearingLifecycle();
CompactApp.tsx:142       void startVoiceActivity({ guard: speechMicGuard });
CompactApp.tsx:230-231   {/* Chat surface ... */}  <div style={{ flex: '1 1 auto', minHeight: 0, ...
CompactApp.tsx:271       : 'Connecting to Yeo…'}
HearingStatus.tsx:13-14  the header comment: "Every state shown is the server's" (false for the speech line; HS-E1 corrects it)
HearingStatus.tsx:49     function placement(corner: IndicatorCorner, offset: number): CSSProperties {
HearingStatus.tsx:154    useHearingLifecycle();
HearingStatus.tsx:174    useInsetProducer('hearing', ... () => [regionRef.current]);
HearingStatus.tsx:184    if (entries.length === 0 && problem === null && speechLine === null) return null;
HearingStatus.tsx:193    data-corner={corner}
indicatorInset.ts:114-123  useInsetProducer: no rendered element publishes null
useHearingLifecycle.ts:5-6  HearingStatus (the full root) and CompactApp both call it
hearingLink.ts:2         (HearingStatus and the compact root both call it).
useHearingStore.ts:210-214  runLoad: a load during a load asks for one more read
useHearingStore.ts:300   await runLoad();   (after each mute answer)
voiceActivity.ts:659-664 no detector: return false, before getUserMedia
speechMicGuard.ts:61     ..., which is the hearing input. Choose your speech microphone in the browser's site settings, then reload.
speechMicGuard.ts:114, :120  setSpeech(...): the guard sets the speech line's state in the browser, at the check and at the release
lessonsApi.ts:240-243    readStartAnswer: compares no agent
lessonsApi.ts:356-370    postRoute: an unaccepted success is `error` with its status; no answer is `error` with null
lessonsApi.ts:373-374    acceptSnapshotOf (BF-1098)
LessonStart.tsx:57       const disabled = muted || noThread || openWith !== null || pending;
LessonStart.tsx:77-79    the re-read for 409 lesson_in_progress only
AgentProfilePanel.tsx:460-470, :897-899  the Lessons view needs lessons enabled and her id in the status
crewScopeFetch.ts:36-42  readJson: a body that cannot be read as JSON is null
useSettingsStore.ts:149-155  isConfigSnapshot: config, section_count and sections are required
silero-vad.ts:47         const MODEL_URL = '/data/silero-vad/silero_vad.onnx';
ProfileLessonsTab.tsx:214  <LessonStart
useLessonsStore.ts:127   agents: status.agents,
speechInput.ts:249       recognition.start();   callers: wakeWord.ts:372, IntentSurface.tsx:2511, ProfileChatTab.tsx:3436
voice.ts:1208,1224       utterance.onstart = ...;  speechSynthesis.speak(utterance);
desktop/src/main/index.ts:80-83   compact 480 x 760
config/system.yaml:1804  vad_engagement_enabled: true
```

### Absence Verified

```
CLAIM: nothing in the UI but App and CompactApp starts the speech loop
RUN:   grep 'startVoiceActivity(' in ui/src, *.ts and *.tsx, __tests__ excluded
FOUND: App.tsx:123, CompactApp.tsx:142; voiceActivity.ts:21 (a comment), :349 (the definition)
CLAIM: startLesson has one caller
RUN:   grep 'startLesson(' in the same files
FOUND: LessonStart.tsx:68; lessonsApi.ts:383 (the definition)
CLAIM: AD-1364 S1 changes none of this batch's production, test and hearing-document files (sections 0 and 4)
RUN:   (at b4e96d1c6, whose files equal those of 272ec3bc4)
       git diff --stat 3f7f8ecb5 HEAD -- \
         ui/src/CompactApp.tsx \
         ui/src/components/perception/HearingStatus.tsx \
         ui/src/components/perception/useHearingLifecycle.ts \
         ui/src/audio/hearingLink.ts \
         ui/src/components/perception/speechMicLabel.ts \
         ui/src/components/profile/lessons/lessonsApi.ts \
         ui/src/components/profile/lessons/LessonStart.tsx \
         docs/architecture/hearing.md \
         ui/src/__tests__/CompactApp.hearing.test.tsx \
         ui/src/components/perception/__tests__/HearingStatus.placement.bf1133.test.tsx \
         ui/src/components/profile/__tests__/ProfileLessonsTab.test.tsx
FOUND: no output. git ls-files lists ten of the eleven paths; the eleventh, HearingStatus.placement.bf1133, is new here
OVERLAP: S1 did change DECISIONS.md (24 lines added), PROGRESS.md (16 lines added) and, under docs/development/,
       ad-ledger-snapshot.json and open-ads-report.md. M4 writes above S1's entries and regenerates the ledger pair
CLAIM: BF-1133 and BF-1134 are not in the trackers
RUN:   grep -c -E 'BF-113[34]' DECISIONS.md PROGRESS.md docs/development/roadmap.md
FOUND: 0, 0, 0
```

## Build notes

Drafted on 2026-12-25 (the host's local date; the clock times below are UTC) from the branch `fix/bf-1133-compact-shows-hearing-and-a-lesson-start-names-its-agent-20261225` in the work tree `D:\ProbOS-worktrees\speech-hxi-f147`, over main `b4e96d1c6a5ce587c7b25cc3ce678514438921c7` (tree `35a78178d6162fa23bf72f477ad195be94723dce`, `ui/` tree `2b062c1c6e79170b05af4e43f3f8728b88b5636e`). One pull request and one gate carry two changes for #1990: **BF-1133** (UH-F5: Compact shows the hearing block) and **BF-1134** (UH-F22 and UH-F25: a lesson-start answer is checked for its crew member). The numbers were assigned on 2026-12-25 after a BF probe at 13:31Z that ran every source (git subjects, branches and `prompts/bf-*.md` in every checkout, GitHub issue titles, pull request titles, the roadmap Bug Tracker and the 663 comments of #2173): the highest claim was BF-1132, and the claim of BF-1133 and BF-1134 is the #2173 comment `8067610945` (13:34:10Z). Counts are the contract's sections 4 and 6; every figure below is a measurement with its label, and each measurement names its tree.

### What was built

- The contract `prompts/bf-1133-compact-shows-hearing-and-a-lesson-start-names-its-agent.md` (933 lines and 57,443 bytes CRLF when it was still untracked at 14:00Z; 967 lines at revision 3, before these notes), committed in four revisions: `0154a34b7` (revision 1, after the first review round), `2c86d5532` (revision 2, after the second), `bedbe0da5` (revision 3, after the review of the built candidate: one comment) and `948e21bd7` (revision 4, after the documents audit: one phrase of DC-E1). Its 15 UI blocks, three documents blocks (DC-E1, DC-E2, HD-E1), one test-file edit block and two new files make 21 blocks; `tools\check_blocks_bf1133.py` applies each once, and its 17 mutation rows hold on the base.
- **BF-1133 (UH-F5; #2034 F77), the contract's rules.** `HearingStatus` takes `placement?: 'corner' | 'flow'`; the default, `corner`, is today's behaviour. `flow` is a strip where it is mounted: a wrapping row in the page's column, with no fixed position, no z-index, no `data-corner`, no inset published and no scroll box. Both placements show the same rows, texts, buttons and alerts, and return nothing when there is nothing to show. Compact mounts it once, between the title bar and the chat surface, outside the crew-member condition, so it also shows before Yeo is online. Compact's own `useHearingLifecycle()` call is removed: `HearingStatus` calls the hook above its early return and Compact mounts it without a condition, so the lifecycle runs once. The helper `placement()` is renamed `cornerPlacement` because the new prop collides with it. Files: `CompactApp.tsx` (CA-E1 to CA-E3) and `HearingStatus.tsx` (HS-E1 to HS-E5).
- **BF-1134 (UH-F22, UH-F25), the contract's rules.** A start answer is understood only when its snapshot's `agent_id` equals the id the lesson was started for; otherwise nothing of it is applied and the form says "The vessel's answer was not understood." After an answer that was not understood (the vessel answered, with any success status) the tab reads the lesson status again, as it already does after 409 `lesson_in_progress`; a failure to obtain an HTTP response (`kind: 'error'` with `status: null`) does not cause another read. The comparison is in the API layer, where BF-1098 already compares the lesson id of an action's answer. Files: `lessonsApi.ts` (LA-E1 to LA-E3) and `LessonStart.tsx` (LS-E1).
- **Four comment-only corrections:** HL-E1 (`useHearingLifecycle.ts`), LK-E1 (`hearingLink.ts:2`) and ML-E1 (`speechMicLabel.ts:1`) correct stale comments and change no code; HS-E1 is the header comment of `HearingStatus.tsx`, which said that a 503 hides the block "entirely" and, in revision 3, no longer says that every state shown is the server's (it is false of the browser's own speech microphone line and its refusal).
- **Documents:** DC-E1 (BF-1133) and DC-E2 (BF-1134) of `DECISIONS.md`, and HD-E1 of `docs/architecture/hearing.md` (UH-F8 and UH-F15 recorded as limits), applied as the contract writes them; the two PROGRESS entries are written from these notes.
- **Tests:** T1 `ui/src/__tests__/CompactApp.hearing.test.tsx` (replaced: 8 tests; the case `the_compact_root_renders_no_hearing_state` pinned a gap, not a rule, and is replaced by C-4), TP `HearingStatus.placement.bf1133.test.tsx` (new, 2 tests) and T2-E1 in `ProfileLessonsTab.test.tsx` (4 cases, F25-S1 run twice: 5 runs).
- **The Builder's files equal the Architect's.** The ten files (the seven production files and T1, TP and T2) equal the Architect's emitted files (stage `m3` of `hxi\oracle-bf1133-r3\hashes.json`, which differs from the oracle the Builder was given, `r2`, only in the DC-E2 text of `DECISIONS.md`) byte for byte by sha256, and every one of the Builder's six runs matched that oracle's counts. Revision 3 then changed one comment of `HearingStatus.tsx`: a second Builder (`1f94cc2a-4e43-4a4f-a52a-8ce4dc3ab949`, `claude-sonnet-5.5`, 68.5 s, 10 tool calls) applied it with one edit, and the file now equals stage `m3` of `hxi\oracle-bf1133-r4\hashes.json` (sha256 `DD9BE97A705950E6F701466E6B20E24C4CFCFDE9CF2DD08D1B6C0925B40B4123`, 11,929 bytes; the orchestrator checked it), the other nine files being unchanged. Code Builder `55ae259e-3c6f-4818-9d78-6edf7e198d9c` (`claude-sonnet-5.5`), M1 to M3 in one delegation, 14:33Z to about 14:44Z (647 s, 74 tool calls). `b3c9e940-31e9-4076-ad2e-2ee22035c3b5` (`claude-sonnet-5.5`), wrote the Chromium probe in the lab tree (`e2e\bf1133-probe.spec.ts`, 935 lines as first written and 936 after the stub repair, with its two config files; copies in `hxi\bf1133-probe\`) from 14:21Z to 14:54Z and ran nothing; the probe is not a repository file.
- Not changed, as the contract's section 8 lists: the full HXI (the corner, the stack, the inset, the texts), the guard and its refusals, the voice loop, the hearing store, the audio link, the lesson routes and the mobile shell.

### Red first (M1) and the focused set (M2 and M3)

Every Vitest run went through the guarded wrapper (one worker, a 1,024 MB tree cap, at most 12 files and 290 s), counts read by `tools\vitest_counts.py`. **The base** (tree `b4e96d1c6`, `tools\run_bf1133_runs.ps1 -Prefix bf1133-base`, 14:01:21Z to 14:03:05Z; window notes on #2173: START `8068158611`, END `8068204198`):

| Run | Files, tests, time, peak | Per file |
|---|---|---|
| A | 2 files, 96 tests, 41.8 s, 459 MB | `CompactApp.hearing` 4, `ProfileLessonsTab` 92 |
| B | 11 files, 201 tests, 26.9 s, 435 MB | `ad1378Labels` 15, `layoutCrossing.ad1308s3c` 4, `speechMicGuard` 48, `voiceActivity.ownership` 6, `BridgeEnvironment.micLabel.ad1435` 2, `CameraLiveIndicator.inset.ad1308s3c` 5, `HearingStatus.edges.ad1308s3c` 4, `HearingStatus.inset.ad1308s2b` 4, `HearingStatus.micLabel.ad1435` 8, `HearingStatus` 74, `useLessonsStore` 31 |
| C | 5 files, 42 tests, 18.5 s, 478 MB | `CompactApp.shell.ad1308s3b` 12, `CompactApp.sidebar-integration` 3, `liveToolProgress.shells` 17, `shellJourney.ad1308s3b` 2, `conversationShell.roomLinks.ad1308s3d` 8 |

**M1** (the new cases on the base's production files; Run A, 107 tests): 9 failed and 98 passed, each failing at the fact it asserts and not at a premise.

| Case | First failing assertion on the base |
|---|---|
| C-1 (T1) | the region "Hearing" is not found (line 152 region) |
| C-2 (T1) | no status named listening |
| C-3 (T1) | no Mute button |
| C-5 (T1) | the region is not found before a crew member is online |
| P-1 (TP) | expected six empty style fields, received `fixed` and z-index 999 |
| F22-S1 (T2) | no alert |
| F25-S1, first instance (T2) | `callsTo(STATUS)` expected 2, received 1 |
| F25-S1, second instance (T2) | the same |
| F25-S2 (T2) | `callsTo(STATUS)` expected 2, received 1 |

C-4, P-2 and F25-S3 pass on the base as guards. **M2** (BF-1133's blocks): Run A had T1 8 passed, TP 2 passed and `ProfileLessonsTab` 93 passed and 4 failed (T2's four still red, as the oracle says); Run B 201 passed and Run C 42 passed, the base's counts. **M3** (BF-1134's blocks): Run A 107 passed (T1 8, TP 2, `ProfileLessonsTab` 97, the base's 92 plus 5); `ad1378Labels` 15 and `useLessonsStore` 31 passed.

The Builder's six guarded runs (window on #2173: START `8068792922`, END `8069020780`; start charge 51.5% to 53.4%; rows of the guarded CSV): `bf1133-m1-a` 49.2 s, 461 MB; `bf1133-m2-a` 45.2 s, 556 MB; `bf1133-m2-b` 26.8 s, 417 MB; `bf1133-m2-c` 17.6 s, 480 MB; `bf1133-m3-a` 42.9 s, 460 MB; `bf1133-m3-b` 6.7 s, 393 MB.

**`not wrapped in act` lines** (stdout and stderr together). The base: Run A 0, Run B 8 (`layoutCrossing.ad1308s3c` 1, `voiceActivity.ownership` 7), Run C 2 (`CompactApp.sidebar-integration`). After M2 the same 8 and 2, the stderr files byte-identical to the base's; Run A after M3 and the lessons run 0. **Correction:** the first base counts were read from stdout only and were wrong; the Builder found the error and the orchestrator corrected it on #2173 (comment `8069064699`). The counts above are the corrected ones.

### Campaign of record

The orchestrator's runner `tools\run_rows_w9.py` (a row counts as killed only when each case its cell names fails), spec `hxi\rows-bf1133.json`, result `hxi\campaign-bf1133.json`, one guarded run per row on the candidate that holds both parts (rows 1 to 12 BF-1133, rows 13 to 17 BF-1134), 14:49:19Z to 14:56:46Z, on the files as the Builder left them, before revision 3's one-comment repair of `HearingStatus.tsx` (a comment-only change; the campaign was not rerun) (window on #2173: START `8069117914`, END `8069288871`). The BASE passed 107 of 107 (44.7 s); each of the 17 rows was killed by every case its cell names, with 0 restore failures; peaks ran from 340 to 516 MB and each run took 3.5 to 46.5 s. The table of the rows is below.

| Run | File | Named killer | Counts | Cases that failed |
|---|---|---|---|---|
| BASE | none (baseline: the three test files of the batch) | none | 107 passed (107) | none |
| 1 | `ui/src/CompactApp.tsx` | C-1, C-2, C-3, C-5, `the_compact_root_posts_the_tts_signal` | 8 failed, 0 passed (8) | **C-1**, **C-2**, **C-3**, C-4, **C-5**, the_compact_root_posts_the_tts_signal, the_compact_root_reads_hearing_on_mount_and_after_a_repair, the_compact_root_stops_speech_when_hearing_now_names_its_device |
| 2 | `ui/src/CompactApp.tsx` | C-5 | 7 failed, 1 passed (8) | C-2, C-3, C-4, **C-5**, the_compact_root_posts_the_tts_signal, the_compact_root_reads_hearing_on_mount_and_after_a_repair, the_compact_root_stops_speech_when_hearing_now_names_its_device |
| 3 | `ui/src/CompactApp.tsx` | C-1 | 1 failed, 7 passed (8) | **C-1** |
| 4 | `ui/src/CompactApp.tsx` | C-5 | 1 failed, 7 passed (8) | **C-5** |
| 5 | `ui/src/CompactApp.tsx` | C-1 | 1 failed, 7 passed (8) | **C-1** |
| 6 | `ui/src/components/perception/HearingStatus.tsx` | `the_compact_root_posts_the_tts_signal` | 3 failed, 5 passed (8) | C-3, the_compact_root_posts_the_tts_signal, the_compact_root_reads_hearing_on_mount_and_after_a_repair |
| 7 | `ui/src/components/perception/HearingStatus.tsx` | `the_compact_root_posts_the_tts_signal`, `the_compact_root_reads_hearing_on_mount_and_after_a_repair` | 8 failed, 0 passed (8) | C-1, C-2, C-3, C-4, C-5, the_compact_root_posts_the_tts_signal, the_compact_root_reads_hearing_on_mount_and_after_a_repair, the_compact_root_stops_speech_when_hearing_now_names_its_device |
| 8 | `ui/src/components/perception/HearingStatus.tsx` | P-1, C-5 | 2 failed, 8 passed (10) | **C-5**, **P-1** |
| 9 | `ui/src/components/perception/HearingStatus.tsx` | P-1 | 1 failed, 1 passed (2) | **P-1** |
| 10 | `ui/src/components/perception/HearingStatus.tsx` | P-2 | 1 failed, 1 passed (2) | **P-2** |
| 11 | `ui/src/components/perception/HearingStatus.tsx` | P-1 | 1 failed, 1 passed (2) | **P-1** |
| 12 | `ui/src/components/perception/HearingStatus.tsx` | P-1 | 1 failed, 1 passed (2) | **P-1** |
| 13 | `ui/src/components/profile/lessons/lessonsApi.ts` | F22-S1, F25-S1 (a snapshot for another crew member) | 2 failed, 95 passed (97) | **F22-S1**, **F25-S1** |
| 14 | `ui/src/components/profile/lessons/lessonsApi.ts` | `start_body_exact`, `start_check_green_and_amber` | 8 failed, 89 passed (97) | F22-S1, F25-S1, a_start_check_belongs_to_its_own_lesson_and_never_shows_on_another, start_body_exact, start_check_green_and_amber, start_is_disabled_while_the_post_is_in_flight, the_start_check_is_cleared_when_the_lesson_closes, the_tab_reads_again_when_the_lesson_opens_and_closes |
| 15 | `ui/src/components/profile/lessons/LessonStart.tsx` | F25-S1 (both runs), F25-S2 | 3 failed, 94 passed (97) | **F25-S1**, **F25-S2** |
| 16 | `ui/src/components/profile/lessons/LessonStart.tsx` | `a_lesson_already_open_makes_the_tab_read_the_vessel_again` | 1 failed, 96 passed (97) | a_lesson_already_open_makes_the_tab_read_the_vessel_again |
| 17 | `ui/src/components/profile/lessons/LessonStart.tsx` | F25-S3 | 1 failed, 96 passed (97) | **F25-S3** |

### Type check, the whole UI suite and the browser

`npx tsc -b` (guarded, milestone `bf1133-cand`, 15:01:53Z): exit 0 in 22.6 s, peak 1,426 MB, no diagnostic. It ran before revision 3's one-comment repair of `HearingStatus.tsx`, which cannot change a type.

The whole UI suite: 592 files and 7,185 tests passed with 1 skipped, in two shards of one worker each, 15:05Z to 15:28Z, with the live archive file unchanged: one file and 11 tests more than the base, as the contract predicts (the base's 591 files and 7,174 tests are derived, not run again: S1's own whole-suite run counted 7,173 before its case B9). It ran before revision 3's one-comment repair, which changes no test. Shard 1 of 2 (`tools\run_suite_bf1089.ps1 -Workers 1 -Shard 1/2`): 296 files, 3,698 tests passed, 740.8 s, peak 1,395 MB. Shard 2 of 2: 296 files, 3,487 tests passed and 1 skipped, 622.7 s, peak 1,445 MB. The live archive file (`archive.db`, 61,440 bytes) was unchanged before and after each shard. Windows on #2173: START `8069438557`, END `8069922821`.

**The browser (Chromium 148.0.7778.96, the orchestrator's runs).** The lab tree `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui` (a UI-only copy with its own `node_modules`, so that Vite and Playwright need no junction) was made equal to the tree under test by `tools\sync_lab_bf1133.ps1` and proved by the SHA1 of every file: the base export (main `b4e96d1c6`: 988 `src` and 51 `e2e` files) for the base runs and the candidate (989 and 51; `HearingStatus.tsx` sha256 `DD9BE97A705950E6F701466E6B20E24C4CFCFDE9CF2DD08D1B6C0925B40B4123`) for the candidate runs. The probe `e2e\bf1133-probe.spec.ts` (936 lines, sha256 `BC86B57362D1F1774BC3E55DF6088B7ACB5F7B968441BFE7C6A4436DD9D15925`, with `playwright.bf1133probe.config.ts` and `vite.bf1133probe.config.ts`; copies in `hxi\bf1133-probe\`) is a lab file and not part of the pull request. Every `/api` answer is a stub inside the browser (the table of section 12), the page runs with Chromium's fake audio device, the probe records anything denied or let through (nothing was), the viewports are 390 x 844 and 480 x 760 at `#compact`, and each Playwright run was one process at a time through `tools\playwright_beside.ps1` (sampled, stopped above 3,800 MB). Windows on #2173: START `8069364907`, END `8070499713`. **The refusal was not injected:** on both trees the speech loop opened the fake device by itself and the guard refused it (the speech store: `armed false`, `refusal hearing_input`, the label `Fake Default Audio Input`; 108 ms and 114 ms on the base and 116 ms and 123 ms on the candidate, at 390 and 480 px, after the loop was released); the configuration premise held on both (the snapshot was accepted, `vad_engagement_enabled` true after one `GET /api/config`, `startVoiceActivity` ran with the stand-in detector, one call, no model request). The one soft failure of the base run, `GET /api/recreation/active` not answered, was a gap of the probe's stubs and is answered since; hygiene then passed in every test (the two 503 console lines are stubs answered 503 by design).

| Check (section 12) | 390 x 844 | 480 x 760 |
|---|---|---|
| Premise (four rows, one LISTENING box, the alert's full text) | base: no region (`strips: 0`), as it must; **candidate: 1 strip, 4 rows, 1 LISTENING box, 1 alert with the full text**; the base's refusal reached the store and was not on the page (UH-F5) | the same |
| Control (idle: no region; the boxes equal the base's within 1 px) | passed: title bar 0..39, chat surface 39..844, equal to the base's | passed: 0..39 and 39..760, equal |
| The composer (the hit at its centre is the input; its box is inside the window) | passed: 124..296 x 774..802 | passed: 124..299.6 x 724..752 |
| FULL HXI | passed: the button 302.4..378 x 8..30 takes its own hit | passed: 392.4..468 x 8..30 |
| The sidebar (`Expand sidebar`) | passed: 16.5..38.5 x 216..241, the hit is inside the control | passed: 16.5..38.5 x 206..231 |
| Mute (each of the four) | passed: 4 of 4 (16 px high, at y 98 and 130) | passed: 4 of 4 (y 88 and 120) |
| No overlap (strip bottom at or above the chat surface's top, 0.5 px) | passed: 210 and 210, gap 0 | passed: 200 and 200, gap 0 |
| Height (at most 30% of the window) | passed: **171 px, 20.3%** (the limit 253.2; my estimate was 190) | passed: **161 px, 21.2%** (the limit 228) |
| No cut (`scrollWidth` at most `clientWidth` + 1) | passed: the largest overshoot 0 (seven elements) | passed: 0 |
| Placement | a static flex strip (`position static`, `z-index auto`, no `data-corner`) between the title bar and the chat surface | the same |

**Recorded, no limit:** how far the chat moves, and where the end of the conversation goes, when the strip appears and changes (390 / 480 wide). The strip with its four rows is 71 px; LISTENING adds 48 / 38 (its text wraps at 390); the refusal adds 52 at both.

| Change | The chat's top edge | The transcript's distance from its end |
|---|---|---|
| the strip appears (four rows) | +71 / +71 (39 to 110) | 0 to 69 / 0 to 70 |
| LISTENING appears | +48 / +38 | 69 to 116 / 70 to 107 |
| LISTENING goes | -48 / -38 | back to 69 / 70 |
| the refusal appears (with LISTENING) | +52 / +52 | 116 to 167 / 107 to 158 |
| LISTENING goes, the refusal shown | -48 / -38 | 167 to 120 / 158 to 121 |

The transcript's distance from its end changes by nearly, but not exactly, the chat's top-edge movement (69 and 70 px against 71 for the rows, 47 and 37 against 48 and 38 for LISTENING, 51 against 52 for the refusal): **the transcript is not kept at its end when the chat gets shorter, and the recorded distance reaches 167 px at 390 and 158 px at 480 until the next scroll or message.** The contract's section 2 states this as a limit ("the newest message may then need a scroll") and sets no size for it; here it is measured, and recorded again in the findings below.

**The five existing specs that show Compact** (candidate in the lab; the base where the candidate failed):

| Spec (config) | Candidate | Base |
|---|---|---|
| `ad1308s3b-shells` (`playwright.ad1308s3b.config.ts`) | 19 passed, 11 skipped by the spec's own project filters (42.0 s, peak 3,201 MB) | not run: nothing failed |
| `ad1308s3d-rooms` (`playwright.ad1308s3d.config.ts`) | 24 passed (58.0 s, peak 1,985 MB) | not run: nothing failed |
| `conversation-viewport` (`playwright.issue1369.config.ts`) | 70 passed, 1 failed (8.0 min, peak 2,947 MB): `baseline: fresh desktop Alpha conversation preserves usable chat and Send` (`conversation-viewport.spec.ts:72`) at line 387: the pinned list of denied reads lacks `GET /api/hearing/state` and `GET /api/lessons/status`. The 70 that passed include every Compact test of the file (the live artifact, and the Compact touch task and DM matrices at four sizes) | **the same assertion with the same two extra entries** (run alone, 13 s). Two earlier base runs timed out on a blank page; the trace kept from the second shows three `/node_modules/.vite/deps/` requests (`react`, `react_jsx-dev-runtime`, `react-dom_client`) aborted by the test's own allow list while Vite was rewriting that folder (its files' timestamps fall inside the run); the third run, with the folder warm, failed as above. A stale pin on main, in a spec that no workflow selects and that the generic `npm run test:e2e` collects; the full HXI is unchanged by this change |
| `live-tool-progress` (`playwright.ad1174.config.ts`) | lab: 12 failed at fixture start (`ModuleNotFoundError: No module named 'tests.test_ad1224_durable_tool_start'`: the lab holds no backend tests package). From a real work tree (the Python backend present, `D:\ProbOS\.venv`): the 12 fixtures started and **all 12 failed at the same turns-count poll** (`expect.poll(() => h.turns.length)`, expected 1 and received 0, at lines 310, 343 and 393) in the full HXI, Compact and the mobile shell alike (232 s, peak 3,625 MB) | lab: identical (12 failed, the same error). Not run from a real tree: whether main passes is unknown, so the real-tree run gives no verdict on this change |
| `consulted-evidence` (`playwright.consulted-evidence.config.ts`) | lab: 30 failed at fixture start ("Cannot resolve the backend test environment"; `git rev-parse --git-common-dir`: not a git repository) | lab: identical (30 failed). Not run from a real tree |

So the two specs that need the repository's backend gave no verdict on Compact, on either tree (a follow-up row below). `issue1369`, `playwright.ad1174` and `consulted-evidence` occur in no workflow, no script and no `package.json` script; the generic `npm run test:e2e` (`playwright test` with the default `ui/playwright.config.ts`, `testDir: './e2e'`) would collect their specs, and no workflow in `.github` runs it.

### Review

The first contract review and the candidate review each started a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builders, `claude-sonnet-5.5`, and from the Architect), read-only; the contract's delta round continued the first one's agent. **Contract round 1:** agent `cdbf9ef1-4a21-4d8a-9d1f-3c9c57ab6d41`, launched about 13:59:50Z, report at 14:25Z (1,516 s): **NOT READY, `Size findings: 0`**, six findings. By severity: one P2, ordinary: the section 12 `GET /api/config` stub was not a valid `ConfigSnapshot` (`isConfigSnapshot` needs `config`, a numeric `section_count` and a `sections` array of valid descriptors), so Compact would never arm the speech loop, and a refusal injected by `setSpeech` could hide that. Five P3: (ordinary) "no open lesson" does not imply that Start is enabled or the form mounted (`LessonStart.tsx:57`; `AgentProfilePanel.tsx:460-470,897-899`); (ordinary) BF-1134 is not entirely injected-only, because a 2xx whose body is cut off reads as null and is "not understood" (`crewScopeFetch.ts:36-42`, `lessonsApi.ts` postRoute); a comment of HS-E1 said a 503 hides the block "entirely" when the speech line can stay; the section 15 absence command had no root-qualified paths and "no file of this batch" overlooked the S1 tracker entries; and (injected-only) the F25-S3 double matched any URL containing `/start`. The reviewer found properties 1 to 5 and 8 of the contract's review brief to hold by reading. **Architect revision 1** (2.5 min, 15 patches, all six findings adopted, one adapted; `tools\apply_patches.py`, checker green): `0154a34b7`.

**Contract round 2 (the delta):** the same agent, 14:31Z to 14:47Z (about 1,000 s): **NOT READY, `Size findings: 0`**, with findings 1 to 6 resolved and one new finding, **N1** (P3, ordinary, text): "a network failure does not read again" was written in four places without separating a failure to obtain an HTTP response (`error`, `status: null`: no re-read) from a response whose body was cut off (`error` with the HTTP status: re-read). It also noted that the standard isolation helper denies `/data/*.onnx` and replaces `getUserMedia`, which the probe handles. **Architect revision 2** (4 patches, text only, 14:48:44Z to 14:49:22Z; checker green: 21 blocks, 17 rows, the emitted files differ from revision 1's only in the DC-E2 text of `DECISIONS.md`): `2c86d5532`. **No third contract round ran.** Revision 2 applied the reviewer's prescribed text-only repair. Both contract rounds ended `Size findings: 0`.

The built candidate's review (staged tree `b9d27bf27`; agent `44285d3c-5958-48fb-8162-362aac58ac28`, `gpt-6.1-sol`, launched about 14:58:30Z):

**Round 1** (about 14:58:30Z to 15:17Z, 1,096 s, 69 tool calls): **NOT READY, `Size findings: 0`**, one finding. **P3, ordinary reach, not a regression (existing text):** the header comment of `HearingStatus.tsx` said "Every state shown is the server's: a GET, an event, or the answer to a mute route", which is false of the speech microphone line and its refusal, because those are the browser's own, from the speech-mic guard (`speechMicGuard.ts`); HS-E1 rewrites the next sentence of the same comment, so the claim would have been left standing beside a corrected one. The reviewer's smallest repair: say that the hearing state is the vessel's and the speech state is local to the browser and the guard. Properties 1 to 6 and 8 to 10 of the brief held by reading (line numbers are those of the reviewed tree `b9d27bf27`): one lifecycle, with `HearingStatus.tsx:174` the only production caller; the same content in both placements; the flow strip is a child of Compact's column flex container (`CompactApp.tsx:178`), mounted at `:230`; the full HXI's default is unchanged; the start-answer boundary; the re-read table (an accepted answer does not read again; an unaccepted 2xx, whether mismatched, malformed, empty or cut off, does; 409 `lesson_in_progress` does; the other refusals, 409 `hearing_muted` included, do not; a failure to obtain an HTTP response does not; an invalid label does nothing); and the tests, the mutation cells and the Builder's readings. Property 7 (the comments) did not hold, because of this finding alone.

**The repair: Architect revision 3** (three patches, text only, `bedbe0da5`): HS-E1 now says that the mute state in the hearing rows and the listening indicator are the vessel's (a GET, an event, or the answer to a mute route) and that the speech microphone line and its refusal are the browser's own; two lines of section 15 record the verification. The edit was made by a second Builder and checked by the orchestrator against the emitted file (sha256 above). No further candidate review round ran; the documents audit read the final comment and found no fault in the repaired sentences (it found the header's older words "stacked below each live camera or screen indicator" loose for a bottom corner, where the stack grows upward: a pre-existing phrase that this change does not touch, recorded in the findings below).

### Departures

None from the contract's blocks: the Builder took none, the ten files equal the Architect's emitted files, and no finding blocked. The drafting consult (`architect-1990-batch`, 13:33:52Z to 13:47:41Z) changed four details of the triage outline, which is the Architect's, not the Builder's, doing: the prop `placement` collides with the helper `placement()`, which is renamed `cornerPlacement`; two more stale comments (`hearingLink.ts:2`, `speechMicLabel.ts:1`); only one existing test file shows a problem line in Compact; and the shipped `config/system.yaml:1804` has `vad_engagement_enabled: true`, so Compact shows `Speech mic: <name>` at rest, also with hearing off. **Slips of this batch** (all corrected, none reached a commit): the base counts of `not wrapped in act` were taken from stdout only and corrected after the Builder's report; the first commit attempt of the contract failed on an untracked path (`git add` first); a stray placeholder file was created and removed; and the first attempt to commit the source files by path passed the paths as one string, so git refused it and committed nothing.

### Findings recorded

To be filed on #2034 after the merge, numbers assigned then (the orchestrator files them there; no new issue):

- **UH-F12**, moved to #2034 (the triage decision): a worklet load that never answers would keep the microphone open after a stop (`voiceActivity.ts:746-747`; P3, injected-only). #1990 is then closed by hand (if #2034 is about to close, #1990 stays instead).
- **Compact mounts no `CameraLiveIndicator`** (P3, by reading): only `App.tsx:152` mounts it, though a video call can start the camera in Compact (`ProfileChatTab.tsx:1542`); the call view shows the picture while it is mounted.
- **#2034 F77 repaired for Compact:** the mobile shell shows no block and does not start the always-on speech loop.
- **The two further token readers for F289** (`threadApi.ts:106-110`, `BridgeNotifications.tsx:38-44`); UH-F7 goes with F289.
- **A case for a re-read that removes the Lessons view** (the last row of the contract's re-read table: lessons off, or she is no longer listed): section 4 has no case for it, and a case is a follow-up row, not built here.
- **The transcript is not kept at its end when the strip makes the chat shorter** (P3, ordinary reach; the contract's section 2 states it as a limit, "the newest message may then need a scroll", and Chromium now measures it, see above): the chat's top edge moves by 71 px when the rows appear, 48 or 38 px for LISTENING and 52 px for the refusal, and the transcript's distance from its end grows by the recorded amounts (69 and 70 px for the rows, 47 and 37 px for LISTENING and 51 px for the refusal, at 390 and 480 px wide), up to 167 px at 390 px wide, until the next scroll or message. The full HXI's corner block does not resize the chat, so Compact is the shell that moves. A row for #2034 with these numbers; whether the transcript should follow its end when its viewport shrinks is the Architect's ruling after the merge (the contract sets no limit).
- **The baseline test of `conversation-viewport.spec.ts` fails on main** (P3, tooling): at line 387 its pinned list of denied reads lacks `GET /api/hearing/state` and `GET /api/lessons/status` (the reads of AD-1378's hearing lifecycle and lessons store); the same assertion fails the same way on the base. No workflow selects this configuration; the generic `npm run test:e2e` (`playwright test` with `ui/playwright.config.ts`, which takes every spec under `ui/e2e`) would collect the spec, but no workflow in `.github` runs it.
- **The two Playwright specs that need the repository's backend** (`live-tool-progress`, `consulted-evidence`) cannot run in a UI-only lab (both fail at fixture start, identically on the base and the candidate); run from a real work tree, `live-tool-progress` failed all 12 tests at the same turns-count poll (`expect.poll(() => h.turns.length)`, expected 1 and received 0, at lines 310, 343 and 393) across the three projects (the full HXI, Compact and the mobile shell). Whether main passes them is not known, and the real-tree run gives no verdict on this change: a base run in a real work tree is the first step of the row.
- **The header of `HearingStatus.tsx` says "stacked below each live camera or screen indicator" for every corner** (P4, comments only; found by the documents audit, by reading): in a bottom corner `cornerPlacement` adds to `bottom`, and `CameraLiveIndicator.tsx` stacks its screen indicator by adding to `bottom` as well (`:126-127`), so the stack grows upward there. DC-E1 says "stacked away from the selected corner, clear of the camera and screen indicators"; the older comments are not edited here. A row for #2034.
- Documented, not repaired: UH-F8 and UH-F15 are limits recorded in `docs/architecture/hearing.md` (HD-E1); UH-F11, UH-F17 and UH-F19 are closed without code, with the Architect's reasons of 2026-12-25 12:40Z.
