/** BF-1212 (#2034 F501): the group's call button says what the vessel did not confirm, and "Meeting ended" follows a confirmed End.
 * H-1 is the case of #2034 F95. The header, the stores and the thread requests are real. There are two doubles. `fetch`
 * (`ad1378Routes`) answers with the bodies of the vessel's `to_dict`. A recording `onCallStarted` stands for `claimStartedCall` of
 * `ProfileChatTab`, without its checks of the mount and of the open thread, and takes no call.
 * BF-1218 (#2034 F502) has its own describe, with a third double: the clock.
 * `uninstallRoutes` fails a case that asked for an unlisted request. */
import { act, cleanup, fireEvent, render, screen, type RenderResult } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import {
  installRoutes, uninstallRoutes, type InstalledRoutes, type RecordedCall, type RouteHandler, type RouteSpec,
} from '../../../__tests__/helpers/ad1378Routes';
import { applyCallLiveNotice } from '../../../store/callLiveSync';
import type { Agent } from '../../../store/types';
import { useStore, type AD791aChatThreadView } from '../../../store/useStore';
import { RESOURCE_TIMEOUT_MS } from '../../../utils/resourceState';
import { GroupChatHeader } from '../GroupChatHeader';

const T = 'bf1212-room';
const PATCH = `PATCH /api/threads/${T}`;
const POST = `POST /api/threads/${T}/messages`;
const START_NOTE = 'The vessel did not confirm the call. Press Start call to try again.';
const END_NOTE = 'The vessel did not confirm the end of the call. Press End call to try again.';

/** The requests, as `ledger()` gives them. */
const START = ['PATCH', { meeting_active: true }];
const END = ['PATCH', { meeting_active: false }];
const LINE = ['POST', {
  author_id: 'system', role: 'system', body: 'Meeting ended — 2 participants: Vex, Bones.',
  metadata: { meeting_end: true, participant_count: 2 },
}];

type Failure = '503' | 'null' | 'no answer' | 'unchanged';

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0], department: 'science',
  } as Agent;
}

/** `ChatThread.to_dict` (`src/probos/threads/__init__.py:180-196`): an End takes both call keys out. */
function room(live: boolean): AD791aChatThreadView {
  return {
    id: T, title: 'New group chat', participants: ['captain', 'a1', 'a2'], project_id: null, task_id: null,
    pinned: false, archived: false, personality_override: null, workspace_root: null,
    created_at: 1798761600, last_active_at: 1798761600, preprompt: null, model: null,
    metadata: live ? { meeting_active: true, meeting_started_after: 4 } : {},
  };
}

const REFUSED: RouteSpec = { status: 503, body: { detail: 'Chat thread store not available' } };
const confirmed = (call: RecordedCall): RouteSpec => ({ body: room((call.body as { meeting_active: boolean }).meeting_active) });
/** `ChatThreadMessage.to_dict` (`:209-218`). */
const appended = (call: RecordedCall): RouteSpec => ({
  body: { id: 'bf1212-line', thread_id: T, created_at: 1798761601, ...(call.body as Record<string, unknown>) },
});
/** A write that changes nothing. By reading, the vessel's own answer always carries the flag it was sent, unless another press falls between. */
function failing(failure: Failure, live: boolean): RouteHandler {
  const answers: Record<Failure, RouteHandler> = {
    '503': REFUSED,
    null: { body: null },
    'no answer': () => Promise.reject(new TypeError('Failed to fetch')),
    unchanged: { body: room(live) },
  };
  return answers[failure];
}

let routes: InstalledRoutes;
/** Each call of `onCallStarted`: the thread, and whether the store showed the call live at that moment. */
let started: Array<[string, boolean]>;

const shownLive = (): boolean => Boolean(useStore.getState().chatThreads.get(T)?.metadata?.meeting_active);
const ledger = (): unknown[] => routes.calls.map((call) => [call.method, call.body]);
const toggle = (): HTMLElement => screen.getByTestId('meeting-toggle');

function seed(rooms: AD791aChatThreadView[]): void {
  useStore.setState({
    agents: new Map([['a1', mkAgent('a1', 'Vex')], ['a2', mkAgent('a2', 'Bones')], ['a3', mkAgent('a3', 'Rix')]]),
    chatThreads: new Map(rooms.map((thread) => [thread.id, thread])),
  });
}

function open(live: boolean): RenderResult {
  seed([room(live)]);
  const view = render(<GroupChatHeader threadId={T} onCallStarted={(id) => { started.push([id, shownLive()]); }} />);
  expectButton(live);
  expectNoNote();
  return view;
}

