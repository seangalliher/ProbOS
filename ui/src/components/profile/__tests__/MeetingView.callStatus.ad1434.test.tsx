/** AD-1434 (#2261): a tile draws the call status it is given: text, ring, announcement and the avatar's prop. */
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

vi.mock('@react-three/fiber', () => ({
  Canvas: ({ children }: any) => <div data-testid="canvas">{children}</div>,
  useFrame: () => {},
  useThree: (sel: any) => sel({
    camera: { position: { set: () => {} }, lookAt: () => {}, updateProjectionMatrix: () => {} },
  }),
}));
vi.mock('../../../avatars/useFleetAvatarTelemetry', () => ({ useFleetAvatarTelemetry: () => {} }));
vi.mock('../CrewVRM', () => ({
  CrewVRM: (props: any) => <div data-testid={`crew-vrm-${props.agentId}`} data-status={props.callStatus ?? 'none'} />,
}));

import { MeetingView } from '../MeetingView';

const HOST = 'a1';
const PEER = 'a2';
const LISTENING = { kind: 'listening', text: 'Listening', announcement: 'Listening' } as const;
const HEARD = { kind: 'heard', text: '\u201csecret words\u201d', announcement: 'Heard you' } as const;
const THINKING = { kind: 'thinking', text: 'Thinking\u2026', announcement: 'Thinking' } as const;
const STILL = { kind: 'still_thinking', text: 'Still thinking\u2026', announcement: 'Still thinking' } as const;
const SPEAKING = { kind: 'speaking', text: '', announcement: '' } as const;
const FAILED = { kind: 'failed', text: 'No reply came', announcement: 'No reply came' } as const;

function agent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active', confidence: 1, trust: 0.5,
    tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as unknown as Agent;
}

/** `vrm`: whether GET /api/agent/<id>/profile (MeetingView's AvatarSlot) names an avatar file. */
function seed(participants: string[], vrm: boolean): void {
  const thread: AD791aChatThreadView = {
    id: 't1', title: 'Call', participants, created_at: 0, last_active_at: 0, metadata: { meeting_active: true },
  };
  useStore.setState({
    agents: new Map([[HOST, agent(HOST, 'Host')], [PEER, agent(PEER, 'Peer')]]),
    chatThreads: new Map([['t1', thread]]),
  });
  vi.stubGlobal('fetch', vi.fn(async () => ({
    ok: true, status: 200, json: async () => (vrm ? { appearance: { vrm_url: 'Host.vrm' } } : {}),
  })));
}

const slot = (id = HOST): HTMLElement => screen.getByTestId(`avatar-slot-${id}`);
const box = (id = HOST): HTMLElement => slot(id).querySelector('[data-dim]') as HTMLElement;
const line = (): HTMLElement => screen.getByTestId(`call-status-${HOST}`);
const words = (): string | null => screen.getByTestId(`call-status-text-${HOST}`).textContent;
const announced = (): string | null => line().firstElementChild!.textContent;

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState({ agents: new Map(), chatThreads: new Map() });
});

describe('AD-1434 MeetingView call status', () => {
  it('M1 the text, the ring and the avatar follow one status', async () => {
    seed(['captain', HOST], true);
    const view = render(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: LISTENING }} />);
    const avatar = await screen.findByTestId(`crew-vrm-${HOST}`);
    expect(vi.mocked(fetch).mock.calls.map(([url]) => String(url))).toEqual([`/api/agent/${HOST}/profile`]);
    for (const [status, ring] of [
      [LISTENING, ''], [HEARD, ''], [THINKING, 'meetingThinkingPulse'], [STILL, 'meetingThinkingPulse'],
      [SPEAKING, 'meetingSpeakingPulse'], [FAILED, ''],
    ] as const) {
      view.rerender(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status }} />);
      expect(words(), status.kind).toBe(status.text);
      expect(slot().getAttribute('data-call-status'), status.kind).toBe(status.kind);
      expect(avatar.getAttribute('data-status'), status.kind).toBe(status.kind);
      expect(slot().getAttribute('data-speaking'), status.kind).toBe(String(status.kind === 'speaking'));
      if (ring === '') expect(box().style.animation, status.kind).toBe('');
      else expect(box().style.animation, status.kind).toContain(ring);
      expect(box().style.outline.includes('dashed'), status.kind).toBe(ring === 'meetingThinkingPulse');
    }
  });

  it('M2 a member with no 3D avatar gets the same text and ring', async () => {
    seed(['captain', HOST], false);
    render(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: THINKING }} />);
    expect(screen.queryByTestId(`crew-vrm-${HOST}`)).toBeNull();
    expect(words()).toBe('Thinking\u2026');
    expect(box().style.outline).toContain('dashed');
    expect(box().style.animation).toContain('meetingThinkingPulse');
  });

  it('M3 reduced motion keeps the text and the outline, and stops the pulse and the avatar cue', async () => {
    seed(['captain', HOST], true);
    vi.stubGlobal('matchMedia', () => ({
      matches: true, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {},
    }));
    render(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: THINKING }} />);
    const avatar = await screen.findByTestId(`crew-vrm-${HOST}`);
    expect(words()).toBe('Thinking\u2026');
    expect(box().style.outline).toContain('dashed');
    expect(box().style.animation).toBe('');
    expect(avatar.getAttribute('data-status')).toBe('none');
  });

  it('M4 a status is announced once, politely, and without the Captain\'s words', () => {
    seed(['captain', HOST], false);
    const view = render(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: HEARD }} />);
    expect(line().getAttribute('role')).toBe('status');
    expect(announced()).toBe('Host: Heard you');
    expect(screen.getByTestId(`call-status-text-${HOST}`).getAttribute('aria-hidden')).toBe('true');
    const changes = new MutationObserver(() => {});
    changes.observe(line(), { childList: true, characterData: true, subtree: true });
    view.rerender(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: { ...HEARD } }} />);
    expect(changes.takeRecords()).toHaveLength(0);
    view.rerender(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: THINKING }} />);
    expect(changes.takeRecords().length).toBeGreaterThan(0);
    expect(announced()).toBe('Host: Thinking');
    view.rerender(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: SPEAKING }} />);
    expect(announced()).toBe('');
    changes.disconnect();
  });

  it('M5 a group tile shows only who speaks, with no status line and no extra height', () => {
    seed(['captain', HOST, PEER], false);
    const view = render(<MeetingView threadId="t1" speakingAgentId={PEER} />);
    expect(slot(HOST).getAttribute('data-call-status')).toBe('idle');
    expect(slot(PEER).getAttribute('data-call-status')).toBe('speaking');
    expect(screen.queryByTestId(`call-status-${HOST}`)).toBeNull();
    expect(screen.queryByTestId(`call-status-${PEER}`)).toBeNull();
    expect(slot(HOST).style.height).toBe('160px');
    view.rerender(<MeetingView threadId="t1" callStatus={{ agentId: HOST, status: LISTENING }} />);
    expect(slot(HOST).style.height).toBe('190px');
    expect(slot(PEER).style.height).toBe('160px');
  });
});
