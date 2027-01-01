/** BF-1149 (#2034 F394, F395): a blocked or failed card of the Work tab offers the moves that its work type allows.
 * BF-1208 (#2034 F412, the last describe): after a state snapshot the page reads the work templates again, and every opening of
 * the Work tab or the board reads them.
 * The doubles are those of `installWorkItemNetwork`: `fetch`, and a filter on the store's own `console.error` lines. */
import type { ReactElement } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { ProfileWorkTab } from '../components/profile/ProfileWorkTab';
import WorkBoard from '../components/work/WorkBoard';
import type { WorkItemTemplateView, WorkItemView, WorkTypeDefinitionView } from '../store/types';
import { useStore, workItemReconciler } from '../store/useStore';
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

/** The store takes an answer within these turns, and the reconciler has no read left. */
async function answered(): Promise<void> {
  for (let turn = 0; turn < 5; turn += 1) await new Promise(next => setTimeout(next, 0));
  await workItemReconciler.whenIdle();
}

/** A snapshot arrives, and the reads that it starts are answered, except one that a case holds. */
async function snapshot(workforce: Record<string, unknown>): Promise<void> {
  await act(async () => {
    useStore.getState().handleEvent({
      type: 'state_snapshot', timestamp: 1, stream: { generation: GENERATION, sequence: 0 },
      data: {
        agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0, workforce,
      },
    });
    await answered();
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
    await snapshot({ work_items: [], bookings: [], resources: [] });
    await settled();
    expect(useStore.getState().liveGeneration).toBe(GENERATION); // premise: the snapshot was taken
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null });
    expect(typeReads()).toBe(1);
  });

  it('M-6 a snapshot that carries a list of types replaces them, also with an empty one', async () => {
    await mount([mine('alpha', 'Alpha', { status: 'failed', work_type: 'field_repair' })]);
    expect(face('Alpha')).toEqual({ buttons: ['Cancel', 'Retry'], line: null });
    await snapshot({
      work_items: [], bookings: [], resources: [],
      work_types: [workType('field_repair', 'done failed', 'blocked>cancelled')],
    });
    await settled();
    expect(face('Alpha')).toEqual({ buttons: [], line: FINAL });

    await snapshot({ work_items: [], bookings: [], resources: [], work_types: [] });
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

describe('BF-1208 a snapshot and the templates that were read', () => {
  /** The workforce block as the vessel sends it: no templates and no work types (src/probos/routers/workforce.py:122-126). */
  const AS_SENT = { work_items: [], bookings: [], resources: [] };
  const template = (template_id: string, name: string): WorkItemTemplateView => ({
    template_id, name, description: '', work_type: 'task', title_pattern: name, category: 'ops', estimated_tokens: 0,
    default_priority: 3, tags: [], default_steps: [], variables: [], ttl_seconds: null,
  });
  const FIRST = [template('tpl-health', 'Crew health check'), template('tpl-weekly', 'Weekly report')];
  const NEWER = [template('tpl-patrol', 'Patrol log')];
  const PICKER_FIRST = ['Crew health check', 'Weekly report', 'Cancel'];
  const PICKER_NEWER = ['Patrol log', 'Cancel'];
  const PICKER_EMPTY = ['Cancel'];
  const lists = (templates: readonly WorkItemTemplateView[]) => (): Response => Response.json({ templates });

  const templateReads = (): number => net.reads.filter(url => url === '/api/templates').length;
  /** The buttons of the open picker. No card is on the tab, so Cancel is the picker's own. */
  const offered = (): Array<string | null> =>
    within(screen.getByText('Cancel').parentElement!).getAllByRole('button').map(button => button.textContent);

  /** The Work tab is mounted, and then its template picker is opened. */
  async function openTab(): Promise<void> {
    render(<ProfileWorkTab agentId="worf" />);
    fireEvent.click(screen.getByText('From Template'));
    await act(async () => { await answered(); });
  }

  /** The same with no list read before, and with the answers of the reads planned. */
  async function openPicker(...answers: PlannedAnswer[]): Promise<void> {
    net = installWorkItemNetwork([]);
    useStore.setState({ workTemplates: null });
    net.planTemplates(...answers);
    await openTab();
  }

  /** A read of the templates that stays unanswered until `release`. */
  function heldTemplates(): { answer: PlannedAnswer; release: (answer: () => Response) => Promise<void> } {
    let resolve!: (response: Response) => void;
    const pending = new Promise<Response>((done) => { resolve = done; });
    return {
      answer: () => pending,
      release: async (answer) => {
        await act(async () => {
          resolve(answer());
          await answered();
        });
      },
    };
  }

  it('S-1 a snapshot as the vessel sends it empties the open picker, and one read fills it again', async () => {
    const second = heldTemplates();
    try {
      await openPicker(lists(FIRST), second.answer);
      expect(offered(), 'premise: the tab read the templates').toEqual(PICKER_FIRST);
      expect(templateReads(), 'premise: it read them once').toBe(1);

      await snapshot(AS_SENT);
      expect(useStore.getState().liveGeneration, 'premise: the snapshot was taken').toBe(GENERATION);
      expect(offered()).toEqual(PICKER_EMPTY);
      expect(templateReads()).toBe(2);
    } finally {
      await second.release(lists(NEWER));
    }
    expect(offered()).toEqual(PICKER_NEWER);
    expect(templateReads()).toBe(2);
  });

  it.each([
    ['an error', refusal(503, 'Workforce engine not enabled')],
    ['no answer', noAnswer],
    ['a body that is null', () => Response.json(null)],
  ] as Array<[string, PlannedAnswer]>)('S-2 [%s] when the read after a snapshot fails, opening the tab again reads the templates', async (_name, answer) => {
    await openPicker(lists(FIRST), answer, lists(NEWER));
    expect(offered(), 'premise: the tab read the templates').toEqual(PICKER_FIRST);

    await snapshot(AS_SENT);
    expect(templateReads()).toBe(2);
    expect(offered()).toEqual(PICKER_EMPTY);

    cleanup();
    await openTab();
    expect(templateReads()).toBe(3);
    expect(offered()).toEqual(PICKER_NEWER);
  });

  it('S-3 a snapshot starts no read while no list is held, and the first read still fills the picker', async () => {
    const first = heldTemplates();
    try {
      await openPicker(first.answer);
      expect(templateReads(), 'premise: the first read runs').toBe(1);
      expect(useStore.getState().workTemplates, 'premise: no list is held').toBeNull();

      await snapshot(AS_SENT);
      expect(useStore.getState().liveGeneration, 'premise: the snapshot was taken').toBe(GENERATION);
      expect(templateReads()).toBe(1);
      expect(offered()).toEqual(PICKER_EMPTY);
    } finally {
      await first.release(lists(FIRST));
    }
    expect(offered()).toEqual(PICKER_FIRST);
    expect(templateReads()).toBe(1);
  });

  it('S-4 a snapshot that carries templates replaces the list and starts no read', async () => {
    await openPicker(lists(FIRST));
    expect(offered(), 'premise: the tab read the templates').toEqual(PICKER_FIRST);

    await snapshot({ ...AS_SENT, templates: NEWER });
    expect(offered()).toEqual(PICKER_NEWER);
    expect(templateReads()).toBe(1);
  });

  it('S-5 a tab that is opened while the read after a snapshot runs reads too, and keeps its list when the older read fails', async () => {
    const older = heldTemplates();
    try {
      await openPicker(lists(FIRST), older.answer, lists(NEWER));
      await snapshot(AS_SENT);
      expect(templateReads()).toBe(2);

      cleanup();
      await openTab();
      expect(templateReads()).toBe(3);
      expect(offered()).toEqual(PICKER_NEWER);
    } finally {
      await older.release(refusal(503, 'Workforce engine not enabled'));
    }
    expect(offered()).toEqual(PICKER_NEWER);
    expect(templateReads()).toBe(3);
  });

  it('S-6 the read of a tab that was opened between two snapshots fills the picker when the read after the second one fails', async () => {
    const opening = heldTemplates();
    // The answer goes with the moment at which a read is asked for and not with its number: code that makes fewer reads gets
    // the same answer at the same moment.
    let answerNow: PlannedAnswer = lists(FIRST);
    const byMoment: PlannedAnswer = () => answerNow();
    try {
      await openPicker(byMoment, byMoment, byMoment, byMoment);
      expect(offered(), 'premise: the tab read the templates').toEqual(PICKER_FIRST);
      await snapshot(AS_SENT); // a read that starts here succeeds

      cleanup();
      answerNow = opening.answer;
      await openTab();

      answerNow = refusal(503, 'Workforce engine not enabled');
      await snapshot(AS_SENT);
      expect(offered()).toEqual(PICKER_EMPTY);
    } finally {
      await opening.release(lists(FIRST));
    }
    expect(offered()).toEqual(PICKER_FIRST);
  });

  it.each([
    ['the Work tab', <ProfileWorkTab agentId="worf" />],
    ['the board', <WorkBoard />],
  ] as Array<[string, ReactElement]>)('S-7 [%s] an opening with a list held shows it and reads once', async (_name, surface) => {
    net = installWorkItemNetwork([]);
    useStore.setState({ workTemplates: FIRST });
    net.planTemplates(lists(NEWER));
    render(surface);
    fireEvent.click(screen.getByText('From Template'));
    expect(screen.getByText('Weekly report'), 'premise: the held list is shown').toBeInTheDocument();

    await act(async () => { await answered(); });
    expect(templateReads()).toBe(1);
    expect(screen.getByText('Patrol log')).toBeInTheDocument();
    expect(screen.queryByText('Weekly report')).toBeNull();
  });
});
