# BF-1130 -- a write ends even when its own answer handling throws, and the Bridge's older tests release their held requests (#2034 F293, F294, F295, F296, F320)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-24
**Status:** Ready to build, revision 3 (revision 1: the four findings of the fresh review of 2026-12-24; revision 2: the delta review's one finding, the wording for a reporter that throws again; revision 3: the spec's seventh test already fails on the base, so its expected result changes in §6.3, §9, §12 and §13; no block of §3 or §4 changes). Written against `refs/review/w7-base` `df294e854b9aba5f531eea822df0cd5ddccf9481`. If a blob differs from §15 at the build base, re-anchor mechanically, and ask the Architect if a design point moves.
**Dependencies:** BF-1128 (pull request #2256), for `ui/src/components/personnel/crewWrites.ts`.
**Estimated tests:** 5 new test instances (4 red, 1 green guard) in 1 new test file; 11 existing case definitions edited; 1 Playwright spec edited.
**Save as:** `prompts/bf-1130-bridge-writes-end-and-tests-release-their-requests.md`

## 0. Scope

**In scope (UI only):**
- `ui/src/components/bridge/bridgeWrites.ts` (`NotificationWrites.run`)
- `ui/src/components/bridge/BuildReviewButtons.tsx` (`useBuildReview`)
- `ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx`
- `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`
- `ui/src/components/bridge/FullSystem.test.tsx`
- `ui/e2e/crew-session-live-refresh.spec.ts`
- the new `ui/src/components/bridge/__tests__/writesSettle.bf1130.test.tsx`

**Not in scope.** Changing any of these is a hard stop:
- `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/dist`
- `crewWrites.ts`, `useThreadLocks.ts`, `BridgeNotifications.tsx`, `BridgeCards.tsx`, `BridgePanel.tsx`, `BridgeSystem.tsx`, `FullSystem.tsx`
- any other test file, including the ones that §9 names

## 1. Problem (anchors in `df294e854`)

1. **F294.** `NotificationWrites.run` puts a busy entry, awaits `note(await sendWrite(input, init))`, and settles the entry on the next line. If `note` throws, the settle is skipped and the row's controls stay pending. Reach: injected only. No production callback throws today (§5).
2. **F320.** `useBuildReview` has the same form over an entry that the whole page shares: a writer that throws, or a reporter that throws at its first call (`report(null)`), leaves every Approve and Reject of that build pending until the page is reloaded. A reporter that throws at its last call does not: the entry is already cleared then. Reach: injected only.
3. **F293.** Nine case definitions (17 instances) release their held request only after their assertions. When an assertion fails first, the request is never answered.
4. **F295.** The spec answers both acknowledgement routes with `{ ok: true }`. The routes answer `{"acknowledged": <bool>}` and `{"acknowledged": <count>}` (`src/probos/routers/system.py:548`, `:555`). By reading, the page then shows "could not be read", and nothing in the spec notices.
5. **F296.** Two cases end before their answer settles the card, and each prints one more `not wrapped in act` line.

## 2. Solution (where another section restates a rule, this section governs)

1. **A write ends when its answer handling throws.** `run` and `useBuildReview` settle in a `finally`, and the error still reaches the caller, as on the base. The fallback text is `ANSWER_NOT_SHOWN`: "The HXI could not show the vessel's answer.".
   - When `note` throws, `run` stores the fallback text.
   - When `write` or the first `report(null)` throws, `useBuildReview` passes the fallback text to `report`. If that report also throws, display is not guaranteed and that second error reaches the caller.
   - When the last `report` throws, the entry is already cleared, as on the base, and nothing more is reported.
2. **The identity check stays.** `run` settles only the entry it put.
3. **Each of the nine cases** starts its held request inside a `try`, asserts there that the request was sent, and answers it in the `finally`. The assertions about the answer come after.
4. **A release uses `?.`** where the resolver may not be set, so a case that fails before its request does not lose its own error to a `TypeError`. The premise inside the `try` then fails when the request was not sent. T1-E4 holds two requests by URL: it asserts the two exact URLs, and its `finally` answers every request it holds, the second first.
5. **The spec answers with the routes' shapes** and asserts that a successful Mark read and Mark all read show no text.
6. **The two cases of F296** answer with their route's shape and wait until the pressed control is no longer busy.

**Rejected:**
- A helper that registers releases, with an `afterEach`: the cases still need a release in the middle, and the hook would have to know each answer and run before `cleanup`.
- A `catch` in `run`: it hides a programming error.
- A `finally` with a `null` text: it looks like success.
- A second `report` after the last one throws: it calls the function that has just failed, and no control is pending on that path.
- Narrowing the comment above `run`: it leaves F320's page-wide pending state.
- The same guard at `BridgePanel.tsx:382`, `BridgeSystem.tsx:112` and `FullSystem.tsx:231`: they call a fixed mapper and take no callback.

## 3. The change

Apply each block byte for byte, in the file's working-tree line endings. Each SEARCH occurs once, also when leading indentation is ignored.

### 3.1 `ui/src/components/bridge/bridgeWrites.ts`

**BW-E1**
```
<<<<<<< SEARCH
/** One notification's write: `busy` while its request runs, then the text for the vessel's answer (`null`: none). */
=======
/** BF-1130 (#2034 F294, F320): the text for a write whose answer the HXI failed to handle. */
export const ANSWER_NOT_SHOWN = "The HXI could not show the vessel's answer.";

/** One notification's write: `busy` while its request runs, then the text for the vessel's answer (`null`: none). */
>>>>>>> REPLACE
```

**BW-E2**
```
<<<<<<< SEARCH
   *  answer is dropped when the entry is no longer the one this call put: `retain` dropped it, or a later call replaced
   *  it. */
  async run(id: string, input: string, init: RequestInit, note: (answer: WriteAnswer) => string | null): Promise<void> {
    const started: NotificationWrite = { busy: true, text: null };
    this.put(id, started);
    const text = note(await sendWrite(input, init));
    if (this.entries.get(id) === started) this.put(id, { busy: false, text });
  }
=======
   *  answer is dropped when the entry is no longer the one this call put: `retain` dropped it, or a later call replaced
   *  it. When `note` throws, the write ends with `ANSWER_NOT_SHOWN` and the error goes to the caller. */
  async run(id: string, input: string, init: RequestInit, note: (answer: WriteAnswer) => string | null): Promise<void> {
    const started: NotificationWrite = { busy: true, text: null };
    this.put(id, started);
    let text: string | null = ANSWER_NOT_SHOWN;
    try {
      text = note(await sendWrite(input, init));
    } finally {
      if (this.entries.get(id) === started) this.put(id, { busy: false, text });
    }
  }
>>>>>>> REPLACE
```

### 3.2 `ui/src/components/bridge/BuildReviewButtons.tsx`

**BR-E1**
```
<<<<<<< SEARCH
import { approveQueuedBuild, rejectQueuedBuild } from '../../store/buildQueueApprove';
=======
import { approveQueuedBuild, rejectQueuedBuild } from '../../store/buildQueueApprove';
import { ANSWER_NOT_SHOWN } from './bridgeWrites';
>>>>>>> REPLACE
```

**BR-E2**
```
<<<<<<< SEARCH
/** `start` sends `write` for `buildId` unless one is running for that build. `report` gets `null` when it starts, then the
 *  text. */
=======
/** `start` sends `write` for `buildId` unless one is running for that build. `report` gets `null` when it starts, then the
 *  text. When `write` or that first `report` throws, the build is no longer running, `report` gets `ANSWER_NOT_SHOWN`,
 *  and the error goes to the caller. When the last `report` throws, the build is no longer running, nothing more is
 *  reported, and that error goes to the caller (BF-1130). */
>>>>>>> REPLACE
```

**BR-E3**
```
<<<<<<< SEARCH
    useRunningBuilds.setState({ [buildId]: true });
    report(null);
    const text = await write(buildId);
    useRunningBuilds.setState({ [buildId]: false });
    report(text);
  };
=======
    useRunningBuilds.setState({ [buildId]: true });
    let text = ANSWER_NOT_SHOWN;
    try {
      report(null);
      text = await write(buildId);
    } finally {
      useRunningBuilds.setState({ [buildId]: false });
      report(text);
    }
  };
>>>>>>> REPLACE
```

## 4. Tests

**Test files (keys).** A block whose id begins with one of these keys is a test block:

| Test file |
|---|
| TP `ui/src/components/bridge/__tests__/writesSettle.bf1130.test.tsx` (new) |
| T1 `ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx` |
| T2 `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx` |
| T3 `ui/src/components/bridge/FullSystem.test.tsx` |
| PW `ui/e2e/crew-session-live-refresh.spec.ts` |

**Stages.** Stage `tests` is the blocks annotated `(M1)`, and stage `final` is every block.
- stage `tests` = TP, T1-E1 to T1-E6, T2-E1, T2-E2, T3-E1 to T3-E4, PW-E1 to PW-E4;
- stage `final` = every block (adding BW-E1, BW-E2, BR-E1 to BR-E3).

| Case | Base | The first assertion that fails on the base (after the case's premise) |
|---|---|---|
| S-1 | red | premise: one request to the card's ack route. Mark read still has `aria-busy` |
| S-2 | green guard | the later write is not ended by the earlier one |
| S-3 | red | premise: one request to the directive's approve route. The entry is still `{ busy: true, text: null }` |
| S-4 | red | premise: the writer was called once. `busy` is still `true` |
| S-5 | red | premise: the reporter was called and the writer was not. `busy` is still `true` |

Totals: 5 new instances, 4 red, 1 green. The edited cases of T1, T2 and T3 are green on the base and on the candidate; §6.2 is their proof.

### 4.1 `ui/src/components/bridge/__tests__/writesSettle.bf1130.test.tsx`

**TP (new file `ui/src/components/bridge/__tests__/writesSettle.bf1130.test.tsx`):** (M1)
```tsx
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
```

### 4.2 `ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx`

**T1-E1** (M1)
```
<<<<<<< SEARCH
  it('renders an Accept button and POSTs to the accept endpoint on click', () => {
=======
  it('renders an Accept button and POSTs to the accept endpoint on click', async () => {
    fetchMock.mockImplementation(async () => new Response(JSON.stringify({ dispatched: true, intent: 'direct_message', responders: 1 }), { status: 200 }));
>>>>>>> REPLACE
```

**T1-E2** (M1)
```
<<<<<<< SEARCH
    // stopPropagation -> only the accept endpoint is hit, not the card's /ack.
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/accept', expect.objectContaining({ method: 'POST' }));
=======
    // stopPropagation -> only the accept endpoint is hit, not the card's /ack.
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/accept', expect.objectContaining({ method: 'POST' }));
    await waitFor(() => expect(btn).not.toHaveAttribute('aria-busy'));
>>>>>>> REPLACE
```

**T1-E3** (M1)
```
<<<<<<< SEARCH
    fireEvent.click(screen.getByRole('button', { name: 'Open room context: t' }));
    expect(resolveContext).toBeTypeOf('function');
    expect(screen.getByRole('status')).toHaveTextContent('Opening room context');
    act(() => {
      if (change === 'sequence') useStore.setState({ liveSequence: 3 });
      if (change === 'generation') useStore.setState({ liveGeneration: 'c'.repeat(32) });
      if (change === 'navigation' || change === 'away-and-back') useStore.getState().openAgentProfile('elsewhere');
      if (change === 'away-and-back') useStore.getState().openGroupChatThread('original-host', 'original-room');
    });
    if (change === 'unmount') view.unmount();
    await act(async () => { resolveContext!(new Response(JSON.stringify(context), { status: 200 })); });
=======
    try {
      fireEvent.click(screen.getByRole('button', { name: 'Open room context: t' }));
      expect(resolveContext).toBeTypeOf('function');
      expect(screen.getByRole('status')).toHaveTextContent('Opening room context');
      act(() => {
        if (change === 'sequence') useStore.setState({ liveSequence: 3 });
        if (change === 'generation') useStore.setState({ liveGeneration: 'c'.repeat(32) });
        if (change === 'navigation' || change === 'away-and-back') useStore.getState().openAgentProfile('elsewhere');
        if (change === 'away-and-back') useStore.getState().openGroupChatThread('original-host', 'original-room');
      });
      if (change === 'unmount') view.unmount();
    } finally {
      await act(async () => { resolveContext?.(new Response(JSON.stringify(context), { status: 200 })); });
    }
>>>>>>> REPLACE
```

**T1-E4** (M1)
```
<<<<<<< SEARCH
    fireEvent.click(screen.getByRole('button', { name: 'Open room context: First' }));
    fireEvent.click(screen.getByRole('button', { name: 'Open room context: Second' }));
    expect(completions.size).toBe(2);
    await act(async () => {
      completions.get(`/api/notifications/${second.notification_id}/context`)!(new Response(JSON.stringify(second)));
      completions.get(`/api/notifications/${first.notification_id}/context`)!(new Response(JSON.stringify(first)));
    });
=======
    const firstUrl = `/api/notifications/${first.notification_id}/context`;
    const secondUrl = `/api/notifications/${second.notification_id}/context`;
    try {
      fireEvent.click(screen.getByRole('button', { name: 'Open room context: First' }));
      fireEvent.click(screen.getByRole('button', { name: 'Open room context: Second' }));
      expect(completions.size).toBe(2);
      expect([...completions.keys()]).toEqual([firstUrl, secondUrl]);
    } finally {
      // Every held request is answered, the newer one first.
      await act(async () => {
        [...completions].reverse().forEach(([path, complete]) => {
          complete(new Response(JSON.stringify(path === secondUrl ? second : first)));
        });
      });
    }
>>>>>>> REPLACE
```

**T1-E5** (M1)
```
<<<<<<< SEARCH
    fireEvent.click(screen.getByRole('button', { name: 'Open room context: t' }));
    expect(finish).toBeTypeOf('function');
    view.rerender(<div data-testid="bridge-source" style={{ pointerEvents: 'none' }}>
      <NotificationCard notification={makeNotification({ id: context.notification_id })} />
    </div>);
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('cancelled'));
    view.rerender(<div data-testid="bridge-source" style={{ pointerEvents: 'auto' }}>
      <NotificationCard notification={makeNotification({ id: context.notification_id })} />
    </div>);
    await act(async () => { finish!(new Response(JSON.stringify(context))); });
=======
    try {
      fireEvent.click(screen.getByRole('button', { name: 'Open room context: t' }));
      expect(finish).toBeTypeOf('function');
      view.rerender(<div data-testid="bridge-source" style={{ pointerEvents: 'none' }}>
        <NotificationCard notification={makeNotification({ id: context.notification_id })} />
      </div>);
      await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('cancelled'));
      view.rerender(<div data-testid="bridge-source" style={{ pointerEvents: 'auto' }}>
        <NotificationCard notification={makeNotification({ id: context.notification_id })} />
      </div>);
    } finally {
      await act(async () => { finish?.(new Response(JSON.stringify(context))); });
    }
>>>>>>> REPLACE
```

**T1-E6** (M1)
```
<<<<<<< SEARCH
  it('marks read through a separate native control without opening or accepting', () => {
    render(<NotificationCard notification={makeNotification()} />);

    fireEvent.click(screen.getByRole('button', { name: 'Mark read' }));

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/ack', expect.objectContaining({ method: 'POST' }));
  });
=======
  it('marks read through a separate native control without opening or accepting', async () => {
    fetchMock.mockImplementation(async () => new Response(JSON.stringify({ acknowledged: true }), { status: 200 }));
    render(<NotificationCard notification={makeNotification()} />);
    const markRead = screen.getByRole('button', { name: 'Mark read' });

    fireEvent.click(markRead);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith('/api/notifications/n1/ack', expect.objectContaining({ method: 'POST' }));
    await waitFor(() => expect(markRead).not.toHaveAttribute('aria-busy'));
  });
>>>>>>> REPLACE
```

### 4.3 `ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx`

**T2-E1** (M1)
```
<<<<<<< SEARCH
    await user.click(shutdown);
    await user.click(shutdown);

    await waitFor(() => expect(requestsTo(mock, '/api/system/shutdown')).toHaveLength(1));
    const [url, init] = requestsTo(mock, '/api/system/shutdown')[0];
    expect(String(url)).toBe('/api/system/shutdown');
    expect(init).toEqual(expect.objectContaining({
      method: 'POST',
      body: JSON.stringify({ reason: 'Scheduled maintenance' }),
    }));

    expect(shutdown).toHaveAttribute('aria-busy', 'true');
    expect(shutdown).toHaveAttribute('aria-disabled', 'true');
    expect(shutdown).not.toHaveAttribute('disabled');
    expect(shutdown).toHaveFocus();
    await user.click(shutdown);
    await user.keyboard('{Enter}');
    await user.keyboard(' ');
    expect(requestsTo(mock, '/api/system/shutdown')).toHaveLength(1);

    await act(async () => { request.release(); });
=======
    await user.click(shutdown);
    try {
      await user.click(shutdown);

      await waitFor(() => expect(requestsTo(mock, '/api/system/shutdown')).toHaveLength(1));
      const [url, init] = requestsTo(mock, '/api/system/shutdown')[0];
      expect(String(url)).toBe('/api/system/shutdown');
      expect(init).toEqual(expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ reason: 'Scheduled maintenance' }),
      }));

      expect(shutdown).toHaveAttribute('aria-busy', 'true');
      expect(shutdown).toHaveAttribute('aria-disabled', 'true');
      expect(shutdown).not.toHaveAttribute('disabled');
      expect(shutdown).toHaveFocus();
      await user.click(shutdown);
      await user.keyboard('{Enter}');
      await user.keyboard(' ');
      expect(requestsTo(mock, '/api/system/shutdown')).toHaveLength(1);
    } finally {
      await act(async () => { request.release(); });
    }
>>>>>>> REPLACE
```

**T2-E2** (M1)
```
<<<<<<< SEARCH
    await user.click(search);
    await waitFor(() => expect(requestsTo(mock, '/api/wardroom/dms/archive')).toHaveLength(1));
    expect(String(requestsTo(mock, '/api/wardroom/dms/archive')[0][0])).toBe('/api/wardroom/dms/archive?q=warp%20core');
    expect(search).toHaveAttribute('aria-busy', 'true');
    expect(search).toHaveAttribute('aria-disabled', 'true');
    expect(search).not.toHaveAttribute('disabled');
    expect(search).toHaveFocus();

    await user.click(search);
    expect(requestsTo(mock, '/api/wardroom/dms/archive')).toHaveLength(1);

    await act(async () => { request.release(); });
=======
    try {
      await user.click(search);
      await waitFor(() => expect(requestsTo(mock, '/api/wardroom/dms/archive')).toHaveLength(1));
      expect(String(requestsTo(mock, '/api/wardroom/dms/archive')[0][0])).toBe('/api/wardroom/dms/archive?q=warp%20core');
      expect(search).toHaveAttribute('aria-busy', 'true');
      expect(search).toHaveAttribute('aria-disabled', 'true');
      expect(search).not.toHaveAttribute('disabled');
      expect(search).toHaveFocus();

      await user.click(search);
      expect(requestsTo(mock, '/api/wardroom/dms/archive')).toHaveLength(1);
    } finally {
      await act(async () => { request.release(); });
    }
>>>>>>> REPLACE
```

### 4.4 `ui/src/components/bridge/FullSystem.test.tsx`

**T3-E1** (M1)
```
<<<<<<< SEARCH
    let resolveRead!: (response: Response) => void;
    serviceFetch.mockImplementationOnce(() => new Promise<Response>(resolve => { resolveRead = resolve; }));
    render(<View />);
    await advance(4_000);
    expect(serviceFetch).toHaveBeenCalledTimes(1);
    await act(async () => { resolveRead(res(servicePayload('unavailable'))); });
=======
    let resolveRead: ((response: Response) => void) | undefined;
    serviceFetch.mockImplementationOnce(() => new Promise<Response>(resolve => { resolveRead = resolve; }));
    try {
      render(<View />);
      await advance(4_000);
      expect(serviceFetch).toHaveBeenCalledTimes(1);
    } finally {
      await act(async () => { resolveRead?.(res(servicePayload('unavailable'))); });
    }
>>>>>>> REPLACE
```

**T3-E2** (M1)
```
<<<<<<< SEARCH
    let resolveRefresh!: (response: Response) => void;
    serviceFetch.mockImplementation(() => new Promise<Response>(resolve => { resolveRefresh = resolve; }));
    fireEvent.click(within(region()).getByRole('button', { name: 'Refresh service status' }));
    expect(region()).toHaveTextContent('Stale snapshot. Refreshing.');
    expect(within(region()).getByRole('button', { name: 'Refresh service status' })).toBeDisabled();
    await act(async () => { resolveRefresh(res(servicePayload())); });
=======
    let resolveRefresh: ((response: Response) => void) | undefined;
    serviceFetch.mockImplementation(() => new Promise<Response>(resolve => { resolveRefresh = resolve; }));
    try {
      fireEvent.click(within(region()).getByRole('button', { name: 'Refresh service status' }));
      expect(resolveRefresh).toBeTypeOf('function');
      expect(region()).toHaveTextContent('Stale snapshot. Refreshing.');
      expect(within(region()).getByRole('button', { name: 'Refresh service status' })).toBeDisabled();
    } finally {
      await act(async () => { resolveRefresh?.(res(servicePayload())); });
    }
>>>>>>> REPLACE
```

**T3-E3** (M1)
```
<<<<<<< SEARCH
  it('bounds hung reads, prevents overlap, and ignores late completion', async () => {
    let resolveOld!: (response: Response) => void;
    let oldSignal: AbortSignal | undefined;
    serviceFetch.mockImplementationOnce((_input, init) => {
      oldSignal = init?.signal ?? undefined;
      return new Promise<Response>(resolve => { resolveOld = resolve; });
    });
    render(<View />);
    await advance(10_000);
    expect(serviceFetch).toHaveBeenCalledTimes(1);
    fireEvent.click(within(region()).getByRole('button', { name: 'Refresh service status' }));
    expect(serviceFetch).toHaveBeenCalledTimes(1);
    await advance(RESOURCE_TIMEOUT_MS - 10_000);
    expect(oldSignal?.aborted).toBe(true);
    expect(region()).toHaveTextContent('Unavailable.');
    await advance(10_000);
    expect(serviceFetch).toHaveBeenCalledTimes(2);
    expect(region()).toHaveTextContent('12/12 initialized components');
    await act(async () => { resolveOld(res({ services: [] })); });
=======
  it('bounds hung reads, prevents overlap, and ignores late completion', async () => {
    let resolveOld: ((response: Response) => void) | undefined;
    let oldSignal: AbortSignal | undefined;
    serviceFetch.mockImplementationOnce((_input, init) => {
      oldSignal = init?.signal ?? undefined;
      return new Promise<Response>(resolve => { resolveOld = resolve; });
    });
    try {
      render(<View />);
      await advance(10_000);
      expect(serviceFetch).toHaveBeenCalledTimes(1);
      fireEvent.click(within(region()).getByRole('button', { name: 'Refresh service status' }));
      expect(serviceFetch).toHaveBeenCalledTimes(1);
      await advance(RESOURCE_TIMEOUT_MS - 10_000);
      expect(oldSignal?.aborted).toBe(true);
      expect(region()).toHaveTextContent('Unavailable.');
      await advance(10_000);
      expect(serviceFetch).toHaveBeenCalledTimes(2);
      expect(region()).toHaveTextContent('12/12 initialized components');
    } finally {
      await act(async () => { resolveOld?.(res({ services: [] })); });
    }
>>>>>>> REPLACE
```

**T3-E4** (M1)
```
<<<<<<< SEARCH
  it('aborts on unmount, ignores late publication, and reloads on reentry', async () => {
    let resolveOld!: (response: Response) => void;
    let oldSignal: AbortSignal | undefined;
    serviceFetch.mockImplementationOnce((_input, init) => {
      oldSignal = init?.signal ?? undefined;
      return new Promise<Response>(resolve => { resolveOld = resolve; });
    });
    const first = render(<View />);
    expect(serviceFetch).toHaveBeenCalledTimes(1);
    first.unmount();
    expect(oldSignal?.aborted).toBe(true);
    await act(async () => { resolveOld(res({ services: [] })); });
=======
  it('aborts on unmount, ignores late publication, and reloads on reentry', async () => {
    let resolveOld: ((response: Response) => void) | undefined;
    let oldSignal: AbortSignal | undefined;
    serviceFetch.mockImplementationOnce((_input, init) => {
      oldSignal = init?.signal ?? undefined;
      return new Promise<Response>(resolve => { resolveOld = resolve; });
    });
    try {
      const first = render(<View />);
      expect(serviceFetch).toHaveBeenCalledTimes(1);
      first.unmount();
      expect(oldSignal?.aborted).toBe(true);
    } finally {
      await act(async () => { resolveOld?.(res({ services: [] })); });
    }
>>>>>>> REPLACE
```

### 4.5 `ui/e2e/crew-session-live-refresh.spec.ts`

**PW-E1** (M1)
```
<<<<<<< SEARCH
          sockets[0].send(frame('notification_ack', { notifications: [acknowledged], unread_count: 0 }, GENERATION_A, ++sequence));
          return route.fulfill({ json: { ok: true } });
        }
        if (request.method() === 'POST' && path === '/api/notifications/ack-all') {
          sockets[0].send(frame('notification_ack', { notifications: retained, unread_count: 0 }, GENERATION_A, ++sequence));
          return route.fulfill({ json: { ok: true } });
        }
=======
          sockets[0].send(frame('notification_ack', { notifications: [acknowledged], unread_count: 0 }, GENERATION_A, ++sequence));
          return route.fulfill({ json: { acknowledged: true } });
        }
        if (request.method() === 'POST' && path === '/api/notifications/ack-all') {
          sockets[0].send(frame('notification_ack', { notifications: retained, unread_count: 0 }, GENERATION_A, ++sequence));
          return route.fulfill({ json: { acknowledged: syntheticHistory.length } });
        }
>>>>>>> REPLACE
```

**PW-E2** (M1)
```
<<<<<<< SEARCH
      await page.getByRole('button', { name: 'Mark read', exact: true }).click();
      await expect(page.getByRole('button', { name: 'Mark read', exact: true })).toHaveCount(0);
      await expect(bridge).toHaveText('BRIDGE');
      await expect(openContext).toBeEnabled();
      await activate(openContext);
      await expect(band).toBeFocused();
      await expect(band).toHaveAttribute('data-state', 'failed');
      await expect(composer).toHaveValue('Unsent destination-room text');
      expect(contextRequests).toHaveLength(3);
=======
      const markReadAnswer = page.waitForResponse(response =>
        new URL(response.url()).pathname === `/api/notifications/${context.notification_id}/ack`);
      await page.getByRole('button', { name: 'Mark read', exact: true }).click();
      await expect(page.getByRole('button', { name: 'Mark read', exact: true })).toHaveCount(0);
      expect(await (await markReadAnswer).finished()).toBeNull();
      await expect(bridge).toHaveText('BRIDGE');
      await expect(openContext).toBeEnabled();
      await activate(openContext);
      await expect(band).toBeFocused();
      await expect(band).toHaveAttribute('data-state', 'failed');
      await expect(composer).toHaveValue('Unsent destination-room text');
      expect(contextRequests).toHaveLength(3);
      // BF-1130: the card's later read has ended, so a text for the acknowledgement's answer would show by now.
      await expect(page.getByTestId('notification-write-status')).toHaveCount(0);
>>>>>>> REPLACE
```

**PW-E3** (M1)
```
<<<<<<< SEARCH
        await page.getByRole('button', { name: 'Mark all read', exact: true }).click();
        await expect.poll(() => mutations.filter(path => path === 'POST /api/notifications/ack-all').length).toBe(1);
=======
        const markAllAnswer = page.waitForResponse(response =>
          new URL(response.url()).pathname === '/api/notifications/ack-all');
        await page.getByRole('button', { name: 'Mark all read', exact: true }).click();
        await expect.poll(() => mutations.filter(path => path === 'POST /api/notifications/ack-all').length).toBe(1);
        expect(await (await markAllAnswer).finished()).toBeNull();
>>>>>>> REPLACE
```

**PW-E4** (M1)
```
<<<<<<< SEARCH
        await bridge.click();
        sockets[0].send(failureFrame);
=======
        await bridge.click();
        // BF-1130: the header keeps the text of the last Mark all read, so one for that answer would show here.
        await expect(page.getByTestId('bridge-ack-all-status')).toHaveCount(0);
        sockets[0].send(failureFrame);
>>>>>>> REPLACE
```

## 5. Enumeration (for the reviewer)

- **Callers of `run` (5):** `BridgeNotifications.tsx:222` and `:227`, `useThreadLocks.ts:18`, `crewWrites.ts:42`, and TP.
- **Callers of `CrewWrites.send` (7):** `StandingOrders.tsx:144`, `:159`, `:175`; `SkillManagement.tsx:178`, `:194`, `:209`, `:222`.
- **What each callback can do today:** `markReadNote`, `acceptNote` and `threadLockNote` read fields through a guard. Each `says` compares one property of a non-null object. `whenDone` and `onLocked` call state setters. The two readers (`StandingOrders.tsx:107`, `SkillManagement.tsx:159`) are `async`, so they cannot throw synchronously.
- **Callers of `useBuildReview`:** `BridgeCards.tsx:104` (its controls at `:193`, `:203`) and `BuildReviewButtons.tsx:50` (its controls at `:54`, `:57`). `BuildReviewButtons` is mounted by `FullKanban.tsx:69` and `IntentSurface.tsx:2096`.
- **Where the new text shows:** `notification-write-status` on a card, the lock's text under a thread row, a Personnel row's words, and the build controls' status.
- **Other uses of `sendWrite`:** `BridgePanel.tsx:382`, `BridgeSystem.tsx:112`, `FullSystem.tsx:231`, `BridgeCommunications.tsx:78`, `buildQueueApprove.ts:29`, `communicationsSettings.ts:61` and `:74`. None goes through `run`.
- **The routes:** Mark read answers `false` only for an unknown id. Mark all read answers how many it marked (`src/probos/notifications.py`, `acknowledge` and `acknowledge_all`). The spec has 51 unread notifications then.
- **No Python test names a file of §0** (§15, A4).

## 6. Mutation table and release probes (orchestrator, guarded runner, one worker)

### 6.1 Mutations

**Rules:** each `old` is one line and occurs once in its file at stage `final`, compared without its leading spaces. The baseline passes first, and the file is restored after every row. Each row runs TP. Record the base tree and each mutated file's sha256: this is the campaign of record.

**Files:** `bw` = `bridgeWrites.ts`; `br` = `BuildReviewButtons.tsx`. "(none)" means that the line is removed.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| W1 | bw | `} finally {` | `} catch {` | S-1, S-2, S-3 |
| W2 | bw | `if (this.entries.get(id) === started) this.put(id, { busy: false, text });` | (none) | S-1, S-2, S-3 |
| W3 | bw | as W2 | `this.put(id, { busy: false, text });` | S-2 |
| W4 | bw | `let text: string \| null = ANSWER_NOT_SHOWN;` | `let text: string \| null = null;` | S-1, S-3 |
| B1 | br | `} finally {` | `} catch {` | S-4 |
| B2 | br | `useRunningBuilds.setState({ [buildId]: false });` | (none) | S-4, S-5 |
| B3 | br | `let text = ANSWER_NOT_SHOWN;` | `let text = '';` | S-4 |
| B4 | br | `report(null);` | (none) | S-4, S-5 |
| B5 | br | `report(text);` | (none) | S-4 |

Rows: W 4, B 5: 9. In this table, `\|` stands for `|`. **No row for:** the place of `report(null)` inside the `try` (it would need two lines; S-5 is red on the base for it), imports and comments.

### 6.2 Release probes (the proof of F293)

Each probe replaces one line of a test file with the wrap `W(x)`, on one line:

```
{ const inner = x; x = (value) => { inner(value); console.log('BF1130-RELEASED'); }; } throw new Error('bf1130-probe');
```

Run each probe on the base's file and on the stage `tests` file, over the same production files. Run the whole test file. Count the markers with `grep -c "^BF1130-RELEASED"` in the run's output: the error's code frame also holds the word, but not at the start of a line.

| Probe | File | The line (once in each tree) | `x` | Failed instances (both trees) | Markers: base | Markers: candidate |
|---|---|---|---|---|---|---|
| P1 | T1 | `expect(resolveContext).toBeTypeOf('function');` | `resolveContext` | 5 | 0 | 5 |
| P2 | T1 | `expect(completions.size).toBe(2);` | see below | 1 | 0 | 2 |
| P3 | T1 | `expect(finish).toBeTypeOf('function');` | `finish` | 1 | 0 | 1 |
| P4 | T2 | `expect(String(url)).toBe('/api/system/shutdown');` | `request.release` | 1 | 0 | 1 |
| P5 | T2 | `expect(String(requestsTo(mock, '/api/wardroom/dms/archive')[0][0])).toBe('/api/wardroom/dms/archive?q=warp%20core');` | `request.release` | 1 | 0 | 1 |
| P6 | T3 | `await advance(4_000);` | `resolveRead` | 2 | 0 | 2 |
| P7 | T3 | `expect(region()).toHaveTextContent('Stale snapshot. Refreshing.');` | `resolveRefresh` | 2 | 0 | 2 |
| P8 | T3 | `await advance(RESOURCE_TIMEOUT_MS - 10_000);` | `resolveOld` | 2 | 0 | 2 |
| P9 | T3 | `first.unmount();` | `resolveOld` | 2 | 0 | 2 |

Totals: 17 failed instances on each tree; 0 markers on the base and 18 on the candidate. P2's line becomes:

```
for (const [path, inner] of [...completions]) completions.set(path, (value) => { inner(value); console.log('BF1130-RELEASED'); }); throw new Error('bf1130-probe');
```

**Record also** whether any other case of the file fails in a probe run. By reading none should, on either tree. §9 says what follows.

### 6.3 The spec's red runs

Run in the lab tree at stage `final`, one line changed at a time. The spec has seven tests. The seventh, `live CrewSession room refreshes and repairs through the sole stream`, answers neither route and has the known failure of §9 in both rows. So each run ends with `7 failed`, and a row is red as expected only when the six navigation tests fail at the named element and the seventh has exactly its known failure:

| Row | `old` | `new` | Expected |
|---|---|---|---|
| X1 | `return route.fulfill({ json: { acknowledged: true } });` | `return route.fulfill({ json: { ok: true } });` | the six `checked failure notification navigation` tests fail at `notification-write-status` |
| X2 | `return route.fulfill({ json: { acknowledged: syntheticHistory.length } });` | `return route.fulfill({ json: { ok: true } });` | the same six fail at `bridge-ack-all-status` |

## 7. Milestones (each Builder delegation about 150 tool calls or fewer; tests first; run from `ui/`; guarded runner only: one worker, at most 12 files a run, 1,024 MB, about 290 s; never `ConsultedEvidence.test.tsx`, `IntentSurface.bf812.test.tsx` or `BridgeFaults.test.tsx`)

**Run M1 (4 files):** TP, T1, T2, T3. T2 is the largest file.

**Run A (12 files):** the four Run M1 files, and
- `src/components/bridge/__tests__/BuildReview.bf1122.test.tsx`
- `src/components/bridge/__tests__/BridgeNotifications.issue1414.test.tsx`
- `src/components/bridge/__tests__/BridgeNotifications.preClear.test.tsx`
- `src/components/bridge/__tests__/BridgeCommunications.bf1123.test.tsx`
- `src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202.test.tsx`
- `src/components/personnel/__tests__/PersonnelPanels.bf1128.test.tsx`
- `src/components/personnel/StandingOrders.test.tsx`
- `src/components/personnel/SkillManagement.test.tsx`

**Run B (1 file, alone):** `src/__tests__/BuildQueueApprove.bf937.test.tsx`.

The peak memory of Run A is not measured. If it hits the cap, split it in two and report it.

**Warning lines.** Count the `not wrapped in act` lines. The orchestrator first measures on the base: T1 alone, Run A's 11 existing files, and Run B. Expected on the candidate: T1 prints 2 fewer, TP prints none, and the rest is unchanged. A different count is reported with the case that prints it; it is not a hard stop.

| M | Who | Blocks | Commands | Records |
|---|---|---|---|---|
| Oracle | orchestrator, before M1 | §4's stage lists, then §3's | Apply stage `tests`, then stage `final`. Each SEARCH matches exactly once, ignoring leading whitespace. Each §6 `old` occurs once. Type-check stage `final` in a scratch tree. | the base tree; each stage's sha256 |
| Base runs | orchestrator, before M1 | none | the three warning-line runs above; the spec unchanged, on the base, in the lab tree | the counts; the spec's seven results |
| M1 | Builder | TP, T1-E1 to T1-E6, T2-E1, T2-E2, T3-E1 to T3-E4, PW-E1 to PW-E4 | Run M1 on the base's production files. TP: 4 red at §4's assertions, S-2 green. T1, T2 and T3: all green, with the base's test counts. Any departure is a hard stop. The Builder does not run the spec. | each TP case's result and first failing assertion; the other files' counts |
| M2 | Builder | BW-E1, BW-E2, BR-E1 to BR-E3 | Runs A and B: all green. | the runs' counts and warning lines; the seven files' sha256 against stage `final` |
| Campaign | orchestrator | none | §6.1, §6.2, §6.3 | the campaign of record; the markers |
| M3 | orchestrator, after merging `origin/main` | Build notes, trackers | `npx tsc -b`; the whole UI suite; §11; §12 | the whole-suite count; the tracking |

- Apply each block byte for byte. If a SEARCH does not occur exactly once, stop and report it.
- No `git stash`; stage by path. No `tsc` while a gate runs.
- `tsc -b` covers `ui/src` only (`ui/tsconfig.json`, `include`), so the spec's run is its type and syntax check.
- If a mutated file or a test file changes after the campaign, rerun the rows it affects.

## 8. What does not change

- What a screen shows for any answer that a route gives today. Requests, URLs, methods, bodies and headers.
- A thrown error still reaches the caller. In a click handler it is an unhandled rejection in the console, as on the base.
- `BuildReviewButtons`' reporter that throws twice: the entry is cleared, and the second error is the one the caller gets.
- A reporter that throws only at its last call: the entry is already cleared, nothing more is reported, and the caller gets the error, as on the base.
- After a write that throws, the lines that follow it in the caller do not run, as on the base (a Revoke confirmation stays open).
- When an assertion fails and the release in the `finally` throws as well, the release's error is the one reported.
- `BridgePanel.tsx:382`, `BridgeSystem.tsx:112` and `FullSystem.tsx:231` keep their form (§2, Rejected).

## 9. Follow-ups

**Settled here:** F293, F294, F295, F296 and F320.

**One conditional row.** Five other Bridge test files hold a request with no `finally` around it: `BridgeNotifications.issue1414.test.tsx:79`, `BridgeFaults.test.tsx:133`, `:256` and `:279`, `BridgeFaults.resolution.bf1010.test.tsx:256`, `:365`, `:396` and `:472`, `BridgeEnvironmentFeed.ad1202.test.tsx:144`, and `ShipsLockerPanel.truth.ad1312s1b.test.tsx:187`, `:284`, `:335` and `:410`. If a base probe of §6.2 makes another case of its file fail, file one row for them on #2034 with that evidence. If none does, name them in F293's tick and file nothing.

**The known failure of the spec's seventh test (pre-existing, one row on #2034, not repaired here).** `live CrewSession room refreshes and repairs through the sole stream` fails on the base `c68be017f` at `crew-session-live-refresh.spec.ts:541:55`: `toBeLessThanOrEqual`, Expected `<= 102`, Received `519`. At stage `final` the same line is 551, because PW-E1 to PW-E4 add ten lines above it. The assertion is stale: it expects the Files rail beside the task panel, but since `e3c67dc55` (2026-09-15, #1369) the rail covers a room narrower than 660 px, and this test opens the default 420 px room. The repair needs a choice (a wide room, or an assertion of the overlay), and the test's later steps have not been seen to run on this base.

**Considered, left as it is:** F313 (the thread rows' missing key in `FullSystem.tsx`), a different defect in a file that this change does not touch.

## 10. Review brief (paste to the Diff Reviewer)

> **Change.** BF-1130 (#2034 F293, F294, F295, F296, F320), UI only. Contract: `prompts/bf-1130-bridge-writes-end-and-tests-release-their-requests.md`, section 2.
>
> **Verify these properties:**
> 1. For any answer that a route gives today, `run` and `useBuildReview` leave the same entry, the same text and the same number of reports as before.
> 2. When `note`, `write` or `report` throws, the entry is no longer busy, and the error still reaches the caller. The fallback text is stored when `note` throws, and passed to `report` when `write` or the first `report` throws. When the last `report` throws, nothing more is reported, by decision (section 2, rule 1).
> 3. `run` settles only the entry it put: a later write of the same row and a dropped row are untouched.
> 4. "The HXI could not show the vessel's answer." shows only when the HXI's own handling threw, and claims nothing about the write's effect.
> 5. Each of the nine edited cases starts its held request inside the `try`, asserts there that it was sent, and answers it in the `finally`. No assertion of the base was removed or weakened. T1-E4 asserts its two exact URLs in place of the base's two `!` calls, and answers every request it holds, the second first.
> 6. The two cases of F296 answer with their route's shape and end after the control is no longer busy.
> 7. The spec's two answers have the routes' shapes, and each new negative assertion is evaluated after the answer it is about.
> 8. The new cases assert their premise first; four of them are red without the production change, and S-2 is a green guard.
> 9. Importing `bridgeWrites.ts` from `BuildReviewButtons.tsx` makes no import cycle.
> 10. No file outside §0's list changes, apart from §11's tracking files.
>
> **Known, not a finding of this change:** the spec's seventh test fails on the base with a stale layout assertion (§9).
>
> **Consumers:** §5. **Live probes:** none.

## 11. Tracking (M3, the orchestrator, after merging `origin/main`)

**Before step 3:** `grep -c -F "### BF-1130 -- " DECISIONS.md` prints 0.

1. **This prompt:** append `## Build notes` (M1's results, the run counts and warning lines, the campaign of record, the markers of §6.2, the spec's runs with the seventh test's line and values in each, any departures).
2. **`PROGRESS.md`:** a new top entry with the host's local date. Heading: `**BF-1130 (<date>), #2034 F293 to F296 and F320 -- a write ends even when its own answer handling throws, and the Bridge's older tests release their held requests.**` Bullets: cause (§1), change (§2), tests, reach (injected only; no screen changes for a route's answer), the contract path. The word `open` must not be in the heading's first 120 characters.
3. **`DECISIONS.md`:** directly under `## Era V`, above the current first entry, in ASCII:

   ### BF-1130 -- a write settles in a finally, with a text (`<date>`, #2034 F293, F294, F295, F296, F320)
   - **The rule.** `NotificationWrites.run` and `useBuildReview` take a caller's callbacks, so they settle in a `finally`, and the error goes to the caller. If `note` throws, the row says that the HXI could not show the answer. If a build's writer or its first report throws, the reporter is given that text. If its last report throws, the build is already no longer pending and nothing more is reported.
   - **Why.** A `note`, a writer or a first report that threw would leave the controls pending; for a build, on the whole page until a reload.
   - **Rejected.** A `catch`, which hides a programming error; settling with no text, which looks like success; a release helper with an `afterEach` for the older tests, which would be a second mechanism beside the release each case needs.
4. **`docs/development/roadmap.md`** and **`docs/research/reference-projects.md`:** no row.
5. **The ledger pair:** `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py`, without `--online`; then `--check` exits 0.
6. **#2034, after the merge:** tick F293, F294, F295, F296 and F320, with §9's note in F293's tick; comment with the pull request and the merge commit.

## 12. PR text rules and the live check

**Title:** `HXI: a write ends even when its own answer handling throws, and the Bridge's older tests release their held requests when they fail`

**Body:** UI only; two production files, three test files, one new test file and one Playwright spec. No vessel restart, and no need to rebuild `ui/dist` for this change alone. The spec's result: six tests pass, and the seventh fails at the same assertion as on the base, before and after this change, with its row on #2034. Do not write that the spec passes. The review rounds and `Size findings: <n>`; the gate label, kind and worker count; the follow-ups. The last line is `Refs #2034`. No closing line. The title carries no `AD-` or `BF-` and none of close, fix or resolve.

**Commit messages** end their prose with `Refs #2034`, before the standard trailers.

**Pre-push scan:** `git log origin/main..HEAD --format=%B | grep -n -i -E "(close[sd]?|fix(e[sd])?|resolve[sd]?)[[:space:]:]*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)?#[0-9]+"` prints nothing. Run the same pattern over the title and the body.

**The live check (the Captain).** None. The change shows only when the HXI's own code throws, which no answer of the vessel causes today.

**Without the Captain (the orchestrator, Chromium, in the lab tree; the result goes in the Build notes).**
1. Before each run, check that nothing listens on port 5173: `playwright.config.ts` reuses a running server, which could be another tree's.
2. Make the lab equal to the base with `tools\sync_lab_s4.ps1`. Run `playwright_beside.ps1 -Config playwright.config.ts -Label bf1130-base -MaxMinutes 12 -Extra "crew-session-live-refresh.spec.ts --workers=1"`. **Done on 2026-12-24, 15:56Z to 16:00Z, on `c68be017f`:** `6 passed`, `1 failed`. The six navigation tests passed (31 s to 46 s each), and the seventh has the known failure of §9. The Architect classified it; no second base run is needed unless the build base's `ui/src` or `ui/e2e` changes.
3. Make the lab equal to stage `final` and run the same command with the label `bf1130-final`. **Expected:** `6 passed` and `1 failed`, with no flaky or skipped test. The six navigation tests (two widths by three activations) pass. The live room test fails with the known failure and nothing else: `crew-session-live-refresh.spec.ts:551:55`, `toBeLessThanOrEqual`, Expected `<= 102`, Received `519`. Record its line and values.
   - **A new failure:** the seventh test fails at another line, with other values, with another error or by a timeout. Stop and report it to the Architect.
   - **The seventh test passes:** stop as well. This change does not touch the layout, so first check that the lab equals stage `final`.
4. Run X1 and X2 of §6.3, then restore the lab. Expected in each: `7 failed`, read test by test as §6.3 says.

**Time limits.** Each of the six navigation tests has 90 s. The live room test has the config's 30 s. With one worker the tests can take at most 570 s, and the dev server may take up to 120 s to start, so `-MaxMinutes 12` replaces the script's default of 10. Exit 90 means that the script stopped the run: it is not a result of the spec. Exit 1 is expected in every run, because of the known failure of §9, so read the result of each test and not the exit code.

Before the merge: `scripts/nightly_status.py --check-merge`.

## 13. Acceptance criteria

1. M1 and M2 match §4 and §7. `npx tsc -b` and the whole UI suite pass after the merge.
2. The campaign of record shows every §6.1 row killed by its named cases.
3. §6.2 prints 0 markers on the base and 18 on the candidate, with 17 failed instances on each.
4. At stage `final` the six navigation tests of the spec pass, and the seventh fails at the same assertion and with the same values as on the base (§9). Under X1 and X2 the six navigation tests fail at the named elements, and the seventh has the same known failure. The seventh test's row is on #2034.
5. `git diff --name-only origin/main...HEAD` lists §0's files, this prompt and §11's tracking files.
6. `gen_ad_ledger.py --check` exits 0, and `grep -c -F "### BF-1130 -- " DECISIONS.md` prints 1.
7. The broad gate is green with a receipt, and the §12 scan prints nothing.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

- **Internal, absorbed:** the held-request form of BF-1116, BF-1121, BF-1122 and BF-1128 (`try`, premise, `finally`, `?.`); BF-1116's identity check in `run`.
- **External:** not searched. This is test hygiene and one guard on patterns the repository already has.
- **Blind spots settled:** the same gap in `useBuildReview` (F320); a third caller of `run`, the thread lock; a `finally` with no text, which would read as success; a request held in the "stale snapshot" case that no assertion showed was sent (T3-E2 adds it).
- **Settled in revision 1:** a count of two requests does not show which two were sent (T1-E4 asserts the URLs); a last `report` that throws gets no fallback text (§2, rule 1).
- **Found by the base run (revision 3):** the spec's seventh test was already failing, with an assertion that a layout change of 2026-09-15 made stale (§9). A spec that no routine run includes can stay red unnoticed.
- **Considered, deferred:** §9.

## 15. Verified Against Codebase (2026-12-24 at `refs/review/w7-base` = `df294e854b9aba5f531eea822df0cd5ddccf9481`)

```
git ls-tree -r refs/review/w7-base <files>
  d02e3500e0d16dcd5ac20560f0f8f02ac6bc2eca ui/src/components/bridge/bridgeWrites.ts
  d59955c8df706393d3c75cf0d72b9ce185905d2e ui/src/components/bridge/BuildReviewButtons.tsx
  38848d0ee80d8e316940e14b08ec1024df754328 ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx
  028c3a692624706a8dc704a0eee0ba07bf30cf99 ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx
  2b0969d0396b1ab1bf7c4576bc8a508e5ab11243 ui/src/components/bridge/FullSystem.test.tsx
  c97d738de265a6495636877825bc93b2854c5f54 ui/e2e/crew-session-live-refresh.spec.ts
  552c96b68a4f71dcca6f6771ec6317cceef1bb09 ui/src/components/personnel/crewWrites.ts
  7d81ea74bb72caffc8345a1fcef0b392ffbb6e5b ui/src/components/bridge/useThreadLocks.ts
  d1f6ca630fd3c7538604293ac4d8670780263ec2 ui/src/components/bridge/BridgeNotifications.tsx
  a059017751a407bac67787aca39ff0a4bdfce5c5 ui/src/utils/crewScopeFetch.ts
  9350cac544294b886d7be4d726e6aade8db5af3f ui/src/hooks/useServiceStatus.ts
  dc04dbd659163d342ff291b95702fb98b0ed2371 src/probos/routers/system.py
Read whole: bridgeWrites.ts, BuildReviewButtons.tsx, crewWrites.ts, useThreadLocks.ts, BridgeNotifications.tsx, crewScopeFetch.ts,
  buildQueueApprove.ts, useServiceStatus.ts, Button.tsx, BridgeNotifications.test.tsx, BridgeSystemComms.ad1202.test.tsx,
  BuildReview.bf1122.test.tsx
Read by range: FullSystem.test.tsx 1-570; crew-session-live-refresh.spec.ts 130-489; system.py 491-572; notifications.py 138-163;
  BridgePanel.tsx 340-569; resourceState.ts 87-118; BridgeNotifications.issue1414.test.tsx 60-119
system.py: 548 return {"acknowledged": ok}   555 return {"acknowledged": count}
FullSystem.test.tsx: 222, 237, 315, 337 the held cases   226 advance(4_000)   247 Refreshing   327 RESOURCE_TIMEOUT_MS   346 first.unmount()
BridgeSystemComms.ad1202.test.tsx: 146, 210 the holds   157, 234 the probe lines   172, 243 the releases
BridgeNotifications.test.tsx: 231, 260, 278 the probe lines   240, 261, 286 the releases   77 the default fetch double
requestResource calls fetch synchronously (resourceState.ts:109), so a press of Refresh has sent its request when the click returns
Newest changes: bridgeWrites.ts and BuildReviewButtons.tsx 3568cfc14 (2026-12-23); the spec 62e29e89b (2026-09-11)
Revision 3, at refs/review/w8-base = c68be017f (the spec's blob is unchanged, c97d738de):
  WorkspaceFilesRail.tsx: 878 compact when hostWidth < Math.max(660, 300 + 280)   948 position absolute, inset 0, width 100%
  presentationState.ts: 33 the default room, w 420, h 580   useStore.ts: 1828 profilePanelPos x 100, y 100
  AgentProfilePanel.tsx: 481 border-box   485 a 1 px border, so the room's content box runs from x 101 to x 519
  the spec: 178 the navigation tests seed a wide room   520 the seventh test seeds only the open rail   541 the stale assertion
  62e29e89b:WorkspaceFilesRail.tsx: 706 a 300 px column at every width   e3c67dc55 (2026-09-15, #1369) covers any narrow room
```

### Absence Verified (2026-12-24)

The bridge denies `git grep`, so A1 to A4 used the Grep tool in the worktree `D:\ProbOS-worktrees\speech-hxi-f130`. The files edited here were read at the ref itself.

```
A1 CLAIM: run has no caller besides the five of section 5
   RUN:   Grep "NotificationWrites|CrewWrites|[lL]ocks?\.run\(|this\.run\(|Writes\.run\(" in ui, *.ts and *.tsx
   FOUND: BridgeNotifications.tsx:222, :227; useThreadLocks.ts:18; crewWrites.ts:42 (workItemReconciliation.ts:517 is another class)
   HOLDS: yes; TP is the fifth, added here
A2 CLAIM: no other spec of ui/e2e answers an acknowledgement route
   RUN:   Grep "ok: true|/ack|notifications/" in ui/e2e/*.ts
   FOUND: crew-session-live-refresh.spec.ts:207, :211; ad1202-bridge-stations.spec.ts:82 names the context route; the other "ok: true"
          lines are other bodies
   HOLDS: yes
A3 CLAIM: the nine cases have no finally
   RUN:   Grep "new Promise|finally|\bhold\(|deferred" in ui/src/components/bridge/**/*.test.tsx
   FOUND: finally at BridgeNotifications.test.tsx:374, :506; BridgeSystemComms.ad1202.test.tsx:390, :487, :531, :580, :601;
          FullSystem.test.tsx:476, :559
   HOLDS: yes; each belongs to another case
A4 CLAIM: no Python test names a file of section 0
   RUN:   Grep "BuildReviewButtons|bridgeWrites|BridgeNotifications\.test|FullSystem\.test|BridgeSystemComms|crew-session-live-refresh"
          in tests/**/*.py
   FOUND: none
   HOLDS: yes
A5 CLAIM: importing bridgeWrites.ts from BuildReviewButtons.tsx makes no import cycle
   RUN:   read bridgeWrites.ts and crewScopeFetch.ts whole
   FOUND: bridgeWrites.ts imports ../../utils/crewScopeFetch only, and that file imports nothing
   HOLDS: yes
A6 CLAIM: BF-1130 is free
   RUN:   git log --all --format=%s | grep -c -E "BF-11(29|[3-9][0-9])|BF-1[2-9][0-9][0-9]"; git log --all --diff-filter=A --name-only for
          prompts/bf-112*, bf-113* and bf-114*; Glob bf-11[2-9]*.md in D:/ProbOS-worktrees, D:/ProbOS-speech and D:/ProbOS;
          git branch --list -a "*bf-11*" and "*bf-113*"; gh issue list --state all --search "BF-1130 in:title"; the roadmap
   FOUND: 0 subjects; prompts up to BF-1129 (S1 and S2); a branch for BF-1129; issue #2254 for BF-1129 and none for BF-1130; none in the
          roadmap
   HOLDS: on 2026-12-24. PENDING: run again before the commit
```
