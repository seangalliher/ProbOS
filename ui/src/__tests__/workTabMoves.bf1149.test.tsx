/** BF-1149 (#2034 F394, F395): a blocked or failed card of the Work tab offers the moves that its work type allows. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { ProfileWorkTab } from '../components/profile/ProfileWorkTab';
import type { WorkItemView, WorkTypeDefinitionView } from '../store/types';
import { useStore } from '../store/useStore';
import {
  installWorkItemNetwork, isBefore, noAnswer, refusal, settled, typesSettled, workItem,
  type PlannedAnswer, type WorkItemNetwork,
} from './helpers/workItemNetwork';
import { BUILTIN_TYPES, FIELD_REPAIR, typesAnswer, workType } from './helpers/workTypes';

const FINAL = 'A failed item is final. To try again, create a new task.';
const NO_ACTION = 'Its work type allows no action here.';
const GENERATION = 'a'.repeat(32);

let net: WorkItemNetwork;

afterEach(async () => {
  await settled();
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  useStore.setState(useStore.getInitialState(), true);
  expect(net.unexpected).toEqual([]);
});

const mine = (id: string, title: string, overrides: Partial<WorkItemView>): WorkItemView =>
  workItem(id, title, { assigned_to: 'worf', ...overrides });

async function mount(items: WorkItemView[], ...types: PlannedAnswer[]): Promise<void> {
  net = installWorkItemNetwork(items);
  net.planTypes(...types);
  render(<ProfileWorkTab agentId="worf" />);
  await settled();
  await typesSettled();
}

// Title, its group, the header row, the card.
const cardOf = (title: string): HTMLElement => screen.getByText(title).parentElement!.parentElement!.parentElement!;

/** What a card offers and what it says in place of the buttons. */
const face = (title: string): { buttons: Array<string | null>; line: string | null } => ({
  buttons: within(cardOf(title)).queryAllByRole('button').map(button => button.textContent),
  line: within(cardOf(title)).queryByTestId(/^work-no-action-/)?.textContent ?? null,
});

const typeReads = (): number => net.reads.filter(url => url === '/api/work-types').length;
/** Whether the list in the store holds the type; `undefined` while no list was read. */
const listed = (type_id: string): boolean | undefined =>
  useStore.getState().workTypeDefinitions?.some(type => type.type_id === type_id);
// These two write the store's state of the connection. No socket is driven.
const reconnect = (): void => { act(() => { useStore.setState({ connected: true }); }); };
const disconnect = (): void => { act(() => { useStore.setState({ connected: false }); }); };

/** The item changes on the vessel, and the page hears of it. */
function becomes(item: WorkItemView, status: string): void {
  const next = { ...item, status, updated_at: 2 };
  net.items.set(item.id, next);
  act(() => { useStore.getState().applyWorkItemRecords([next]); });
}

/** A read of the types that stays unanswered until `release`. */
function heldTypes(): { answer: PlannedAnswer; release: (types: readonly WorkTypeDefinitionView[]) => Promise<void> } {
  let resolve!: (response: Response) => void;
  const pending = new Promise<Response>((done) => { resolve = done; });
  return {
    answer: () => pending,
    release: async (types) => {
      await act(async () => {
        resolve(typesAnswer(types)());
        // The store reads the answer within these turns.
        for (let turn = 0; turn < 5; turn += 1) await new Promise(next => setTimeout(next, 0));
      });
    },
  };
}

function snapshot(workforce: Record<string, unknown>): void {
  act(() => {
    useStore.getState().handleEvent({
      type: 'state_snapshot', timestamp: 1, stream: { generation: GENERATION, sequence: 0 },
      data: {
        agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0, workforce,
      },
    });
  });
}

