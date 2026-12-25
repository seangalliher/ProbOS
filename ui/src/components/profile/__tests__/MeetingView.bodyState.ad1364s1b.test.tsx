/** AD-1364 S1b (#1874): a tile gives its avatar the body state that belongs to its status. */
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useStore } from '../../../store/useStore';
import type { Agent } from '../../../store/types';

vi.mock('@react-three/fiber', () => ({
  Canvas: ({ children }: any) => <div>{children}</div>,
  useFrame: () => {},
  useThree: (select: any) => select({
    camera: { position: { set: () => {} }, lookAt: () => {}, updateProjectionMatrix: () => {} },
  }),
}));
vi.mock('../../../avatars/useFleetAvatarTelemetry', () => ({ useFleetAvatarTelemetry: () => {} }));
vi.mock('../CrewVRM', () => ({
  CrewVRM: (props: any) => <div data-testid={`crew-vrm-${props.agentId}`} data-body={props.bodyState ?? 'none'} />,
}));

import type { CallStatusKind } from '../callStatus';
import { MeetingView } from '../MeetingView';

const HOST = 'a1';
const PEER = 'a2';

const status = (kind: CallStatusKind) => ({ agentId: HOST, status: { kind, text: '', announcement: '' } });
const body = (id = HOST): string | null => screen.getByTestId(`crew-vrm-${id}`).getAttribute('data-body');

function seed(participants: string[]): void {
  const agent = (id: string): Agent => ({
    id, agentType: 'crew', callsign: id, displayName: '', pool: 'bridge', state: 'active', confidence: 1, trust: 0.5,
    tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as unknown as Agent);
  useStore.setState({
    agents: new Map([[HOST, agent(HOST)], [PEER, agent(PEER)]]),
    chatThreads: new Map([['t1', {
      id: 't1', title: 'Call', participants, created_at: 0, last_active_at: 0, metadata: {},
    }]]),
  });
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async () => ({
    ok: true, status: 200, json: async () => ({ appearance: { vrm_url: 'Host.vrm' } }),
  })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState({ agents: new Map(), chatThreads: new Map() });
});

describe('AD-1364 S1b the body state of a tile', () => {
  it('M1 each status has its body state', async () => {
    seed(['captain', HOST]);
    const view = render(<MeetingView threadId="t1" callStatus={status('idle')} />);
    await screen.findByTestId(`crew-vrm-${HOST}`);
    for (const [kind, state] of [
      ['idle', 'idle'], ['listening', 'listening'], ['heard', 'thinking'], ['thinking', 'thinking'],
      ['still_thinking', 'thinking'], ['speaking', 'talking'], ['failed', 'idle'],
    ] as const) {
      view.rerender(<MeetingView threadId="t1" callStatus={status(kind)} />);
      expect(body(), kind).toBe(state);
    }
  });

  it('M2 reduced motion gives none', async () => {
    seed(['captain', HOST]);
    const moving = render(<MeetingView threadId="t1" callStatus={status('speaking')} />);
    await screen.findByTestId(`crew-vrm-${HOST}`);
    expect(body(), 'premise: with motion there is one').toBe('talking');
    moving.unmount();
    vi.stubGlobal('matchMedia', () => ({
      matches: true, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {},
    }));
    render(<MeetingView threadId="t1" callStatus={status('speaking')} />);
    await screen.findByTestId(`crew-vrm-${HOST}`);
    expect(body()).toBe('none');
  });

  it('M3 in a group the speaker talks and the others are idle', async () => {
    seed(['captain', HOST, PEER]);
    render(<MeetingView threadId="t1" speakingAgentId={PEER} />);
    await screen.findByTestId(`crew-vrm-${HOST}`);
    await screen.findByTestId(`crew-vrm-${PEER}`);
    expect(body(HOST)).toBe('idle');
    expect(body(PEER)).toBe('talking');
  });
});