/** Long enough for an answer and for the request that follows it: E-2 and C-1 see their line after one pass. */
async function pass(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 10; turn += 1) await new Promise((resolve) => { setTimeout(resolve, 0); });
  });
}

async function press(): Promise<void> {
  toggle().focus();
  fireEvent.click(toggle());
  await pass();
}

/** The next write waits until `give`. */
function hold(answer: RouteSpec): { give: () => Promise<void> } {
  let release: () => void = () => {};
  const held = new Promise<RouteSpec>((resolve) => { release = () => { resolve(answer); }; });
  routes.route(PATCH, () => held);
  return { give: async () => { release(); await pass(); } };
}

function otherTabSays(live: boolean): void {
  act(() => { applyCallLiveNotice({ threadId: T, live }); });
  expectButton(live);
}

function expectButton(live: boolean): void {
  expect(toggle(), 'the button').toHaveAttribute('aria-label', live ? 'End call' : 'Start call');
}

/** The note stands last, after every control, and the button still has the focus. */
function expectNote(text: string): void {
  const note = screen.getByTestId('group-call-note');
  expect(note.textContent).toBe(text);
  expect(note).toHaveAttribute('role', 'alert');
  expect(screen.getByTestId('group-chat-header').lastElementChild).toBe(note);
  expect(toggle()).toHaveFocus();
}

function expectNoNote(): void {
  expect(screen.queryByTestId('group-call-note')).toBeNull();
}

beforeEach(() => {
  started = [];
  useStore.setState(useStore.getInitialState(), true);
  routes = installRoutes({ [PATCH]: confirmed, [POST]: appended });
});

afterEach(() => {
  cleanup();
  useStore.setState(useStore.getInitialState(), true);
  uninstallRoutes(routes);
});

describe('BF-1212: the call button of a group', () => {
  it.each(['503', 'null', 'no answer', 'unchanged'] as const)('E-1 [%s] an End that is not confirmed writes no line and says so', async (failure) => {
    routes.route(PATCH, failing(failure, true));
    open(true);
    await press();
    expect(routes.callsTo(PATCH), 'premise: one End was sent').toHaveLength(1);

    expect(ledger(), 'no line in the chat').toEqual([END]);
    expectNote(END_NOTE);
    expectButton(true);
    expect(started).toEqual([]);
  });

  it.each([['kept', appended], ['refused', REFUSED]] as const)('E-2 [line %s] a confirmed End is written first, then the line', async (_label, answer) => {
    routes.route(POST, answer);
    open(true);
    await press();

    expect(ledger()).toEqual([END, LINE]);
    expectButton(false);
    expectNoNote();
    expect(started).toEqual([]);
  });

  it.each(['503', 'null', 'no answer', 'unchanged'] as const)('S-1 [%s] a Start that is not confirmed says so', async (failure) => {
    routes.route(PATCH, failing(failure, false));
    open(false);
    await press();
    expect(ledger(), 'premise: one Start was sent').toEqual([START]);

    expectNote(START_NOTE);
    expectButton(false);
    expect(started).toEqual([]);
  });

  it('S-2 a confirmed Start runs as before', async () => {
    open(false);
    await press();

    expect(ledger()).toEqual([START]);
    expect(started, 'told once, before the store shows the call').toEqual([[T, false]]);
    expectButton(true);
    expectNoNote();
  });

  it('C-1 the note goes at the next press and comes back if that one fails too; the line follows the confirmed End', async () => {
    routes.route(PATCH, REFUSED);
    open(true);
    await press();
    expectNote(END_NOTE);

    const second = hold(REFUSED);
    try {
      await press();
      expect(routes.callsTo(PATCH), 'premise: the second End is waiting').toHaveLength(2);
      expectNoNote();
      expect(toggle()).toBeEnabled();
    } finally {
      await second.give();
    }
    expectNote(END_NOTE);

    routes.route(PATCH, confirmed);
    await press();
    expectNoNote();
    expectButton(false);
    expect(ledger()).toEqual([END, END, END, LINE]);
    expect(started).toEqual([]);
  });

  it.each([['End', true], ['Start', false]] as const)('L-1 [%s] the note goes when another tab does it, and stays away when that is undone', async (_label, live) => {
    routes.route(PATCH, REFUSED);
    open(live);
    await press();
    expectNote(live ? END_NOTE : START_NOTE);

    otherTabSays(!live);
    expectNoNote();

    otherTabSays(live);
    expectNoNote();
    expect(ledger()).toEqual([live ? END : START]);
    expect(started).toEqual([]);
  });

  it.each([['End', true], ['Start', false]] as const)('L-2 [%s] says nothing when another tab has done it by the time the write fails', async (_label, live) => {
    open(live);
    const waiting = hold(REFUSED);
    try {
      await press();
      expect(routes.callsTo(PATCH), 'premise: the write is waiting').toHaveLength(1);
      otherTabSays(!live);
    } finally {
      await waiting.give();
    }
    expect(ledger()).toEqual([live ? END : START]);
    expectNoNote();
    expectButton(!live);
    expect(started).toEqual([]);
  });

  it.each([['End', true], ['Start', false]] as const)('L-3 [%s] says so when the answer still carries the old state, although another tab had done it', async (_label, live) => {
    open(live);
    const waiting = hold({ body: room(live) });
    try {
      await press();
      expect(routes.callsTo(PATCH), 'premise: the write is waiting').toHaveLength(1);
      otherTabSays(!live);
    } finally {
      await waiting.give();
    }
    expect(ledger()).toEqual([live ? END : START]);
    expectNote(live ? END_NOTE : START_NOTE);
    expectButton(live);
    expect(started).toEqual([]);
  });

  it('U-1 an End that is confirmed after the header has gone still writes the line in its own chat', async () => {
    const view = open(true);
    const waiting = hold({ body: room(false) });
    try {
      await press();
      expect(routes.callsTo(PATCH), 'premise: the End is waiting').toHaveLength(1);
      view.unmount();
    } finally {
      await waiting.give();
    }
    expect(ledger()).toEqual([END, LINE]);
    expect(shownLive()).toBe(false);
    expect(started).toEqual([]);
  });

  it('H-1 (F95) the header of a chat that arrives later works, and its picker gives the focus back', () => {
    seed([]);
    render(<GroupChatHeader threadId={T} />);
    expect(screen.queryByTestId('group-chat-header'), 'premise: the store does not hold the chat').toBeNull();

    act(() => { useStore.getState().setChatThread(room(false)); });
    fireEvent.click(screen.getByTestId('add-participant-button'));
    const filter = screen.getByTestId('add-participant-filter');
    expect(filter, 'premise: the picker took the focus').toHaveFocus();

    fireEvent.keyDown(filter, { key: 'Escape' });
    expect(screen.queryByTestId('add-participant-popover')).toBeNull();
    expect(screen.getByTestId('add-participant-button')).toHaveFocus();
    expect(ledger()).toEqual([]);
  });
});

