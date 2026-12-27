/** BF-1146 (#2034 F308): a change of a work item that the vessel does not confirm is said on the screen it was asked from. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';

import { ProfileWorkTab } from '../components/profile/ProfileWorkTab';
import WorkBoard from '../components/work/WorkBoard';
import type { BookableResourceView, WorkItemView } from '../store/types';
import { useStore } from '../store/useStore';
import {
  installWorkItemNetwork, isBefore, noAnswer, refusal, serverError, settled, workItem,
  type PlannedAnswer, type WorkItemNetwork,
} from './helpers/workItemNetwork';

const REASON = 'Work item not found or invalid transition';

let net: WorkItemNetwork;

afterEach(async () => {
  await settled();
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  useStore.setState(useStore.getInitialState(), true);
  expect(net.unexpected).toEqual([]);
});

describe('BF-1146 the store says how a change went', () => {
  it.each([
    ['moveWorkItem', '/api/work-items/alpha/transition', { status: 'done' }, 'done'],
    ['assignWorkItem', '/api/work-items/alpha/assign', { resource_id: 'laforge' }, 'laforge'],
  ] as const)('S-1 %s returns its outcome, and reads the item back only when it was taken', async (action, url, body, argument) => {
    net = installWorkItemNetwork([workItem('alpha', 'Alpha', { work_type: 'card' })]); // an open card can go to done
    net.plan(refusal(404, REASON), serverError, noAnswer, net.take('alpha', {}));
    const change = () => useStore.getState()[action]('alpha', argument);

    await expect(change()).resolves.toEqual({ ok: false, status: 404, detail: REASON });
    await expect(change()).resolves.toEqual({ ok: false, status: 500, detail: null });
    await expect(change()).resolves.toEqual({ ok: false, status: null, detail: null });
    await expect(change()).resolves.toEqual({ ok: true });

    expect(net.posts).toEqual(Array.from({ length: 4 }, () => [url, body]));
    await settled();
    expect(net.reads).toEqual(['/api/work-items/alpha']);
  });
});

describe('BF-1146 a card dropped on the Work Board', () => {
  const NOTES = 'work-board-move-notes';

  async function mountBoard(...items: WorkItemView[]): Promise<void> {
    net = installWorkItemNetwork(items);
    render(<WorkBoard />);
    await settled();
  }

  const column = (label: string): HTMLElement => screen.getByText(label).parentElement!.parentElement!;

  function expectIn(label: string, title: string): void {
    expect(within(column(label)).getByText(title)).toBeInTheDocument();
  }

  /** Picks a card up; the returned function drops it on a column. */
  function startDrag(title: string): (label: string) => void {
    const card = screen.getByText(title).closest('[draggable="true"]') as HTMLElement;
    const data = new Map<string, string>();
    const dataTransfer = {
      setData: (type: string, value: string) => { data.set(type, value); },
      getData: (type: string) => data.get(type) ?? '',
    };
    fireEvent.dragStart(card, { dataTransfer });
    return (label) => {
      fireEvent.drop(column(label), { dataTransfer });
      if (card.isConnected) fireEvent.dragEnd(card, { dataTransfer });
    };
  }

  const dragTo = (title: string, label: string): void => startDrag(title)(label);
  const lines = (): Array<string | null> => Array.from(screen.getByTestId(NOTES).children, line => line.textContent);
  const unmoved = (title: string, label: string): string =>
    `The vessel did not confirm the move of "${title}" to ${label} (404: ${REASON}).`;

  it.each([
    ['an error with a reason', refusal(404, REASON), unmoved('Alpha', 'REVIEW')],
    ['an error with no reason', serverError,
      'The vessel did not confirm the move of "Alpha" to REVIEW (500). It may still have been made.'],
    ['no answer', noAnswer, 'No answer from the vessel for the move of "Alpha" to REVIEW. It may still have been made.'],
  ] as Array<[string, PlannedAnswer, string]>)('D-1 a move that is not confirmed says so: %s', async (_name, answer, text) => {
    await mountBoard(workItem('alpha', 'Alpha'));
    net.plan(answer);
    dragTo('Alpha', 'REVIEW');

    const alert = await screen.findByRole('alert');
    expect(screen.getByTestId(NOTES)).toBe(alert);
    expect(lines()).toEqual([text]);
    expect(isBefore(screen.getByText('CREW WORK BOARD'), alert)).toBe(true);
    expect(isBefore(alert, screen.getByText('BACKLOG'))).toBe(true);
    expect(net.posts).toEqual([['/api/work-items/alpha/transition', { status: 'review' }]]);
    expectIn('BACKLOG', 'Alpha');
  });

  it('D-2 a refusal that comes after he dropped another card is shown, and the other move stands', async () => {
    await mountBoard(workItem('alpha', 'Alpha'), workItem('bravo', 'Bravo', { status: 'in_progress' }));
    const answerAlpha = net.hold();
    net.plan(net.take('bravo', { status: 'done' }));
    dragTo('Alpha', 'REVIEW');
    await waitFor(() => expect(net.posts).toHaveLength(1));
    dragTo('Bravo', 'DONE');
    await waitFor(() => expectIn('DONE', 'Bravo'));
    expect(screen.queryByTestId(NOTES)).toBeNull();

    answerAlpha(refusal(404, REASON)());
    await screen.findByTestId(NOTES);
    expect(lines()).toEqual([unmoved('Alpha', 'REVIEW')]);
    expectIn('BACKLOG', 'Alpha');
    expectIn('DONE', 'Bravo');
  });

  it('D-3 two refused moves have a line each, in the order of their answers', async () => {
    const bravo = 'Bravo: inspect every plasma relay on deck 12';
    await mountBoard(workItem('alpha', 'Alpha'), workItem('bravo', bravo));
    const answerAlpha = net.hold();
    const answerBravo = net.hold();
    dragTo('Alpha', 'REVIEW');
    await waitFor(() => expect(net.posts).toHaveLength(1));
    dragTo(bravo, 'READY');
    await waitFor(() => expect(net.posts).toHaveLength(2));

    answerBravo(refusal(404, REASON)());
    await screen.findByTestId(NOTES);
    answerAlpha(refusal(404, REASON)());
    await waitFor(() => expect(lines()).toHaveLength(2));
    expect(lines()).toEqual([unmoved('Bravo: inspect every plasma re\u2026', 'READY'), unmoved('Alpha', 'REVIEW')]);
  });

  it('D-4 the next drop takes the line down, and a confirmed move adds none', async () => {
    await mountBoard(workItem('alpha', 'Alpha', { work_type: 'card' })); // an open card can go to done, an open task cannot
    net.plan(refusal(404, REASON));
    dragTo('Alpha', 'REVIEW');
    await screen.findByTestId(NOTES);

    const answer = net.hold();
    dragTo('Alpha', 'DONE');
    expect(screen.queryByTestId(NOTES)).toBeNull();
    await waitFor(() => expect(net.posts).toHaveLength(2));
    answer(net.take('alpha', { status: 'done' })());
    await waitFor(() => expectIn('DONE', 'Alpha'));
    expect(screen.queryByTestId(NOTES)).toBeNull();
  });

  it('D-5 Dismiss removes the line', async () => {
    await mountBoard(workItem('alpha', 'Alpha'));
    net.plan(refusal(404, REASON));
    dragTo('Alpha', 'REVIEW');
    await screen.findByTestId(NOTES);
    fireEvent.click(screen.getByRole('button', { name: 'Dismiss' }));
    expect(screen.queryByTestId(NOTES)).toBeNull();
  });

  it('D-6 a drop on the status the card has asks nothing and leaves the line alone', async () => {
    await mountBoard(workItem('alpha', 'Alpha'));
    const before = net.reads.length;
    dragTo('Alpha', 'BACKLOG');
    expect(net.reads).toHaveLength(before);
    expect(net.posts).toEqual([]);

    net.plan(refusal(404, REASON));
    dragTo('Alpha', 'REVIEW');
    await screen.findByTestId(NOTES);
    const asked = net.reads.length;
    dragTo('Alpha', 'BACKLOG');
    expect(net.reads).toHaveLength(asked);
    expect(net.posts).toHaveLength(1);
    expect(lines()).toEqual([unmoved('Alpha', 'REVIEW')]);
  });

  it('D-7 a draft dropped on Backlog becomes open', async () => {
    await mountBoard(workItem('alpha', 'Alpha', { status: 'draft', work_type: 'card' }));
    net.plan(net.take('alpha', { status: 'open' }));
    dragTo('Alpha', 'BACKLOG');
    await waitFor(() => expect(useStore.getState().workItems?.[0].status).toBe('open'));
    expect(net.posts).toEqual([['/api/work-items/alpha/transition', { status: 'open' }]]);
  });

  it('D-8 a card that moved while he dragged it is judged by the status it has now', async () => {
    const alpha = workItem('alpha', 'Alpha', { work_type: 'card' });
    await mountBoard(alpha);
    const drop = startDrag('Alpha');
    act(() => {
      const done = { ...alpha, status: 'done', updated_at: 2 };
      net.items.set('alpha', done);
      useStore.getState().applyWorkItemRecords([done]);
    });
    expectIn('DONE', 'Alpha');
    const before = net.reads.length;
    drop('DONE');
    expect(net.reads).toHaveLength(before);
    expect(net.posts).toEqual([]);

    net.plan(refusal(404, REASON));
    dragTo('Alpha', 'IN PROGRESS');
    await screen.findByTestId(NOTES);
    expect(lines()).toEqual([unmoved('Alpha', 'IN PROGRESS')]);
    expectIn('DONE', 'Alpha');
  });
});

