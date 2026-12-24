/** BF-1122 (#2034 F39): Approve and Reject of a build in review show the vessel's answer on the Kanban card and on the
 * Bridge's task card. The answers with a `message` have the shape of src/probos/routers/build.py:231-270. The others do not
 * come from those handlers: `{}` is malformed, the plain-text 500 is an unhandled error, and a `detail` is a crew-scope
 * refusal. The Build Queue panel's cases are in src/__tests__/BuildQueueApprove.bf937.test.tsx, which mounts
 * IntentSurface. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

import { TaskCard } from '../BridgeCards';
import { FullKanban } from '../FullKanban';
import { useStore } from '../../../store/useStore';
import type { AgentTaskView, MissionControlTask } from '../../../store/types';
import unavailable from '../../../../e2e/fixtures/bf937-queue-approve-unavailable.json';

type Action = 'Approve' | 'Reject';
type Answer = () => Response | Promise<Response>;

const BUILD = 'build-1122';
const KANBAN_TASK: MissionControlTask = {
  id: BUILD, type: 'build', title: 'Candidate build', department: 'engineering', status: 'review', agent_type: 'builder',
  agent_id: '', started_at: 0, completed_at: 0, priority: 5, ad_number: 0, error: '', metadata: {},
};
const TASK: AgentTaskView = {
  ...KANBAN_TASK, type: 'build', steps: [], requires_action: true, action_type: 'approve_build', step_current: 0, step_total: 0,
};

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });
const serverError = (): Response => new Response('Internal Server Error', { status: 500 });

/** Every request these two surfaces send gets `answer`'s response. */
function vesselAnswers(answer: Answer) {
  const mock = vi.fn<typeof fetch>().mockImplementation(async () => answer());
  vi.stubGlobal('fetch', mock);
  return mock;
}

const control = (name: Action): HTMLElement => screen.getByRole('button', { name });

function showTaskCard(): void {
  render(<TaskCard task={TASK} />);
  fireEvent.click(screen.getByRole('button', { name: /Candidate build/ }));
}

function showKanban(): void {
  useStore.setState({ missionControlTasks: [KANBAN_TASK] });
  render(<FullKanban />);
}

const SURFACES: Array<[string, () => void]> = [
  ['Kanban card', showKanban],
  ['task card', showTaskCard],
];

afterEach(() => {
  cleanup();
  useStore.setState({ missionControlTasks: null });
  window.history.replaceState({}, '', '/');
  vi.unstubAllGlobals();
});

const ROWS: Array<[string, Action, Answer, string]> = [
  ['a Reject that worked', 'Reject', () => json({ status: 'ok', message: 'Build rejected' }), 'Build rejected'],
  ['a Reject of a build that is not in review', 'Reject', () => json({ status: 'error', message: `Build ${BUILD} not in reviewing status` }), `Build ${BUILD} not in reviewing status`],
  ['a Reject answered with no message', 'Reject', () => json({}), "The vessel's answer to Reject could not be read."],
  ['a Reject answered with a 500', 'Reject', serverError, 'The vessel did not confirm Reject (500). The build may still have been rejected.'],
  ['a Reject with no answer', 'Reject', () => Promise.reject(new TypeError('Failed to fetch')), 'Reject got no answer from the vessel. The build may still have been rejected.'],
  ['a Reject refused by the crew-scope check', 'Reject', () => json({ detail: 'invalid_token' }, 401), "The token in this page's address was refused. Nothing was sent."],
  ['an Approve answered with a 500', 'Approve', serverError, 'The vessel did not confirm Approve (500). Nothing was merged.'],
  ['an Approve refused by the crew-scope check', 'Approve', () => json({ detail: 'invalid_token' }, 401), "The token in this page's address was refused. Nothing was sent."],
];