describe('BF-1218: a press of the group call button that gets no answer', () => {
  async function wait(ms: number): Promise<void> {
    await act(async () => {
      await vi.advanceTimersByTimeAsync(ms);
      for (let turn = 0; turn < 12; turn += 1) await vi.advanceTimersByTimeAsync(0);
    });
  }

  async function click(): Promise<void> {
    toggle().focus();
    fireEvent.click(toggle());
    await wait(0);
  }

  /** The next write waits; the returned function confirms it. */
  function holdConfirmed(live: boolean): () => Promise<void> {
    let answer: () => void = () => {};
    const held = new Promise<RouteSpec>((resolve) => { answer = () => { resolve({ body: room(live) }); }; });
    routes.route(PATCH, () => held);
    return async () => {
      answer();
      await wait(0);
    };
  }

  beforeEach(() => { vi.useFakeTimers(); });
  afterEach(() => { vi.useRealTimers(); });

  it.each([['End', true], ['Start', false]] as const)('W-1 [%s] says so at the deadline, and a late answer changes nothing', async (_label, live) => {
    open(live);
    const late = holdConfirmed(!live);
    try {
      await click();
      expect(ledger(), 'premise: the write is waiting').toEqual([live ? END : START]);
      await wait(RESOURCE_TIMEOUT_MS - 1);
      expectNoNote();

      await wait(1);
      expectNote(live ? END_NOTE : START_NOTE);
      expectButton(live);
    } finally {
      await late();
    }
    expect(ledger(), 'no line in the chat').toEqual([live ? END : START]);
    expectNote(live ? END_NOTE : START_NOTE);
    expectButton(live);
    expect(started).toEqual([]);
  });

  it('W-2 an End that is answered after its deadline posts no second line', async () => {
    open(true);
    const late = holdConfirmed(false);
    try {
      await click();
      expect(ledger(), 'premise: the first End is waiting').toEqual([END]);
      routes.route(PATCH, confirmed);
      await click();
      expect(ledger(), 'premise: the second End is confirmed').toEqual([END, END, LINE]);

      await wait(RESOURCE_TIMEOUT_MS);
      expectNoNote();
    } finally {
      await late();
    }
    expect(ledger()).toEqual([END, END, LINE]);
    expectNoNote();
    expectButton(false);
    expect(started).toEqual([]);
  });
});