describe("BF-1146 the Work tab's Cancel, Retry and Reassign", () => {
  const WORF: BookableResourceView = {
    resource_id: 'worf', resource_type: 'crew', agent_type: 'SecurityAgent', callsign: 'Worf', capacity: 1, calendar_id: null,
    department: 'Security', characteristics: [], display_on_board: true, active: true,
  };
  const LAFORGE: BookableResourceView = { ...WORF, resource_id: 'laforge', agent_type: 'EngineeringAgent', callsign: 'LaForge' };
  const failed = (id: string, title: string): WorkItemView => workItem(id, title, { status: 'failed', assigned_to: 'worf' });

  async function mountTab(...items: WorkItemView[]): Promise<void> {
    net = installWorkItemNetwork(items);
    useStore.setState({ bookableResources: [WORF, LAFORGE] });
    render(<ProfileWorkTab agentId="worf" />);
    await settled();
  }

  // Title, its group, the header row, the card.
  const cardOf = (title: string): HTMLElement => screen.getByText(title).parentElement!.parentElement!.parentElement!;
  const button = (title: string, name: string): HTMLElement => within(cardOf(title)).getByRole('button', { name });
  const press = (title: string, name: string): void => { fireEvent.click(button(title, name)); };
  const lineOf = (title: string): string | null => within(cardOf(title)).queryByRole('alert')?.textContent ?? null;

  it.each([
    ['Cancel', 'an error with a reason', refusal(404, REASON), 'cancelled',
      `The vessel did not confirm the cancellation (404: ${REASON}).`],
    ['Retry', 'an error with a reason', refusal(404, REASON), 'open', `The vessel did not confirm the retry (404: ${REASON}).`],
    ['Cancel', 'no answer', noAnswer, 'cancelled',
      'No answer from the vessel for the cancellation. It may still have been made.'],
  ] as Array<[string, string, PlannedAnswer, string, string]>)('T-1 %s that is not confirmed says so in the card: %s', async (name, _answer, answer, status, text) => {
    await mountTab(failed('alpha', 'Alpha'));
    net.plan(answer);
    press('Alpha', name);

    const line = await within(cardOf('Alpha')).findByRole('alert');
    expect(line.textContent).toBe(text);
    expect(isBefore(button('Alpha', 'Retry'), line)).toBe(true);
    expect(net.posts).toEqual([['/api/work-items/alpha/transition', { status }]]);
  });

  it('T-2 a reassignment that is not confirmed keeps the picker and says so under it', async () => {
    await mountTab(failed('alpha', 'Alpha'));
    press('Alpha', 'Reassign');
    fireEvent.click(await within(cardOf('Alpha')).findByRole('button', { name: 'LaForge' }));
    // Nothing was planned before the press, so the plan follows the ownership read that comes first.
    net.plan(refusal(400, 'Assignment failed (ineligible or no capacity)'));

    const line = await within(cardOf('Alpha')).findByRole('alert');
    expect(line.textContent)
      .toBe('The vessel did not confirm the reassignment to LaForge (400: Assignment failed (ineligible or no capacity)).');
    expect(isBefore(button('Alpha', 'LaForge'), line)).toBe(true);
    expect(net.posts).toEqual([['/api/work-items/alpha/assign', { resource_id: 'laforge' }]]);
  });

  it('T-3 a confirmed reassignment closes the picker', async () => {
    await mountTab(failed('alpha', 'Alpha'));
    press('Alpha', 'Reassign');
    const pick = await within(cardOf('Alpha')).findByRole('button', { name: 'LaForge' });
    // The vessel can take it only when it no longer holds the assignment that the page last read.
    net.plan(() => Response.json({ booking: {} }));
    fireEvent.click(pick);
    await waitFor(() => expect(within(cardOf('Alpha')).queryByRole('button', { name: 'LaForge' })).toBeNull());
    expect(net.posts).toHaveLength(1);
    expect(lineOf('Alpha')).toBeNull();
  });

  it('T-4 each card keeps its own line, whatever the order of the answers', async () => {
    await mountTab(failed('alpha', 'Alpha'), failed('bravo', 'Bravo'));
    const answerAlpha = net.hold();
    press('Alpha', 'Cancel');
    await waitFor(() => expect(net.posts).toHaveLength(1));
    net.plan(refusal(404, REASON));
    press('Bravo', 'Retry');
    await within(cardOf('Bravo')).findByRole('alert');
    expect(lineOf('Alpha')).toBeNull();

    answerAlpha(refusal(404, REASON)());
    await within(cardOf('Alpha')).findByRole('alert');
    expect(lineOf('Alpha')).toBe(`The vessel did not confirm the cancellation (404: ${REASON}).`);
    expect(lineOf('Bravo')).toBe(`The vessel did not confirm the retry (404: ${REASON}).`);

    net.hold();
    press('Bravo', 'Retry');
    await waitFor(() => expect(net.posts).toHaveLength(3));
    expect(lineOf('Bravo')).toBeNull();
    expect(lineOf('Alpha')).toBe(`The vessel did not confirm the cancellation (404: ${REASON}).`);
  });

  it('T-5 the next press takes the line down, and its own failure brings a new one', async () => {
    await mountTab(failed('alpha', 'Alpha'));
    net.plan(refusal(404, REASON));
    press('Alpha', 'Retry');
    await within(cardOf('Alpha')).findByRole('alert');

    const answer = net.hold();
    press('Alpha', 'Retry');
    await waitFor(() => expect(net.posts).toHaveLength(2));
    expect(lineOf('Alpha')).toBeNull();
    answer(serverError());
    await within(cardOf('Alpha')).findByRole('alert');
    expect(lineOf('Alpha')).toBe('The vessel did not confirm the retry (500). It may still have been made.');
  });

  it.each([
    ['is still in Blocked / Failed', null, 'Bravo', 'Charlie'],
    ['went on to Active meanwhile', 'in_progress', 'Charlie', 'Bravo'],
  ] as Array<[string, string | null, string, string]>)('T-6 a failure opens the collapsed list that holds the card, and no other: the item %s', async (_name, movedTo, beside, hidden) => {
    const alpha = workItem('alpha', 'Alpha', { status: 'blocked', assigned_to: 'worf' });
    await mountTab(alpha, failed('bravo', 'Bravo'), workItem('charlie', 'Charlie', { assigned_to: 'worf' }));
    const answer = net.hold();
    press('Alpha', 'Cancel');
    await waitFor(() => expect(net.posts).toHaveLength(1));
    fireEvent.click(screen.getByText(/^Active Work/));
    fireEvent.click(screen.getByText(/^Blocked \/ Failed/));
    if (movedTo !== null) {
      act(() => {
        const moved = { ...alpha, status: movedTo, updated_at: 2 };
        net.items.set('alpha', moved);
        useStore.getState().applyWorkItemRecords([moved]);
      });
    }
    for (const title of ['Alpha', 'Bravo', 'Charlie']) expect(screen.queryByText(title)).toBeNull();

    answer(serverError());
    await screen.findByText('Alpha');
    expect(lineOf('Alpha')).toBe('The vessel did not confirm the cancellation (500). It may still have been made.');
    expect(screen.getByText(beside)).toBeInTheDocument();
    expect(screen.queryByText(hidden)).toBeNull();
  });
});
