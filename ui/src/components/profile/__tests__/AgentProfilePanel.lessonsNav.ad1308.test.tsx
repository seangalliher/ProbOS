/**
 * AD-1308 S1 (M2): the Lessons tab through a room opened by navigate. The harness is ProfileLessonsTab.test.tsx's: the real
 * AgentProfilePanel, the real stores and the route helper, which fails the test on a request it has no route for.
 */
import { act, cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  clone,
  fixtures,
  frame,
  GENERATION,
  installRoutes,
  SNAPSHOT_ROUTES,
  uninstallRoutes,
  type InstalledRoutes,
  type RouteHandler,
  type RouteSpec,
} from '../../../__tests__/helpers/ad1378Routes';
import { lessonFixtures as lf } from '../../../__tests__/helpers/ad1378LessonFixtures';
import { navigate } from '../../../navigation/navigate';
import { resetHearingStoreForTests } from '../../../store/useHearingStore';
import { resetLessonsStoreForTests } from '../../../store/useLessonsStore';
import { useStore } from '../../../store/useStore';
import { AgentProfilePanel } from '../AgentProfilePanel';

vi.mock('../ProfileChatTab', () => ({ ProfileChatTab: () => <div data-testid="profile-chat-tab" /> }));
vi.mock('../../artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));
vi.mock('../CrewAvatarPopout', () => ({ CrewAvatarPopout: () => null }));
vi.mock('../ProfileWorkTab', () => ({ ProfileWorkTab: () => null }));
vi.mock('../ProfileInfoTab', () => ({ ProfileInfoTab: () => null }));
vi.mock('../ProfileServiceTab', () => ({ ProfileServiceTab: () => null }));
vi.mock('../ProfileHealthTab', () => ({ ProfileHealthTab: () => null }));
vi.mock('../ProfileMemoryTab', () => ({ ProfileMemoryTab: () => null }));
vi.mock('../SelfImageTab', () => ({ SelfImageTab: () => null }));

const ID = 'counselor-0';
const THREAD = 'thread-ezri-1';
const STATUS = 'GET /api/lessons/status';
const LIST = 'GET /api/lessons';
const RECORDINGS = 'GET /api/lessons/recordings';
const PROGRESS = 'GET /api/lessons/progress';
const HEARING = 'GET /api/hearing/state';

let routes: InstalledRoutes | undefined;

// A state_snapshot replaces the agent map, so the snapshot carries the crew the room shows.
function installSnapshot(): void {
  const agents = [{
    id: ID, agent_type: 'counselor', callsign: 'Ezri', display_name: 'Ezri', pool: 'medical', state: 'idle',
    confidence: 0.7, trust: 0.7, tier: 'domain', isCrew: true,
  }];
  useStore.getState().handleEvent(frame('state_snapshot', {
    agents, connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0,
  }, 0));
}

function resetStores(): void {
  resetLessonsStoreForTests();
  resetHearingStoreForTests();
  localStorage.clear();
  useStore.setState({
    connected: true,
    liveGeneration: GENERATION,
    liveSequence: 0,
    liveRepairEpoch: 0,
    activeProfileAgent: null,
    activeProfileThreadId: null,
    profilePanelPos: { x: 100, y: 100 },
    agents: new Map(),
    threadIdByAgent: new Map([[ID, THREAD]]),
    chatThreads: new Map(),
  });
}

function progressRoute(call: { url: string }): RouteSpec {
  const params = new URL(call.url, 'http://localhost').searchParams;
  if (params.get('timeline') === 'all') return { body: lf.lessonsProgressAll };
  return { body: { ...clone(lf.lessonsProgressCurrent), phrase_key: params.get('phrase_key') } };
}

function baseRoutes(): Record<string, RouteHandler> {
  return {
    'GET /api/config/avatars-enabled': { body: { enabled: false } },
    [`GET /api/agent/${ID}/profile`]: { status: 404, body: { detail: 'not found' } },
    [STATUS]: { body: lf.lessonsStatus },
    [LIST]: { body: lf.lessonsList },
    [RECORDINGS]: { body: lf.lessonsRecordings },
    [PROGRESS]: progressRoute,
    [HEARING]: { body: fixtures.hearingState },
    ...SNAPSHOT_ROUTES,
  };
}

/** The room, closed, over a vessel that lists Ezri for lessons; the test opens it through navigate. */
function renderClosedRoom() {
  routes = installRoutes(baseRoutes());
  installSnapshot();
  render(<AgentProfilePanel />);
  expect(screen.queryByRole('region')).toBeNull();
  return userEvent.setup();
}

function openRoom(): void {
  act(() => { navigate({ kind: 'crew', agentId: ID }); });
}

beforeEach(() => {
  resetStores();
});

afterEach(() => {
  cleanup();
  uninstallRoutes(routes);
  routes = undefined;
  resetStores();
});

describe('the Lessons tab in a room opened by navigate (AD-1308 S1)', () => {
  it('a room opened by navigate shows the Lessons tab, and it opens', async () => {
    const user = renderClosedRoom();
    openRoom();
    expect(useStore.getState().activeProfileAgent).toBe(ID);
    await user.click(await screen.findByRole('button', { name: 'Lessons' }));
    expect(await screen.findByTestId('lessons-tab')).toBeInTheDocument();
  });

  it('closed on Lessons and reopened by navigate, the room shows Lessons again (S1-D1, unchanged) and focus is on the room heading', async () => {
    const user = renderClosedRoom();
    openRoom();
    await user.click(await screen.findByRole('button', { name: 'Lessons' }));
    await screen.findByTestId('lessons-tab');
    await user.click(screen.getByRole('button', { name: 'Close profile' }));
    expect(screen.queryByTestId('lessons-tab')).toBeNull();
    openRoom();
    expect(await screen.findByTestId('lessons-tab')).toBeInTheDocument();
    expect(screen.queryByTestId('profile-chat-tab')).toBeNull();
    expect(screen.getByRole('heading', { level: 2, name: 'Ezri' })).toHaveFocus();
  });
});
