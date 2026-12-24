/** BF-1130 (#2034 F294, F320): a write ends even when the HXI's own handling of its answer throws. Its controls stop being
 * pending and the error still reaches the caller. A reporter that throws may not show the text (S-5). No route's
 * answer makes a production callback throw today, so each case passes one that throws. The answers have the shapes of
 * src/probos/routers/system.py:548 and crew.py:778. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, renderHook, screen } from '@testing-library/react';

import { NotificationCard } from '../BridgeNotifications';
import { useBuildReview } from '../BuildReviewButtons';
import { NotificationWrites } from '../bridgeWrites';
import { CrewWrites } from '../../personnel/crewWrites';
import type { NotificationView } from '../../../store/types';

const NOT_SHOWN = "The HXI could not show the vessel's answer.";
const ACK = '/api/notifications/n1/ack';
const NOTICE: NotificationView = {
  id: 'n1', agent_id: 'p', agent_type: 'producer', department: 'ops', notification_type: 'info', title: 't', detail: 'd',
  action_url: '', created_at: 0, acknowledged: false,
};

const json = (body: unknown): Response => new Response(JSON.stringify(body), { status: 200 });
const broken = (): never => { throw new Error('broken note'); };

/** Every request gets `reply`'s response. */
function vesselAnswers(reply: () => Response | Promise<Response>) {
  const mock = vi.fn<typeof fetch>().mockImplementation(async () => reply());
  vi.stubGlobal('fetch', mock);
  return mock;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('BF-1130 a write ends when the handling of its answer throws', () => {
  it('S-1 a card is no longer pending and shows the text, and the error reaches the caller', async () => {
    const mock = vesselAnswers(() => json({ acknowledged: true }));
    const writes = new NotificationWrites();
    render(<NotificationCard notification={NOTICE} writes={writes} />);
    let ended: unknown;
    await act(async () => {
      ended = await writes.run('n1', ACK, { method: 'POST' }, broken).catch((error: unknown) => error);
    });
    expect(mock.mock.calls.map(([input]) => String(input))).toEqual([ACK]);
    expect(ended).toEqual(new Error('broken note'));
    expect(screen.getByRole('button', { name: 'Mark read' })).not.toHaveAttribute('aria-busy');
    expect(screen.getByTestId('notification-write-status').textContent).toBe(NOT_SHOWN);
  });

  it('S-2 a later write of the same row is not ended by the earlier one', async () => {
    const held: Array<(response: Response) => void> = [];
    const mock = vesselAnswers(() => new Promise<Response>((resolve) => { held.push(resolve); }));
    const writes = new NotificationWrites();
    let later: Promise<void> | undefined;
    try {
      const earlier = writes.run('n1', ACK, { method: 'POST' }, broken).catch((error: unknown) => error);
      later = writes.run('n1', ACK, { method: 'POST' }, () => 'the later answer');
      expect(mock).toHaveBeenCalledTimes(2);
      held[0](json({ acknowledged: true }));
      expect(await earlier).toEqual(new Error('broken note'));
      expect(writes.get('n1')).toEqual({ busy: true, text: null });
    } finally {
      held.forEach((release) => { release(json({ acknowledged: true })); });
    }
    await later;
    expect(writes.get('n1')).toEqual({ busy: false, text: 'the later answer' });
  });

  it('S-3 a Personnel write whose check of the answer throws ends with the text', async () => {
    const url = '/api/crew/directives/d1/approve';
    const mock = vesselAnswers(() => json({ approved: true, directive_id: 'd1' }));
    const writes = new CrewWrites();
    const ended = await writes.send({
      key: 'd1', url, method: 'POST', name: 'Approve', what: 'directive', done: 'approved', says: broken,
    }).catch((error: unknown) => error);
    expect(mock.mock.calls.map(([input]) => String(input))).toEqual([url]);
    expect(ended).toEqual(new Error('broken note'));
    expect(writes.get('d1')).toEqual({ busy: false, text: NOT_SHOWN });
  });

  it('S-4 a build whose writer throws is no longer pending and reports the text', async () => {
    const report = vi.fn<(text: string | null) => void>();
    const write = vi.fn(async (): Promise<string> => { throw new Error('broken writer'); });
    const { result } = renderHook(() => useBuildReview('build-bf1130-writer', report));
    let ended: unknown;
    await act(async () => { ended = await result.current.start(write).catch((error: unknown) => error); });
    expect(write).toHaveBeenCalledTimes(1);
    expect(ended).toEqual(new Error('broken writer'));
    expect(result.current.busy).toBe(false);
    expect(report.mock.calls).toEqual([[null], [NOT_SHOWN]]);
  });

  it('S-5 a build whose reporter throws at the start sends nothing and is no longer pending', async () => {
    const report = vi.fn((): void => { throw new Error('broken report'); });
    const write = vi.fn(async (): Promise<string> => 'an answer');
    const { result } = renderHook(() => useBuildReview('build-bf1130-report', report));
    let ended: unknown;
    await act(async () => { ended = await result.current.start(write).catch((error: unknown) => error); });
    expect(report).toHaveBeenCalled();
    expect(write).not.toHaveBeenCalled();
    expect(ended).toEqual(new Error('broken report'));
    expect(result.current.busy).toBe(false);
  });
});