describe.each(SURFACES)('BF-1122 the %s', (_surface, show) => {
  it.each(ROWS)('Q-A1 shows the text for %s', async (_label, action, answer, text) => {
    const mock = vesselAnswers(answer);
    show();
    fireEvent.click(control(action));
    expect(mock.mock.calls.map(([input]) => String(input))).toEqual([`/api/build/queue/${action.toLowerCase()}`]);
    expect((await screen.findByRole('status')).textContent).toBe(text);
  });

  it('Q-P1 while a Reject runs both controls are pending and ignore a press, and the earlier text is gone; the answer then shows', async () => {
    const releases: Array<(response: Response) => void> = [];
    let calls = 0;
    const mock = vesselAnswers(() => {
      calls += 1;
      return calls === 1 ? serverError() : new Promise<Response>((resolve) => { releases.push(resolve); });
    });
    show();
    const reject = control('Reject');
    fireEvent.click(reject);
    expect(mock).toHaveBeenCalledTimes(1);
    expect((await screen.findByRole('status')).textContent).toBe('The vessel did not confirm Reject (500). The build may still have been rejected.');
    reject.focus();
    try {
      fireEvent.click(reject);
      expect(mock).toHaveBeenCalledTimes(2);
      for (const button of [control('Approve'), reject]) {
        expect(button).toHaveAttribute('aria-busy', 'true');
        expect(button).toHaveAttribute('aria-disabled', 'true');
        expect(button).not.toHaveAttribute('disabled');
      }
      expect(reject).toHaveFocus();
      expect(screen.queryByRole('status')).toBeNull();
      fireEvent.click(reject);
      fireEvent.click(control('Approve'));
      expect(mock).toHaveBeenCalledTimes(2);
    } finally {
      await act(async () => { releases.forEach((release) => { release(json({ status: 'ok', message: 'Build rejected' })); }); });
    }
    expect((await screen.findByRole('status')).textContent).toBe('Build rejected');
    expect(reject).not.toHaveAttribute('aria-busy');
  });

  describe.each(['Approve', 'Reject'] as const)('%s and the page\'s crew-scope token', (action) => {
    it.each([
      ['opened with ?token=', '/?token=tok-bf1122', { authorization: 'Bearer tok-bf1122' }],
      ['opened without a token', '/', {}],
    ] as const)('Q-T1 a page %s sends one same-origin POST with exactly its headers', async (_page, address, authorization) => {
      window.history.replaceState({}, '', address);
      const mock = vesselAnswers(() => json({ status: 'error', message: 'Build dispatcher not running' }));
      show();
      fireEvent.click(control(action));
      expect(mock).toHaveBeenCalledTimes(1);
      const init = mock.mock.calls[0][1];
      expect({ ...init, headers: Object.fromEntries(new Headers(init?.headers)) }).toEqual({
        method: 'POST', body: JSON.stringify({ build_id: BUILD }), mode: 'same-origin', redirect: 'error', cache: 'no-store',
        headers: { 'content-type': 'application/json', ...authorization },
      });
      expect(await screen.findByRole('status')).toBeInTheDocument();
    });
  });
});

describe('BF-1122 one write at a time for a build', () => {
  it.each(SURFACES)('Q-S1 the Kanban card goes away while its Reject runs: the %s mounted next is pending and sends nothing', async (_surface, show) => {
    const releases: Array<(response: Response) => void> = [];
    const mock = vesselAnswers(() => new Promise<Response>((resolve) => { releases.push(resolve); }));
    showKanban();
    try {
      fireEvent.click(control('Reject'));
      expect(mock).toHaveBeenCalledTimes(1);
      cleanup();
      show();
      fireEvent.click(control('Reject'));
      fireEvent.click(control('Approve'));
      expect(mock).toHaveBeenCalledTimes(1);
      expect(control('Reject')).toHaveAttribute('aria-busy', 'true');
      expect(control('Approve')).toHaveAttribute('aria-busy', 'true');
    } finally {
      await act(async () => { releases.forEach((release) => { release(json({ status: 'ok', message: 'Build rejected' })); }); });
    }
    await waitFor(() => expect(control('Reject')).not.toHaveAttribute('aria-busy'));
  });
});

describe('BF-1122 the task card\'s Approve', () => {
  it('Q-A2 shows the vessel\'s message, as the Kanban card does (BF-937)', async () => {
    const mock = vesselAnswers(() => json(unavailable));
    showTaskCard();
    fireEvent.click(control('Approve'));
    expect(mock).toHaveBeenCalledTimes(1);
    expect((await screen.findByRole('status')).textContent).toBe(unavailable.message);
  });
});
