/**
 * AD-1378 (#1935) S1-H, review finding F4: the compact root renders no hearing state, but it arms the
 * same speech mic, so it must carry the same lifecycle: the hearing read on mount and after a repair,
 * the speech-mic re-check and the TTS playback signal. Everything heavy is mocked; the hearing store,
 * the link and the signal are real.
 */
import { act, cleanup, render } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { installRoutes, installSnapshot, SNAPSHOT_ROUTES, uninstallRoutes, fixtures, clone, type InstalledRoutes } from './helpers/ad1378Routes';
import { stopVoiceActivity } from '../audio/voiceActivity';
import { resetHearingStoreForTests, useHearingStore } from '../store/useHearingStore';
import { useStore } from '../store/useStore';

const hoisted = vi.hoisted(() => ({ listeners: new Set<(event: unknown) => void>() }));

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
vi.mock('../store/useSettingsStore', () => ({
  useSettingsStore: Object.assign(
    (sel: any) => sel({ snapshot: null, loadSnapshot: async () => {} }),
    { getState: () => ({ snapshot: null, loadSnapshot: async () => {} }) },
  ),
}));
vi.mock('../components/profile/ProfileChatTab', () => ({ ProfileChatTab: () => null }));
vi.mock('../components/YeoStarterChips', () => ({ YeoStarterChips: () => null }));
vi.mock('../components/YeoEmptyGreeting', () => ({ YeoEmptyGreeting: () => null }));
vi.mock('../components/sidebar/ThreadSidebar', () => ({ ThreadSidebar: () => null, loadSidebarCollapsed: () => false }));
vi.mock('../components/artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));

import CompactApp from '../CompactApp';

const STATE = 'GET /api/hearing/state';
const PLAYBACK = 'POST /api/audio/tts-playback';
const LABEL = 'Microphone (Brio)';

let routes: InstalledRoutes | undefined;

beforeEach(() => {
  resetHearingStoreForTests();
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
  vi.mocked(stopVoiceActivity).mockClear();
});

afterEach(() => {
  cleanup();
  hoisted.listeners.clear();
  uninstallRoutes(routes);
  routes = undefined;
  resetHearingStoreForTests();
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
});

describe('the compact root carries the hearing lifecycle', () => {
  it('the_compact_root_reads_hearing_on_mount_and_after_a_repair', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState }, ...SNAPSHOT_ROUTES });
    installSnapshot();
    render(<CompactApp />);
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(1));
    await vi.waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));

    act(() => { useStore.setState({ liveRepairEpoch: useStore.getState().liveRepairEpoch + 1 }); });
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(2));
    await vi.waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));

    act(() => { useStore.setState({ liveGeneration: 'c'.repeat(32) }); });
    await vi.waitFor(() => expect(routes!.callsTo(STATE)).toHaveLength(3));
  });

  it('the_compact_root_stops_speech_when_hearing_now_names_its_device', async () => {
    const elsewhere = clone(fixtures.hearingStateLabelDiffers);
    elsewhere.input.device = 'Some other device';
    const names = clone(fixtures.hearingStateLabelDiffers);
    names.input.device = LABEL;
    routes = installRoutes({ [STATE]: [{ body: elsewhere }, { body: names }] });
    render(<CompactApp />);
    await vi.waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));
    useHearingStore.getState().setSpeech({ label: LABEL, channelCount: 1, armed: true, refusal: null });
    // The mount's own stop (the vad setting is off) is not the re-check's.
    vi.mocked(stopVoiceActivity).mockClear();

    act(() => { useStore.setState({ liveRepairEpoch: 1 }); });

    await vi.waitFor(() => expect(vi.mocked(stopVoiceActivity)).toHaveBeenCalledTimes(1));
    expect(useHearingStore.getState().speech).toEqual({
      label: LABEL, channelCount: 1, armed: false, refusal: { kind: 'hearing_input', label: LABEL },
    });
  });

  it('the_compact_root_posts_the_tts_signal', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState }, [PLAYBACK]: { status: 204 } });
    render(<CompactApp />);
    expect(hoisted.listeners.size).toBe(1);

    for (const listener of [...hoisted.listeners]) {
      listener({ type: 'start', agent_id: 'counselor-0', source: 'server', utterance_id: 7, expected_ms: 2500 });
    }

    await vi.waitFor(() => expect(routes!.callsTo(PLAYBACK)).toHaveLength(1));
    expect(routes!.callsTo(PLAYBACK)[0].body).toEqual({
      agent_id: 'counselor-0', utterance_id: '7', state: 'start', expected_s: 2.5,
    });
  });

  it('the_compact_root_renders_no_hearing_state', async () => {
    routes = installRoutes({ [STATE]: { body: fixtures.hearingState } });
    const { container } = render(<CompactApp />);
    await vi.waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));
    expect(container.querySelector('[data-testid^="hearing-"]')).toBeNull();
    expect(container.querySelector('[role="region"]')).toBeNull();
  });
});
