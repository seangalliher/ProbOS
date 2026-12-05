/* ProbOS HXI -- the profile's Kokoro voice picker (AD-738f S2b, 10B.2)
 *
 * The real ProfileInfoTab. Module doubles: `audio/voice` replaced whole (`getServerVoiceCatalogue` answers per case,
 * `getAvailableVoices` lists one browser voice, `speakResponse` and `flushSpeechQueue` are spies) and the store (as
 * ProfileInfoTab.langFilter.test.tsx). Global double: `fetch` (`vi.stubGlobal`), which records its requests and
 * answers 200 `{}`, or a voice proposal on the propose route. Each case asserts its premise (the picker is on screen
 * with the catalogue the case needs, and the state it acts on) before it acts. The stubs and mocks are put back after
 * each case.
 */
import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  getAvailableVoices,
  getServerVoiceCatalogue,
  speakResponse,
  type ServerVoiceCatalogue,
} from '../../../audio/voice';
import type { Agent, AgentProfileData } from '../../../store/types';
import { ProfileInfoTab } from '../ProfileInfoTab';

vi.mock('../../../audio/voice', () => ({
  flushSpeechQueue: vi.fn(),
  getAvailableVoices: vi.fn(() => [{ name: 'Browser Voice' }]),
  getServerVoiceCatalogue: vi.fn(),
  speakResponse: vi.fn(),
}));

vi.mock('../../../store/useStore', () => {
  const _state = {
    wardRoomDmChannels: [],
    refreshWardRoomDmChannels: vi.fn(),
    activeGame: null,
    challengeAgent: vi.fn(),
  };
  const useStore = ((selector: (s: typeof _state) => unknown) =>
    selector(_state)) as unknown as { getState: () => typeof _state };
  useStore.getState = () => _state;
  return { useStore };
});

const KOKORO = {
  backend: 'kokoro',
  voices: [
    { name: 'af_heart', lang: 'en-US', gender: 'female', grade: 'A', license: 'Apache-2.0' },
    { name: 'af_bella', lang: 'en-US', gender: 'female', grade: 'A-', license: 'Apache-2.0' },
    { name: 'bf_emma', lang: 'en-GB', gender: 'female', grade: 'B-', license: 'Apache-2.0' },
    { name: 'am_liam', lang: 'en-US', gender: 'male', grade: 'D', license: 'Apache-2.0' },
  ],
  current: 'af_heart',
  roleVoices: { counselor: 'af_bella' },
  licenseNote: "Kokoro-82M's weights and voices are Apache-2.0 (hexgrad/Kokoro-82M). Its model card says it was "
    + 'trained on permissive and public-domain audio and on synthetic audio from closed TTS models; it does not say '
    + 'which audio trained which voice.',
  gradeNote: "Grade: the model author's estimate of the quality and quantity of a voice's training data (VOICES.md), "
    + 'from A (best) to F.',
} satisfies ServerVoiceCatalogue;

const PIPER: ServerVoiceCatalogue = {
  backend: 'piper',
  voices: [
    { name: 'en_US-amy-medium', lang: 'en_US', voice: 'amy', quality: 'medium', size_mb: 60.3 },
    { name: 'en_GB-alan-low', lang: 'en_GB', voice: 'alan', quality: 'low', size_mb: 59.8 },
  ],
};

const BROWSER_NAME = 'Microsoft Aria Online (Natural)';

type VoiceProfileOverride = Partial<NonNullable<AgentProfileData['voiceProfile']>>;

const agent = (agentType: string): Agent => ({
  id: 'a1', agentType, callsign: 'Ezri', displayName: 'Counselor', pool: 'crew', state: 'active',
  confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
});

const profileData = (voiceProfile: VoiceProfileOverride): AgentProfileData =>
  ({
    rank: 'lieutenant',
    agencyLevel: 'autonomous',
    department: 'medical',
    callsign: 'Ezri',
    displayName: 'Counselor',
    specialization: ['counseling'],
    personality: {},
    proactiveCooldown: null,
    isCrew: true,
    tier: 'domain',
    pool: 'crew',
    hebbianConnections: [],
    memoryCount: 0,
    uptime: 0,
    voiceProfile: { voice_name: '', pitch: 0.9, rate: 0.95, volume: 0.8, wake_phrase: '', ...voiceProfile },
  }) as unknown as AgentProfileData;

let requests: Array<{ url: string; method: string; body: string | null }> = [];
let proposedVoice = 'Aria';

const puts = () => requests.filter(r => r.method === 'PUT');
const serve = (catalogue: ServerVoiceCatalogue | null): void => {
  vi.mocked(getServerVoiceCatalogue).mockResolvedValue(catalogue);
};
const voiceSelect = (): HTMLSelectElement => screen.getByLabelText('Voice selector') as HTMLSelectElement;
const optionLabels = (select: HTMLSelectElement): string[] => Array.from(select.options).map(o => o.textContent ?? '');
const optionValues = (select: HTMLSelectElement): string[] => Array.from(select.options).map(o => o.value);
const detailsBlock = (): HTMLElement => screen.getByTestId('ad738f-voice-details');