describe('BF-1149 what a card offers', () => {
  it.each([
    ['card', 'failed', [], FINAL],
    ['card', 'blocked', [], NO_ACTION],
    ['task', 'failed', [], FINAL],
    ['task', 'blocked', ['Cancel'], null],
    ['work_order', 'failed', [], FINAL],
    ['work_order', 'blocked', ['Cancel'], null],
    ['duty', 'failed', [], FINAL],
    ['duty', 'blocked', ['Cancel'], null],
    ['incident', 'failed', [], FINAL],
    ['incident', 'blocked', ['Cancel'], null],
    ['crew_session', 'failed', [], FINAL],
    ['crew_session', 'blocked', [], NO_ACTION],
  ] as Array<[string, string, string[], string | null]>)('M-1 built-in: %s, %s', async (work_type, status, buttons, line) => {
    await mount([mine('alpha', 'Alpha', { work_type, status })]);
    expect(face('Alpha')).toEqual({ buttons, line });
    expect(listed(work_type)).toBe(true); // premise: the card follows the list, not the want of one
  });

  it.each([
    ['field_repair', 'failed', ['Cancel', 'Retry'], null],
    ['reopen_only', 'failed', ['Retry'], null],
    ['cancel_only', 'failed', ['Cancel'], null],
    ['sealed', 'failed', [], FINAL],
    ['rerouted', 'failed', [], NO_ACTION],
    ['not_in_the_list', 'failed', ['Cancel', 'Retry'], null],
    ['not_in_the_list', 'blocked', ['Cancel'], null],
  ] as Array<[string, string, string[], string | null]>)('M-2 configured or unknown: %s, %s', async (work_type, status, buttons, line) => {
    await mount([mine('alpha', 'Alpha', { work_type, status })], typesAnswer([
      ...BUILTIN_TYPES, FIELD_REPAIR,
      workType('reopen_only', 'done', 'failed>open'),
      workType('cancel_only', 'done', 'failed>cancelled'),
      workType('sealed', 'done failed', 'failed>open failed>cancelled'), // the vessel refuses a terminal status first
      workType('rerouted', 'done', 'failed>review'),
    ]));
    expect(face('Alpha')).toEqual({ buttons, line });
    expect(listed(work_type)).toBe(work_type !== 'not_in_the_list'); // premise: a list was read
  });
});

describe('BF-1149 when the types are known', () => {
  it('M-3 until the types are answered a blocked card has Cancel and a failed one nothing; then the list decides', async () => {
    const types = heldTypes();
    await mount([
      mine('alpha', 'Alpha', { status: 'failed' }),
      mine('bravo', 'Bravo', { status: 'blocked' }),
      mine('charlie', 'Charlie', { status: 'blocked', work_type: 'crew_session' }),
    ], types.answer);
    expect(face('Alpha')).toEqual({ buttons: [], line: null });
    expect(face('Bravo')).toEqual({ buttons: ['Cancel'], line: null });
    expect(face('Charlie')).toEqual({ buttons: ['Cancel'], line: null });

    await types.release(BUILTIN_TYPES);
    await waitFor(() => expect(face('Alpha')).toEqual({ buttons: [], line: FINAL }));
    expect(face('Bravo')).toEqual({ buttons: ['Cancel'], line: null });
    expect(face('Charlie')).toEqual({ buttons: [], line: NO_ACTION });
  });

  it.each([
    ['an error', refusal(503, 'Workforce engine not enabled')],
    ['no answer', noAnswer],
    ['an answer without a list', () => Response.json({ detail: 'no list here' })],
  ] as Array<[string, PlannedAnswer]>)('M-4 a failed read takes nothing away, and a change of the connection reads again: %s', async (_name, answer) => {
    await mount([mine('alpha', 'Alpha', { status: 'failed' }), mine('bravo', 'Bravo', { status: 'blocked' })], answer);
    expect(face('Alpha')).toEqual({ buttons: [], line: null });
    expect(face('Bravo')).toEqual({ buttons: ['Cancel'], line: null });
    expect(typeReads()).toBe(1);

    reconnect();
    await typesSettled();
    expect(typeReads()).toBe(2);
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });
    expect(face('Bravo')).toEqual({ buttons: ['Cancel'], line: null });
  });

  it('M-5 a snapshot as the vessel sends it leaves the types that were read', async () => {
    await mount([mine('alpha', 'Alpha', { status: 'failed', work_type: 'field_repair' })]);
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null });
    snapshot({ work_items: [], bookings: [], resources: [] });
    await settled();
    expect(useStore.getState().liveGeneration).toBe(GENERATION); // premise: the snapshot was taken
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null });
    expect(typeReads()).toBe(1);
  });

  it('M-6 a snapshot that carries a list of types replaces them, also with an empty one', async () => {
    await mount([mine('alpha', 'Alpha', { status: 'failed', work_type: 'field_repair' })]);
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null });
    snapshot({
      work_items: [], bookings: [], resources: [],
      work_types: [workType('field_repair', 'done failed', 'blocked>cancelled')],
    });
    await settled();
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });

    snapshot({ work_items: [], bookings: [], resources: [], work_types: [] });
    await settled();
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null }); // no type is known now
  });

  it('M-7 after a change of the connection the old list serves until a newer one is answered, also when reads overlap', async () => {
    const [first, third, fourth] = [heldTypes(), heldTypes(), heldTypes()];
    await mount(
      [mine('alpha', 'Alpha', { status: 'failed', work_type: 'field_repair' })],
      first.answer, noAnswer, third.answer, fourth.answer,
    );
    reconnect();
    expect(typeReads()).toBe(2);
    await first.release([FIELD_REPAIR]); // the second read got no answer, so this older one is taken
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null });
    expect(useStore.getState().workTypeDefinitions).toEqual([FIELD_REPAIR]);

    disconnect();
    reconnect();
    expect(typeReads()).toBe(4);
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null });
    const newer = [workType('field_repair', 'done failed', 'blocked>cancelled')];
    await fourth.release(newer);
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });
    expect(useStore.getState().workTypeDefinitions).toEqual(newer);
    await third.release([FIELD_REPAIR]); // older than the list that was taken
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });
    expect(useStore.getState().workTypeDefinitions).toEqual(newer);
  });
});

