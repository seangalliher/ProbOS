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