function renderTab(agentType = 'CognitiveAgent', voiceProfile: VoiceProfileOverride = {}): void {
  render(<ProfileInfoTab profileData={profileData(voiceProfile)} agent={agent(agentType)} />);
}

// The Kokoro catalogue has arrived when its details block is on screen.
async function openKokoro(agentType?: string, voiceProfile?: VoiceProfileOverride): Promise<HTMLSelectElement> {
  renderTab(agentType, voiceProfile);
  await screen.findByTestId('ad738f-voice-details');
  return voiceSelect();
}

async function propose(voice: string): Promise<HTMLElement> {
  proposedVoice = voice;
  const button = screen.getByLabelText('Propose voice') as HTMLButtonElement;
  await waitFor(() => expect(button.disabled).toBe(false));
  fireEvent.click(button);
  const region = await screen.findByRole('region', { name: 'Voice proposal preview' });
  expect(region.textContent).toContain(voice || '(default)');
  return region;
}

beforeEach(() => {
  requests = [];
  proposedVoice = 'Aria';
  vi.stubGlobal('fetch', vi.fn(async (url: string | URL | Request, init?: RequestInit) => {
    const target = String(url);
    const body = init?.body;
    requests.push({ url: target, method: init?.method ?? 'GET', body: typeof body === 'string' ? body : null });
    return target.endsWith('/voice-profile/propose')
      ? new Response(JSON.stringify({
        agent_id: 'a1',
        voice_profile: { voice_name: proposedVoice, pitch: 1.05, rate: 0.92, volume: 0.85 },
        rationale: 'warm cadence',
      }), { status: 200 })
      : new Response('{}', { status: 200 });
  }));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

describe('AD-738f S2b the profile voice picker under Kokoro', () => {
  it('P1 kokoro lists only catalogue voices with gender, accent and grade', async () => {
    expect(vi.mocked(getAvailableVoices)().map(v => v.name)).toEqual(['Browser Voice']);
    serve(KOKORO);
    const select = await openKokoro();
    expect(optionValues(select)).toEqual(['', 'af_heart', 'af_bella', 'bf_emma', 'am_liam']);
    expect(optionLabels(select).slice(1)).toEqual([
      "af_heart (female, US English, grade A, ship's voice)",
      'af_bella (female, US English, grade A-)',
      'bf_emma (female, British English, grade B-)',
      'am_liam (male, US English, grade D)',
    ]);
    expect(optionLabels(select)).not.toContain('Browser Voice');
  });

  it("P2 the empty choice names the role voice, or the ship's voice", async () => {
    const cases: Array<[ServerVoiceCatalogue, string, string]> = [
      [KOKORO, 'counselor', 'Role voice (af_bella)'],
      [KOKORO, 'unknown_role', "Ship's voice (af_heart)"],
      [KOKORO, 'constructor', "Ship's voice (af_heart)"],
      [{ ...KOKORO, current: '' }, 'unknown_role', "Ship's voice"],
    ];
    for (const [catalogue, agentType, label] of cases) {
      serve(catalogue);
      const select = await openKokoro(agentType);
      expect(select.value, agentType).toBe('');
      expect(select.selectedOptions[0]?.textContent, agentType).toBe(label);
      cleanup();
    }
  });

  it("P3 the details show the licence and are the select's description", async () => {
    serve(KOKORO);
    const select = await openKokoro('counselor');
    expect(select.value).toBe('');
    expect(detailsBlock().id).not.toBe('');
    expect(select.getAttribute('aria-describedby')).toBe(detailsBlock().id);
    expect(detailsBlock().textContent).toContain('Kokoro voice af_bella. License: Apache-2.0. Grade A-.');
    expect(detailsBlock().textContent).toContain(KOKORO.gradeNote);
    expect(detailsBlock().textContent).toContain(KOKORO.licenseNote);

    fireEvent.change(select, { target: { value: 'bf_emma' } });
    expect(select.value).toBe('bf_emma');
    expect(detailsBlock().textContent).toContain('Kokoro voice bf_emma. License: Apache-2.0. Grade B-.');
    expect(detailsBlock().textContent).not.toContain('af_bella');
  });

  it('P4 a stored non-Kokoro name shows as what it is', async () => {
    // `af_unknown` has the shape of a Kokoro id but is not in the catalogue: the server ignores it like a browser name.
    const cases: Array<[ServerVoiceCatalogue, string, string, string]> = [
      [KOKORO, 'counselor', 'af_bella', BROWSER_NAME],
      [KOKORO, 'unknown_role', 'af_heart', BROWSER_NAME],
      [{ ...KOKORO, current: '' }, 'unknown_role', "the ship's voice", BROWSER_NAME],
      [KOKORO, 'counselor', 'af_bella', 'af_unknown'],
    ];
    for (const [catalogue, agentType, speaks, stored] of cases) {
      const label = `${agentType} ${stored}`;
      serve(catalogue);
      const select = await openKokoro(agentType, { voice_name: stored });
      expect(optionValues(select).filter(v => v !== stored), label)
        .toEqual(['', 'af_heart', 'af_bella', 'bf_emma', 'am_liam']);
      expect(select.value, label).toBe(stored);
      expect(select.selectedOptions[0]?.textContent, label).toBe(`${stored} (not a Kokoro voice)`);
      expect(detailsBlock().textContent, label)
        .toContain(`${stored} is not a Kokoro voice: Kokoro ignores it and speaks ${speaks}.`);
      cleanup();
    }
  });

  it('P5 choosing a Kokoro voice PUTs it and keeps the other fields', async () => {
    serve(KOKORO);
    const select = await openKokoro('counselor', { pitch: 1.1, rate: 0.8, volume: 0.6, wake_phrase: 'hey kira' });
    expect(select.value).toBe('');
    expect(optionValues(select)).toContain('bf_emma');
    expect(puts()).toEqual([]);

    fireEvent.change(select, { target: { value: 'bf_emma' } });

    expect(select.value).toBe('bf_emma');
    expect(puts()).toHaveLength(1);
    expect(puts()[0]?.url).toBe('/api/agent/a1/voice-profile');
    expect(JSON.parse(puts()[0]?.body ?? '')).toEqual({
      voice_name: 'bf_emma', pitch: 1.1, rate: 0.8, volume: 0.6, wake_phrase: 'hey kira', proposal_rationale: '',
    });
  });

  it('P6 without a server catalogue nothing new renders', async () => {
    serve(null);
    renderTab();
    await waitFor(() => expect(optionLabels(voiceSelect())).toContain('Browser Voice'));
    const select = voiceSelect();
    expect(optionLabels(select)).toEqual(['(global default)', 'Browser Voice']);
    expect(screen.queryByTestId('ad738f-voice-details')).toBeNull();
    expect(select.hasAttribute('aria-describedby')).toBe(false);
    expect(within(await propose('Aria')).queryByTestId('ad738f-proposal-not-kokoro')).toBeNull();
  });

  it('P7 piper keeps its quality labels', async () => {
    serve(PIPER);
    renderTab();
    await waitFor(() => expect(voiceSelect().options.length).toBeGreaterThan(1));
    const select = voiceSelect();
    expect(optionValues(select)).toEqual(['', 'en_US-amy-medium', 'en_GB-alan-low']);
    expect(optionLabels(select)).toEqual(['(global default)', 'en_US-amy-medium (medium)', 'en_GB-alan-low (low)']);
    expect(screen.queryByTestId('ad738f-voice-details')).toBeNull();
    expect(select.hasAttribute('aria-describedby')).toBe(false);
    expect(within(await propose('Aria')).queryByTestId('ad738f-proposal-not-kokoro')).toBeNull();
  });

  it('P8 a proposal naming a non-Kokoro id is marked', async () => {
    serve(KOKORO);
    await openKokoro('counselor');
    expect(screen.queryByRole('region', { name: 'Voice proposal preview' })).toBeNull();

    const marked = within(await propose('Aria')).getByTestId('ad738f-proposal-not-kokoro');
    expect(marked.textContent).toBe(' (not a Kokoro voice; ignored)');
    expect(marked.previousElementSibling?.textContent).toBe('Aria');

    // A name with the shape of a Kokoro id that the catalogue does not list is ignored by the server too.
    fireEvent.click(screen.getByLabelText('Reject voice proposal'));
    await waitFor(() => expect(screen.queryByRole('region', { name: 'Voice proposal preview' })).toBeNull());
    const lookalike = within(await propose('af_unknown')).getByTestId('ad738f-proposal-not-kokoro');
    expect(lookalike.previousElementSibling?.textContent).toBe('af_unknown');

    for (const unmarked of ['bf_emma', '']) {
      fireEvent.click(screen.getByLabelText('Reject voice proposal'));
      await waitFor(() => expect(screen.queryByRole('region', { name: 'Voice proposal preview' })).toBeNull());
      const region = await propose(unmarked);
      expect(within(region).queryByTestId('ad738f-proposal-not-kokoro'), `proposed '${unmarked}'`).toBeNull();
    }
  });

  it('P9 Test auditions the chosen voice through speakResponse', async () => {
    serve(KOKORO);
    const select = await openKokoro('counselor');
    fireEvent.change(select, { target: { value: 'bf_emma' } });
    expect(select.value).toBe('bf_emma');
    expect(speakResponse).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: 'Test' }));

    expect(speakResponse).toHaveBeenCalledTimes(1);
    expect(speakResponse).toHaveBeenCalledWith(
      'This is how I sound.',
      expect.objectContaining({ voice_name: 'bf_emma' }),
      'a1',
    );
  });
});