describe('BF-1149 while he works', () => {
  it.each([
    ['Retry', { status: 'failed', work_type: 'field_repair' }, 'open'],
    ['Cancel', { status: 'blocked' }, 'cancelled'],
  ] as Array<[string, Partial<WorkItemView>, string]>)('M-8 %s is sent and, once taken, the card leaves the list', async (name, state, status) => {
    await mount([mine('alpha', 'Alpha', state)]);
    net.plan(net.take('alpha', { status }));
    fireEvent.click(within(cardOf('Alpha')).getByRole('button', { name }));
    await waitFor(() => expect(screen.queryByText(/^Blocked \/ Failed/)).toBeNull());
    expect(net.posts).toEqual([['/api/work-items/alpha/transition', { status }]]);
  });

  it('M-9 without a blocked or failed card nothing is read; when the item fails, its card says that this is final', async () => {
    const alpha = mine('alpha', 'Alpha', { status: 'in_progress' });
    await mount([alpha]);
    expect(typeReads()).toBe(0);
    expect(face('Alpha')).toEqual({ buttons: [], line: null });

    becomes(alpha, 'failed');
    await typesSettled();
    expect(typeReads()).toBe(1);
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });
  });

  it('M-10 the item fails while its Cancel is on the way: the line stands, and the note of the refusal under it', async () => {
    const alpha = mine('alpha', 'Alpha', { status: 'blocked' });
    await mount([alpha]);
    const answer = net.hold();
    fireEvent.click(within(cardOf('Alpha')).getByRole('button', { name: 'Cancel' }));
    await waitFor(() => expect(net.posts).toEqual([['/api/work-items/alpha/transition', { status: 'cancelled' }]]));
    becomes(alpha, 'failed');
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });

    answer(refusal(404, 'Work item not found or invalid transition')());
    const note = await within(cardOf('Alpha')).findByRole('alert');
    expect(note.textContent)
      .toBe('The vessel did not confirm the cancellation (404: Work item not found or invalid transition).');
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });
    expect(isBefore(screen.getByText(FINAL), note)).toBe(true);
  });
});
