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

## Build notes

Written at M3 on 2026-12-24 (the host's local date; the clock times below are UTC) from the branch `fix/bf-1130-bridge-writes-end-and-tests-release-their-requests-20261224` (the code is `e14034772`, two commits over the contract's revision 3, `967f4ddb8`, which is one commit over the contract `b700e370b`, all over the base `c68be017f`, main after pull request #2256 (BF-1128) merged; `origin/main` was merged into the branch after the code: the last paragraph of What was built; the branch is not pushed), the Builder's report and the orchestrator's own runs. Counts of cases and rows are section 4's and section 6's (5 new test instances in 1 new test file, 4 red on the base and 1, S-2, the contract's green guard; 11 existing case definitions edited and 4 edit blocks in one Playwright spec; 9 mutation rows; 9 release probes); the figures below are measurements, each labelled with its command and tree. The contract is the Architect's design and draft of 2026-12-24 (wave 7 of the HXI queue, one contract for #2034 F293, F294, F295, F296 and F320; Opus 5.6; the consult `w20-w7` ran 14:34:42 to 14:44:10Z), written against `refs/review/w7-base` (`df294e854`) and revised three times by the Architect (revisions 1, 2 and 3). The build took three review rounds of the contract and one review of the built candidate: round 1 returned `NOT READY` with four findings (two P2 and two P3; `Size findings: 0`), round 2 (the delta) `NOT READY` with one P3 finding, round 3 (the delta) `READY` with no finding, and the candidate review `READY`, `Size findings: 0`, no finding. Revision 3 came after round 3 (the spec's seventh test already fails on the base) and had no fourth contract review (Review).

### What was built

- `b700e370b` BF-1130: the build prompt (a write ends even when its own answer handling throws, and the Bridge's older tests release their held requests) (c0; 984 lines; revision 2)
- `967f4ddb8` BF-1130: the build prompt, revision 3 (the spec's seventh test already fails on the base) (c0b; 997 lines)
- `1e8e7da5d` BF-1130: tests for the Bridge's write helpers and held-request cases (red on the base; M1)
- `e14034772` BF-1130: a write ends even when its own answer handling throws (M2)
- `342c26b73` Merge origin/main (`b09c9e5be`) into the BF-1130 branch, before its documents and broad gate (after the code; nothing under `ui/` changed with it)
- `5882b6a13` Merge origin/main (`94492b06c`) into the BF-1130 branch, again, before its documents and broad gate (the merge of pull request #2258; nothing under `ui/` changed with it)

The commit messages are `msg-c0-bf1130.txt`, `msg-c0b-bf1130.txt`, `commit-bf1130-m1.msg.txt`, `commit-bf1130-m2.msg.txt`, `msg-merge-bf1130.txt` and `msg-merge2-bf1130.txt`. The candidate review read the staged change (index tree `50870a1f8745fd50797e30f8050b6f5ae252a5d9`, on HEAD c0b); M1 and M2 together make that candidate: M2's tree is the index tree (`git rev-parse e14034772^{tree}` prints it) and M1's tree is `deff75f1e989150a2b61114a875461f99fe9b0a6` (`git rev-parse 1e8e7da5d^{tree}`); `git log` dates M1 at 16:42:49Z and M2 at 16:42:50Z.

The base `c68be017f` is the merge of pull request #2256 (BF-1128): its `ui/` tree, `60cbe46ebcdc0ba8e4703f26f70e06a1f46be633`, equals that of `df294e854`, the head of that pull request that the contract's anchors name (`git rev-parse c68be017f:ui df294e854:ui` printed the same id twice, read when these notes were drafted); the `ui/` tree at `e14034772` and at the merges `342c26b73` and `5882b6a13` is `f883a084ef4c54231e1e9c91a552f5b9519e160b`. The Builder worked in a scratch tree (`speech-hxi-f136`, detached at the base) and the orchestrator measured the base runs in another (`speech-hxi-f134`, clean at the base); the seven files were copied into the branch tree (`speech-hxi-f135`) after their sha256 equalled the oracle's stage final, reviewed staged and committed. The 12 blob ids of the contract's section 15 equal the blobs at `c68be017f`, at `df294e854` and at `967f4ddb8` (`git rev-parse <commit>:<path>`, compared when these notes were drafted), so the contract needed no re-anchoring; the committed contract at c0 (blob `4b7905032`) equals the saved revision 2 (`prompt-bf1130.r2.md`), and at c0b (blob `bb7b81841`) the saved revision 3 (`prompt-bf1130.md`), by `git hash-object --path=`.

The change's own files, `git diff --numstat c68be017f e14034772 -- ui` (the tests of M1 are 243 insertions and 92 deletions in five files and the production files of M2 are 22 insertions and 8 deletions in two, `git show --numstat`; 265 insertions and 100 deletions in all, `git diff --shortstat`; `git diff --name-only c68be017f e14034772` lists these seven files and the contract, and nothing else):

```
12	2	ui/e2e/crew-session-live-refresh.spec.ts
12	5	ui/src/components/bridge/BuildReviewButtons.tsx
42	29	ui/src/components/bridge/FullSystem.test.tsx
50	31	ui/src/components/bridge/__tests__/BridgeNotifications.test.tsx
34	30	ui/src/components/bridge/__tests__/BridgeSystemComms.ad1202.test.tsx
105	0	ui/src/components/bridge/__tests__/writesSettle.bf1130.test.tsx
10	3	ui/src/components/bridge/bridgeWrites.ts
```

`bridgeWrites.ts` (BW-E1 and BW-E2) exports `ANSWER_NOT_SHOWN`, "The HXI could not show the vessel's answer." (line 107), and `NotificationWrites.run` (lines 140 to 149) now settles in a `finally`. It puts its busy entry (`{ busy: true, text: null }`) as before, holds `let text: string | null = ANSWER_NOT_SHOWN`, replaces that inside a `try` with what `note(await sendWrite(input, init))` gives, and its `finally` puts `{ busy: false, text }` only when `this.entries.get(id) === started`: the identity check of BF-1116 stays, so a row that `retain` dropped, and a later write of the same row, are not touched by an earlier write's end. When `note` throws, the row ends with the fallback text and the error still goes to the caller; there is no `catch` (a programming error is not hidden), and a `finally` with a `null` text would read as success. For every answer a route gives today `note` returns, and the entry, the text and the order of the operations are the base's. `run` has five callers at the merged tree (searched in `ui/src`, `*.ts` and `*.tsx`, for `.run(`, `extends NotificationWrites`, `new NotificationWrites` and `new CrewWrites`): `BridgeNotifications.tsx:222` (Mark read) and `:227` (Accept), `useThreadLocks.ts:18` (the thread lock), `crewWrites.ts:42` (`CrewWrites.send`, called by the seven Personnel writes in `StandingOrders.tsx` and `SkillManagement.tsx`) and the new test file. The other `sendWrite` users (`BridgePanel.tsx:382`, `BridgeSystem.tsx:112`, `FullSystem.tsx:231`, `BridgeCommunications.tsx:78`, `buildQueueApprove.ts:29` and `communicationsSettings.ts:61` and `:74`) do not use `run`; the first three call a fixed mapper and take no callback.

`BuildReviewButtons.tsx` (BR-E1 to BR-E3) imports `ANSWER_NOT_SHOWN` from `./bridgeWrites` (line 8; `bridgeWrites.ts` has one import, `../../utils/crewScopeFetch`, and that file has none, searched when these notes were drafted, so there is no import cycle). `useBuildReview`'s `start` (lines 23 to 33) still returns when a write is running for the build, then sets the build's entry in the page-wide `useRunningBuilds`, holds `let text = ANSWER_NOT_SHOWN`, and inside a `try` calls `report(null)` and then `text = await write(buildId)`; its `finally` clears the build's entry and calls `report(text)`, so with an answer the order is the base's. When `write` or the first `report(null)` throws, the build is no longer running, `report` gets `ANSWER_NOT_SHOWN` (when that report throws too, display is not guaranteed and that second error is the one the caller gets), and the error goes to the caller. When the last `report(text)` throws after a good write, the build is already cleared (the clear comes first), nothing more is reported and that error goes to the caller, as on the base. The entry is shared by the whole page, so before this change a writer or a first report that threw left every Approve and Reject of that build pending until the page was reloaded (F320). The hook has two consumers (searched in `ui/src`): `BridgeCards.tsx:104` (the task card) and `BuildReviewButtons.tsx:57`, whose controls `FullKanban.tsx:69` and `IntentSurface.tsx:2096` mount.

Unchanged, as the contract's section 8 lists (repeated under Findings recorded, Stated limits): what a screen shows for any answer that a route gives today, and every request's URL, method, body and header; a thrown error still reaches the caller (in a click handler it is an unhandled rejection in the console, as on the base), and the lines that follow a write that throws in its caller do not run (a Revoke confirmation stays open). No route, component, style or store changes; the one new string, `ANSWER_NOT_SHOWN`, shows only when the HXI's own code threw while it handled an answer.

What each case proves (the contract's section 4 table; every case asserts its premise first, and every held request is released in a `finally`). TP, `writesSettle.bf1130.test.tsx` (new, 105 lines), mounts the real `NotificationCard` over a real `NotificationWrites`, a real `CrewWrites` and the real `useBuildReview` (through `renderHook`) with `fetch` stubbed (`vesselAnswers(reply)` gives every request `reply`'s response; its answers have the shapes of `src/probos/routers/system.py:548` and `crew.py:778`, as its header says) and passes callbacks that throw (`broken`, an error with the message `broken note`), because no route's answer makes a production callback throw today.
- **S-1** (red on the base): a card whose `note` throws: after one request to the card's ack route (`/api/notifications/n1/ack`, answered `{ acknowledged: true }`) and the error reaching the caller, Mark read has no `aria-busy` and `notification-write-status` reads `The HXI could not show the vessel's answer.`.
- **S-2** (the green guard): two writes of one row, both held; the earlier one's `note` throws and its error reaches the caller, and the row is still `{ busy: true, text: null }` (the later write is not ended by the earlier one); once the later write is answered the row is `{ busy: false, text: 'the later answer' }`. Green on the base and on the candidate; rows W1, W2 and W3 kill it.
- **S-3** (red): a Personnel write (`CrewWrites.send` for a directive's Approve, `/api/crew/directives/d1/approve`, answered `{ approved: true, directive_id: 'd1' }`) whose `says` throws: one request is sent, the error reaches the caller, and the row is `{ busy: false, text: <the fallback text> }`.
- **S-4** (red): a build whose writer throws: the writer was called once, the error reaches the caller, `busy` is false, and the reporter was called with `null` and then with the fallback text.
- **S-5** (red): a build whose reporter throws (on every call): the reporter was called, the writer was not, the error reaches the caller and `busy` is false.

The nine held-request definitions of F293 (17 instances) in the three older Bridge test files now start their request inside a `try`, assert there that it was sent and answer it in the `finally`: in T1 (`BridgeNotifications.test.tsx`) `fences pending completion on <change>` (5 instances: sequence, generation, navigation, away-and-back and unmount; T1-E3), `lets a newer card activation supersede an older pending response` (T1-E4) and `cancels when the mounted Bridge source hides, even if reopened before completion` (T1-E5); in T2 (`BridgeSystemComms.ad1202.test.tsx`) the Shutdown case and the Communications Search case (T2-E1 and T2-E2); in T3 (`FullSystem.test.tsx`) four service-readiness cases that each run once for `BridgeSystem` and once for `FullSystem` (T3-E1 to T3-E4). The assertion that its request was sent (the base's own) stays in the `try` as the premise; a resolver is declared `... | undefined` where the base had a definite-assignment `!`, and the release uses `?.`, so a case that fails before its request is sent keeps its own error and does not lose it to a `TypeError`; T3-E2 adds `expect(resolveRefresh).toBeTypeOf('function')`, because the base had no assertion that its request was sent. T1-E4 asserts the two exact request URLs, in the order of the two clicks, in place of the base's two `!` calls, and its `finally` answers every request it holds, the newer first. No assertion of the base was removed. The edited cases are green on the base and on the candidate; the release probes below are their proof.

The two cases of F296 (T1-E1 and T1-E2, `renders an Accept button and POSTs to the accept endpoint on click`; T1-E6, `marks read through a separate native control without opening or accepting`) ended before their answer settled the card, so each printed one `not wrapped in act` line on the base. They now answer with their route's shape (`{ dispatched: true, intent: 'direct_message', responders: 1 }` for Accept and `{ acknowledged: true }` for Mark read; the candidate review's property 5 reads them against `system.py:615` and `:548`) and wait, after the request-count and method assertions, until the pressed control no longer has `aria-busy` (`waitFor`, bounded by the testing library's default of 1,000 ms).

The spec's four edits (PW-E1 to PW-E4, `crew-session-live-refresh.spec.ts`, whose six `checked failure notification navigation` tests run at two widths by three activations): the two acknowledgement routes answer `{ acknowledged: true }` (Mark read) and `{ acknowledged: syntheticHistory.length }` (Mark all read: a count, 51 unread synthetic notifications by the contract's section 5 and the candidate review) in place of `{ ok: true }`, which neither route sends (`system.py:548` and `:555`); after the Mark read answer has finished and the card's later read has ended, `notification-write-status` is absent; and after the Mark all read answer has finished, opening the Bridge shows no `bridge-ack-all-status`. Each answer is awaited (`page.waitForResponse` and `finished()`) before the negative assertion it governs. By the contract's reading (section 1, item 4), with the old answer shape the page would show "could not be read" and nothing in the spec noticed; rows X1 and X2 below are the browser proof that it now does. `tsc -b` covers `ui/src` only (`ui/tsconfig.json`, `include`), so no type check covers the spec: its Chromium runs below parse and execute it, and Playwright's transform removes the types without checking them (the contract's section 7 calls the run the spec's type and syntax check; it is the syntax and the behaviour that the runs check, not the types).

| File | At the base (`c68be017f`: sha256 of the working-tree CRLF file, its bytes; the committed blob's bytes) | At `e14034772` (the oracle's stage final: sha256 of the working-tree CRLF file, its bytes; the committed blob's id and bytes) |
|---|---|---|
| `bridgeWrites.ts` (BW) | `6748977A3479A3E574B4E4DDB539E043B0D0164BE6D0DDAD9B64CED73A9321F0` (9,037 bytes; blob 8,876) | `6F54C2A7AD4CC80EF4B92617C0F8091A4311080153C2520AFECF52EFA12CAB18` (9,390 bytes; blob `a7a4760b5`, 9,222) |
| `BuildReviewButtons.tsx` (BR) | `953A785A4A9552158B7C1C72F985906057F4556A823759FBE8F35F49B597D166` (2,559 bytes; blob 2,497) | `1323F8CD1D5CD139A96EDFBF367B3A6EFF882EBCF84DB1F342EE39D15F3F88E2` (2,970 bytes; blob `6ffb44335`, 2,901) |
| `BridgeNotifications.test.tsx` (T1) | `2C8CDFDD1C76A371EDE6BDC5B1466EA389DD7E699724EAFEA7B9466F1FE7744F` (30,608 bytes; blob 30,056) | `2F4B9DAAD7FD74D775F8FAEDB37EF684F691C9E62EED0EA9942486F901D3CBF4` (31,458 bytes; blob `e674a6ef4`, 30,887) |
| `BridgeSystemComms.ad1202.test.tsx` (T2) | `599C763F02341AA411B94155777BE286C9F69E0C008D5913CEDDCBD8365A71CE` (35,502 bytes; blob 34,830) | `698C38ED2E2E327A56C5A8E6270C170F273764E3D891702CA3D8764758DD166B` (35,622 bytes; blob `4d98d2e72`, 34,946) |
| `FullSystem.test.tsx` (T3) | `C5E2AF16DFB64616C6C74A3942670877723A3068EA7A85C13439B9AF35E876D5` (30,297 bytes; blob 29,697) | `D8E0661F624953F439C68D42CE943A14CD91E238CC1D1C103E262B4733363686` (30,601 bytes; blob `67bd943a0`, 29,988) |
| `crew-session-live-refresh.spec.ts` (PW) | `60EEA47BB512233D0AE7667D79AEE19E4AC62B32E3CC64A10B3C583B1431B099` (30,709 bytes; blob 30,048) | `DD6940268F110E686BB87BA7780ED3D96BFA4546CCF9ECCCFD77104442402B96` (31,581 bytes; blob `7e7cbf8ab`, 30,910) |
| `writesSettle.bf1130.test.tsx` (TP, new) | none | `385526F1B78534085E9A3B0E83FEFF90698063B29F1206232C81B5C0B7BCC081` (5,556 bytes; blob `baa2eb7f1`, 5,451) |

The seven files equal the files the orchestrator's script emitted from the contract's blocks (`oracle-w7/hashes.json`, `stages.final`; `check_blocks_bf1130.py` over the base files: 22 blocks, 21 SEARCH/REPLACE (5 production and 16 test blocks) and 1 new file, each SEARCH once; the 9 mutation rows' `old` each once in its emitted file and the 2 spec rows' once in the spec; and, by `check_probes_bf1130.py`, the 9 probes' lines each once in the base's file and once in the stage `tests` file). They equal the oracle's stage final at the commit (`Get-FileHash` over the work tree, clean at `342c26b73`, read when these notes were drafted) and the Builder's table of sha256 and git blob ids (`builder-bf1130-reports.md`, turn 2; its blob ids equal `git rev-parse e14034772:<path>`). The five test-side files hash the same at stage `tests` and at stage `final`, and the Builder checked them against stage `tests` before it applied a production block. `oracle-w7/hashes.json` equals `hashes.r2.json`, the emission of revision 2: revision 3 moved no block and no hash (the c0b message). The base column is the oracle's `base` map (the six existing files as the Builder found them at its Step 0); each hash was also read from the same file in `speech-hxi-f134` (HEAD `c68be017f`, clean), whose sizes are given. The working-tree files are CRLF and the committed blobs LF (`git ls-files --eol`: `i/lf w/crlf` for each of the seven), so each blob is smaller by the file's line count. The scratch tree `speech-hxi-f136`, where the Builder's runs, the campaign and the probes ran, holds the same seven files over the base (sha256 compared with the branch tree when these notes were drafted).

**The merge of `origin/main`**, made after the code and before the documents and the broad gate: `342c26b73094b57fd8e2eb106882a8fb6a645c86` (tree `00c4ce079c886233c8957d484ac102b9a1213113`; its `ui/` tree is `f883a084ef4c54231e1e9c91a552f5b9519e160b`, the same as `e14034772`'s; parents `e14034772` and `b09c9e5be8866d77a445722161d761a784af3c5e`, the merge of pull request #2257). Main moved by that one merge since the base (the main lane's slice 2 of #1927): 13 files, three under `src`, four under `tests`, one build prompt, `PROGRESS.md`, `DECISIONS.md`, the ledger pair and the gate flake record, and none under `ui/` (`git diff --name-only e14034772 342c26b73 -- ui` prints nothing), so the runs, the campaign, the probes and the candidate review, all made at the seven files, stand for it. There was no conflict: the branch had not touched `PROGRESS.md` or `DECISIONS.md`. The commit message is `msg-merge-bf1130.txt`. **The second merge of `origin/main`**, made the same way after the first: `5882b6a1371068578ca1a1fb100a8f75bc16bcaf` (tree `3dd19d3ddc8e1d9e7b0084982548d96304887b0d`; its `ui/` tree is `f883a084ef4c54231e1e9c91a552f5b9519e160b` again; parents `342c26b73` and `94492b06c90be47a488e64a81454cb47cbfbb843`, the merge of pull request #2258, the main lane's slices 1 and 2 of #2254, dated 17:51:46Z by `git log`). Main moved by that one merge since the first: 14 files, five under `src`, three under `tests`, two build prompts, `PROGRESS.md`, `DECISIONS.md` and the ledger pair, and none under `ui/` (`git diff --name-only 342c26b73 5882b6a13 -- ui` prints nothing), so the type check, both shards of the whole UI suite and the three browser runs, all taken at `342c26b73`, stand for it. There was no conflict, and the commit message is `msg-merge2-bf1130.txt`.

### Red first (M1) and the focused set (M2)

The guarded runs (the orchestrator's three base runs through `measure_base_runs.ps1` over `vitest_beside.ps1`, and the Builder's Run M1 through `vitest_beside.ps1`, each beside the other lane's broad gate; the Builder's Runs A and B through `vitest_guarded.ps1`, with no gate running; one worker, a 1,024 MB tree cap and 290 s; each row is the run's `RESULT` line and `Tests` summary read from the saved logs in `%TEMP%\hxi-capped`, for the base runs also from `w7-prep/base-bf1130-summary.md`; the time in each row's first cell is the run's UTC end time from the runner's `vitest-guarded.csv`; the Builder's Run M1 ran with `--reporter=verbose` and its Runs A and B with `--reporter=default`, as its brief says). Run M1 is TP, T1, T2 and T3 (the new file and the three older Bridge files, the test blocks at stage `tests` over the base's production files); Run A is those four and eight existing files, 12 in all, and Run B is one existing file, `src/__tests__/BuildQueueApprove.bf937.test.tsx` (the contract's section 7). The four runs beside a gate read `gate running True` in the guard's first line (the start charge 80.0% to 81.2%, bound 85%; the base runs watched the other lane's gate `bf1018s2` by its guard log, and the Builder's Run M1 ran beside its gate `bf1129`); none was stopped (each `RESULT` line reads `killed=no`), and a search of the twelve records of those four runs (`beside-*-bf1130`) found no `TRIPPED`, `REFUSED` or `killed=yes`, and one `WARNING`: the wrapper's own note in Run M1's record that its old parent-id-only walk would have counted 7 processes (533 MB) against the fixed walk's 6. The Builder's three ran in windows the orchestrator opened by a file (Departures).

| Run | Tree | Files | Tests |
|---|---|---|---|
| Run M1 on the base's production files (the Builder, `m1-bf1130-red`, 36.8 s, peak 533 MB; the test blocks at stage `tests`) (ended 16:24:18Z) | scratch tree `speech-hxi-f136` at `c68be017f`, production files unmodified | 4 | 4 failed, 173 passed (177): TP 4 failed and 1 passed, T1 57, T2 41 and T3 74 passed; 0 `not wrapped in act` lines |
| T1 alone on the base (the orchestrator, `t1-base-bf1130`, 6.6 s, peak 415 MB) (ended 15:00:04Z) | work tree `speech-hxi-f134` at `c68be017f`, clean | 1 | 57 passed; 2 `not wrapped in act` lines |
| Run A on the base (`runA-base-bf1130`, 58.4 s, peak 540 MB; Run A's 11 existing files) (ended 15:01:08Z) | work tree `speech-hxi-f134` at `c68be017f`, clean | 11 | 296 passed; 4 `not wrapped in act` lines |
| Run B on the base (`runB-base-bf1130`, 7.5 s, peak 441 MB) (ended 15:01:23Z) | work tree `speech-hxi-f134` at `c68be017f`, clean | 1 | 16 passed; 20 `not wrapped in act` lines |
| Run A (the Builder, `m2-bf1130-runA`, 55.5 s, peak 546 MB; the seven files at stage `final`) (ended 16:39:38Z) | scratch tree `speech-hxi-f136`, the seven files over the base | 12 | 301 passed (the base's 296 and TP's 5); 2 `not wrapped in act` lines |
| Run B (the Builder, `m2-bf1130-runB`, 6.0 s, peak 458 MB) (ended 16:39:59Z) | scratch tree `speech-hxi-f136`, the seven files over the base | 1 | 16 passed; a stderr file byte-identical to the base Run B's (20 such lines) |

Run A's 301 cases by file are T2 41, T1 57, T3 74, `PersonnelPanels.bf1128` 29, `BridgeEnvironmentFeed` 9, `BridgeCommunications.bf1123` 27, `BridgeNotifications.preClear` 17, `BuildReview.bf1122` 29, `SkillManagement` 7, `BridgeNotifications.issue1414` 1, TP 5 and `StandingOrders` 5 (the Builder's report).

The 4 red cases of Run M1 are exactly S-1, S-3, S-4 and S-5 (4 `x` lines in the saved log), its one green case in TP is S-2, and every case of T1, T2 and T3, edited or not, is green with the base's counts (57, 41 and 74). The first failure of each red case is the assertion the contract's section 4 table names, after the premise the table names for it (the Builder's report gives the line in TP and the saved log agrees; each is an assertion, none an exception): S-1 at the `not.toHaveAttribute('aria-busy')` of Mark read (TP:47; the button has `aria-busy="true"`), S-3 at `expect(writes.get('d1')).toEqual({ busy: false, text: NOT_SHOWN })` (TP:79; the row is `{ busy: true, text: null }`), S-4 at `expect(result.current.busy).toBe(false)` (TP:90; true) and S-5 at the same assertion (TP:103; true). So no case failed at its premise, and S-2 is green on the base, as the contract says it is. After the two production files are in place all 5 instances are green in Run A (301). The base's T1 alone printed 2 `not wrapped in act` lines and Run M1 prints none: those two lines belong to the two F296 cases, whose test blocks are already in place at stage `tests`.

Runs A and B print what the base prints, less the two lines of F296. Run A's stderr has 2 lines with `not wrapped in act` against the base's 4: the two gone are exactly T1's two F296 cases, and the two left are the same two `BridgeEnvironmentFeed.ad1202` cases as on the base (the volume range and the voice picker); the one other stderr block is React's `unique key` warning for `ThreadTable` in a `FullSystem.test.tsx` case, which the base prints too (the contract's follow-up F313). Run B's stderr is byte-identical to the base's (sha256 `A62C417559F1403139F99369055A83CBF92280BC2DB7A9F5AB13AD56B6EE891E`, 12,028 bytes, 20 lines with `not wrapped in act`). The contract expected exactly this (section 7: T1 prints 2 fewer, TP prints none, the rest is unchanged). A case-sensitive search of the stdout and stderr files of the Builder's Runs A and B, made when these notes were drafted, for `BF-1130`, `ANSWER_NOT_SHOWN`, `Cannot update a component`, `Unhandled`, `Error:`, `Warning:` and `FAIL` finds nothing, so no line is new in kind and no wait or `act` was added beyond the contract's blocks. The contract's section 7 left the peak memory of Run A unmeasured: it is 540 MB on the base and 546 MB with the build, Run B's 441 MB and 458 MB, under the 1,024 MB cap.

### Campaign of record

The orchestrator's runner `run_rows_bf1128.py` (not in the repository; the BF-1128 copy of `run_rows_spec.py`: a row counts as killed only when each case its cell names fails (one failing instance of an id is enough unless the spec gives a count; the record's `failed_names` lists every case that failed), the run is complete, its stderr log is found and no framework timeout occurred; the baseline needs exit 0), one guarded run of TP per row through `vitest_guarded.ps1` (one worker, a 1,024 MB tree cap and 290 s), the file restored and hashed after each run, on the scratch tree `speech-hxi-f136` at the base (its seven files equal the committed candidate's, sha256, compared when these notes were drafted), after the other lane's broad gate had ended (16:41:13 to 16:42:32Z on 2026-12-24: the first time is the baseline's start, its wall time of 7.9 s before its end time of 16:41:21Z in `vitest-guarded.csv`, and the second the time the record was saved; record `campaign-bf1130.json`, console `campaign-bf1130.run.log`, spec `rows-spec-bf1130.json`, generated from the contract's killer cells by `make_rows_spec_bf1130.py`, oracle `oracle-w7/hashes.json`). 10 runs, one at a time: the BASE (TP, 5 instances) passed 5 of 5, and each of the 9 rows of section 6.1 was killed by every case its cell names; 0 restore failures, and no run was stopped or refused (`killed_by_limit` is `no` and `refusal_waits` 0 in all 10 records, so the wrapper delayed none; every `exit` is 0 for the baseline and 1 for each row; each record is complete with its stderr log found, and none reports an unhandled error or a timeout). Each run took 3.4 s to 3.7 s and the highest peak was 352 MB (W4 and B3; the baseline's is 349 MB and the lowest, 343 MB, is W3).

The 9 rows are the contract's section 6.1, each a one-line scratch edit: W1 and B1 turn the `finally` into a `catch`; W2 removes the line that settles the entry, and W3 keeps it but drops its identity check; W4 and B3 replace the fallback text (`null` in `run`, an empty string in `useBuildReview`); B2 removes the line that clears the build's page-wide entry, B4 the first `report(null)` and B5 the last `report(text)`. In every row the cases that failed are exactly the cases its cell names (the record's `failed_names` against the spec, read when these notes were drafted): W1 and W2 fail S-1, S-2 and S-3; W3 fails S-2 alone (the identity check is the one thing the green guard holds); W4 fails S-1 and S-3; B1, B3 and B5 fail S-4 alone; B2 and B4 fail S-4 and S-5. TP has no `it.each`, so every id is a single instance, and the runner's own flag `expect_ok` is true in all 10 records (the console's last line reads `10 runs; restore failures: 0; runs not as expected: []`).

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline: TP (the new test file)) | none | 5 passed (5) | none |
| W1 | `bridgeWrites.ts` | S-1, S-2, S-3 | 3 failed, 2 passed (5) | **S-1**, **S-2**, **S-3** |
| W2 | `bridgeWrites.ts` | S-1, S-2, S-3 | 3 failed, 2 passed (5) | **S-1**, **S-2**, **S-3** |
| W3 | `bridgeWrites.ts` | S-2 | 1 failed, 4 passed (5) | **S-2** |
| W4 | `bridgeWrites.ts` | S-1, S-3 | 2 failed, 3 passed (5) | **S-1**, **S-3** |
| B1 | `BuildReviewButtons.tsx` | S-4 | 1 failed, 4 passed (5) | **S-4** |
| B2 | `BuildReviewButtons.tsx` | S-4, S-5 | 2 failed, 3 passed (5) | **S-4**, **S-5** |
| B3 | `BuildReviewButtons.tsx` | S-4 | 1 failed, 4 passed (5) | **S-4** |
| B4 | `BuildReviewButtons.tsx` | S-4, S-5 | 2 failed, 3 passed (5) | **S-4**, **S-5** |
| B5 | `BuildReviewButtons.tsx` | S-4 | 1 failed, 4 passed (5) | **S-4** |

**Release probes of record** (the proof of F293: an assertion that fails first no longer leaves its request unanswered). The orchestrator's runner `run_probes_bf1130.py` (not in the repository) ran the contract's section 6.2 on the scratch tree `speech-hxi-f136` through `vitest_guarded.ps1` (one worker, a 1,024 MB tree cap and 290 s; 16:43:04 to 16:49:33Z on 2026-12-24; record `probes-bf1130.json`, console `probes-bf1130.run.log`; 24 runs, one at a time). It first ran the six unprobed variants, T1, T2 and T3 as the base had them (the oracle's `base` files, read from a clean tree at the base) and as the candidate has them, each over the candidate's production files: each passed whole (57, 41 and 74 cases), with no marker and no probe error. Then, for each of P1 to P9 (P1 to P3 on T1, P4 and P5 on T2, P6 to P9 on T3: one probe for each of the nine definitions), it replaced one premise line of the test file with the contract's wrap, which wraps the release function so that calling it prints a line that begins `BF1130-RELEASED`, and then throws an error `bf1130-probe` (P2 wraps every completion that T1-E4 holds), ran the whole file on the base's version and on the candidate's version, and restored the file (0 restore failures). Each probe failed exactly the instances the contract's table names, on both versions: 5, 1, 1, 1, 1, 2, 2, 2 and 2 (17 in all); the probe's own error is in the log of every probe run; and the markers are 0 in every run on the base's files and 5, 2, 1, 1, 1, 2, 2, 2 and 2 (18) on the candidate's (P2's two are the two requests of T1-E4). A marker proves that the held request was released after the case threw: on the base's files the throw ends the case and the request is never answered (no marker), and on the candidate's files each case answers it in its `finally`. No other case of a probed file failed in any probe run (the record's `failed_names` lists only the probed definitions; the two failed instances of a T3 definition, which runs once for `BridgeSystem` and once for `FullSystem`, share a title). No run was stopped or refused (`killed_by_limit` is `no` and `refusal_waits` 0 in all 24 records), and the highest peak was 547 MB (P5 on the base's file). The Architect had read the filed claim that an unreleased request can contaminate the next case as unsupported by reading; these runs agree: with the release skipped on the base's files, no other case of the file failed.

### Type check, the whole UI suite and the browser

- `npx tsc -b` and the whole UI suite on the merged tree of the branch (the tree after the first merge of `origin/main`, `342c26b73`, whose `ui/` tree is the one that M1 and M2 made; the second merge, `5882b6a13`, leaves that `ui/` tree as it was, so both results stand for the branch's head): `npx tsc -b`: through `tsc_guarded.ps1` (milestone `w7-merged`; a 2,048 MB cap and 300 s) on the merged branch tree `342c26b73` (`D:\ProbOS-worktrees\speech-hxi-f135`, the merge of `origin/main` `b09c9e5be`; its `ui/` tree `f883a084ef4c54231e1e9c91a552f5b9519e160b`): exit 0 in 30.0 s (peak 1,443 MB; the start charge read 58.0% and no gate was running; 17:41:50Z to 17:42:24Z on 2026-12-24; `tsc-w7-merged-20261224-104150.out.txt` and its `.err.txt` are empty, and `tsc-guarded.csv` holds the row). The whole UI suite: both shards passed, one worker each, through the orchestrator's runner `run_suite_bf1089.ps1` (no gate was running; the runner also compares the live archive file before and after), on the branch tree `342c26b73` (`speech-hxi-f135`, the `ui/` tree `f883a084ef4c54231e1e9c91a552f5b9519e160b`): shard 1 of 2 290 files and 3,671 tests in 700.4 s (peak 1,371 MB of the process tree; 17:42:47Z to 17:54:29Z on 2026-12-24; console `w7-suite-s1.run.log`, the runner's log `w7-suite-s1-20261224-104249.out.txt` under `C:\Users\seang\AppData\Local\Temp\hxi-capped\`) and shard 2 of 2 290 files, 3,406 tests and 1 skipped in 619.7 s (peak 1,485 MB; 17:54:40Z to 18:05:02Z; console `w7-suite-s2.run.log`, log `w7-suite-s2-20261224-105442.out.txt`); together 580 test files and 7,077 tests passed with 1 skipped, and 580 is the number of files under `ui/src` whose names end in `.test.ts`, `.test.tsx`, `.spec.ts` or `.spec.tsx` (a count by name made when these notes were drafted; 579 at the merge of #2256 and the one new file), the runner running each file in exactly one shard; the live archive file was unchanged each time (`LIVE UNCHANGED: True`). A first start of shard 1 with `-WallSeconds 1100` was refused by the capped runner before any test ran (its limit is 900; `w7-suite-s1.refused.run.log`), and shard 1 was started again with the default limit. The emitted files over the base type-checked at exit 0 before any build: `npx tsc -b` through `tsc_guarded.ps1` (milestone `w7-final-r2`; the contract's emitted files of revision 2, which are the committed files, laid over the base in a scratch tree; a 2,048 MB cap and 300 s) exited 0 in 30.4 s (peak 1,506 MB; the start charge read 79.2%; the guard's line reads 15:55:36Z; `tsc-w7-final-r2-20261224-085502.out.txt` and its `.err.txt` are empty, and `tsc-guarded.csv` holds the row). CI's `ui-tests` job (`.github/workflows/ci.yml:232`) runs `npm run test` (`vitest run`) and then `npm run build` (`tsc -b && vite build`) in `ui/` on the pull request.
- **A real browser.** The orchestrator's Chromium runs of the contract's section 12, "Without the Captain", are runs of one spec, `ui/e2e/crew-session-live-refresh.spec.ts` (seven tests: the six `checked failure notification navigation` tests, 90 s each, and `live CrewSession room refreshes and repairs through the sole stream`, with the config's 30 s), through `playwright_beside.ps1` (`-Config playwright.config.ts -Label <label> -Extra "crew-session-live-refresh.spec.ts --workers=1"`, with the wrapper's own memory and time limits; one worker; the config's own Vite dev server on port 5173; every request answered inside the browser by the spec's own routes) in the lab tree `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui` (a real Playwright install; a work tree's `ui/node_modules` is a junction, #2034 F325), made equal to the tree under test by `tools\sync_lab_s4.ps1` (SHA1 of `ui/src` and `ui/e2e`). A routed stub cannot show a real vessel's answer. **The base run** (label `bf1130-base`, the lab made equal to the clean base tree `speech-hxi-f134` at 15:55:54Z: `ui/src` identical, 970 files, and `ui/e2e` identical, 51 files, `w7-lab-sync-base.log`; 15:56:07 to 16:00:09Z on 2026-12-24 by the first and last rows of the sampling CSV; Chromium, one worker): 6 passed (the six navigation tests, 31.4 s to 46.2 s each) and 1 failed (the seventh test, 3.4 s, at spec line 541, column 55: `toBeLessThanOrEqual`, Expected `<= 102`, Received `519`); Playwright's own summary reads `1 failed` and `6 passed (4.0m)`; peak 1,729 MB of the process tree (`pw-bf1130-base.out.txt` and `.csv`; its `.err.txt` is empty). The seventh test answers neither acknowledgement route, so its failure is not this change's: the Architect's consult `w20-w7-rev3` classified it as a stale layout assertion, the contract leaves the test as it is, and a row for it goes on #2034 (Review, revision 3, and Findings recorded). **Stage `final` and the rows X1 and X2.** The same command as the base run, with the label `bf1130-final`, on the lab made equal to the branch (`tools\sync_lab_s4.ps1` from `speech-hxi-f135\ui` at 17:21:26Z: `ui/src` identical, 971 files, and `ui/e2e` identical, 51 files, `w7-lab-sync-final.log`), ran 17:30:36 to 17:34:23Z on 2026-12-24 by the CSV's first and last rows: 6 passed (the six navigation tests, 28.2 s to 45.8 s each) and 1 failed (the seventh test, 1.5 s, at spec line 551, column 55: `toBeLessThanOrEqual`, Expected `<= 102`, Received `519`; it is the failure of the base run, ten lines lower because PW-E1 to PW-E4 add ten lines above it); Playwright's summary reads `1 failed` and `6 passed (3.8m)`; peak 1,778 MB of the process tree (`pw-bf1130-final.out.txt` and `.csv`; its `.err.txt` is empty). **The rows X1 and X2** of the contract's section 6.3 were run next, one line of the lab's copy of the spec changed with the `edit` tool each time (after a line-by-line comparison with the branch's spec that showed it as the only difference), one run each with the same command and the labels `bf1130-x1` and `bf1130-x2`: X1 (line 207, `{ acknowledged: true }` made `{ ok: true }`; the CSV's rows run 17:34:56 to 17:37:20Z) gave 7 failed, peak 1,762 MB: the six navigation tests (17.0 s to 29.4 s each) fail at line 424, `await expect(page.getByTestId('notification-write-status')).toHaveCount(0)`, and the seventh at line 551 as before; X2 (line 211, `{ acknowledged: syntheticHistory.length }` made `{ ok: true }`; the CSV's rows run 17:37:45 to 17:41:20Z) gave 7 failed, peak 1,841 MB: the six (25.0 s to 41.6 s each) fail at line 461, `await expect(page.getByTestId('bridge-ack-all-status')).toHaveCount(0)`, and the seventh at line 551 as before. So the answers of the old fixture, `{ ok: true }`, are noticed now (the spec's new negative assertions fail on them) and the routes' real shapes pass; the contract's expectation of section 6.3, with the seventh test's known failure, is met in both rows. The lab was then restored by the `edit` tool (the spec's sha256 `DD6940268F110E686BB87BA7780ED3D96BFA4546CCF9ECCCFD77104442402B96`, equal to the oracle's stage final and to the branch's file) and made equal to the branch again by `tools\sync_lab_s4.ps1` (`w7-lab-sync-restore.log`: `ui/e2e` identical, 51 files). No gate was running, so the wrapper ran without a guard log. The wrapper's own console lines (its start line with the limits in force, its result line with its stop status and exit code, and its count of lab processes left) were printed to the orchestrator's console and not saved in a file, so this paragraph rests on the child's output, which holds Playwright's own summary of each run, and on the sampling CSV, whose first and last rows give the times above; the wrapper's stop status and exit code of the runs are not retained.
- **Reach.** Injected-only: no answer a route gives today makes a production callback throw, so the change shows only when the HXI's own code throws, and no screen changes for such an answer. The validation is in jsdom (the focused runs, with callbacks that throw) and, for the spec, in Chromium with every request answered inside the browser (stubs); live reach was not measured, and the contract has no live check for the Captain (section 12).

### Review

Each review is a fresh `Diff Reviewer` on `gpt-6.1-sol` (a different model family from the Builder, `claude-sonnet-5.5`, and from the Architect, `claude-opus-5-6`), read-only, by reading and searches: three of the contract (the whole contract, then the delta of each of two repairs) and one of the built candidate. The saved report of the first contract review is headed "Round 0" inside and that of the second "Round 1"; these notes number the rounds 1, 2 and 3.

- **The design and draft** (the Architect, one read-only consult, call `w20-w7`: 14:34:42 to 14:44:10Z on 2026-12-24 through `tools\run_consult_guarded.ps1`; request `architect-wave20-w7.req.md`, answer `architect-wave20-w7.out.txt`; `claude-opus-5-6`, exit 4 because three of its `git grep` reads were denied, and the answer stands): one contract. The request named four items, F293 to F296; the Architect found a fifth, F320, the same missing `finally` in `useBuildReview` that F294 names in `run` (its filed owner line says "with F294"), and kept F313 (the thread rows' missing key in `FullSystem.tsx`) out as a different defect. All five premises held at `df294e854` and none had been repaired since the rows were filed. It found that `run` has five call sites, not two, that no production callback can throw today (so the reach is injected-only), and that F294's repair also protects `CrewWrites.send`. Its design: settle in a `finally` with a text and let the error through; form (a), a `try` and `finally` in each case, for F293, proven by a release probe because a hygiene repair has no red on the base in a normal run; route-shaped answers for F295 and F296. The rejected alternatives are in the contract's section 2.
- **The checks of the draft before any build** (the orchestrator, by command; they are not a review): the 12 blob ids of section 15 equal the base's (above); each of the 22 blocks applies once and each of the 9 mutation rows', the 2 spec rows' and the 9 probes' lines occurs once (`check_blocks_bf1130.py` and `check_probes_bf1130.py`, run again after each patch list); the emitted files type-check over the base (exit 0, above); and the base runs (Red first). The saved revisions are `prompt-bf1130.r0.md` (971 lines), `.r1.md` and `.r2.md` (984 lines each) and `prompt-bf1130.md` (997 lines).
- **Round 1** (the whole contract, revision 0; brief `review-bf1130-contract-brief.md` of 10,381 bytes saved at 14:56:57Z, report `review-bf1130-contract-report.md` saved at 15:19:03Z; 1,243 s and about 150 tool calls by the report): `NOT READY`, four findings, `Size findings: 0`. 1 (P2, tests; T1-E4): the supersession case could pass with its first request unreleased: its two `?.` lookups made both completion calls optional and the only request premise was the count of two, so an unexpected first key passed while the first request stayed unanswered (F293 itself). 2 (P2, tests; TP's S-3): the test used `/api/crew/a1/directives/d1/approve`, a route that does not exist (the caller uses `/api/crew/directives/<id>/approve`, `StandingOrders.tsx:159-165`, `crew.py:761-778`), and the stub answered any URL. 3 (P3, text; section 1, section 2 rule 1, BR-E2): the guarantee of fallback text exceeded the code for a terminal reporter that throws: when the last `report` throws, the cleanup has happened but `ANSWER_NOT_SHOWN` is never passed to the reporter. 4 (P3, text; section 12): the spec has seven tests, not six (six navigation tests at 90 s and the live room test at the config's 30 s). Six of its eleven properties held.
- **The Architect's revision 1** (`w20-w7-rev1`, 15:19:41 to 15:21:55Z, `claude-opus-5-6`, exit 4 for three denied `git grep` reads; request `architect-wave20-w7-rev1.req.md`, answer `architect-wave20-w7-rev1.out.txt`; all four findings upheld, 20 exact-text patches applied mechanically with `tools\apply_patches.py`, each OLD text once; no production line changed): T1-E4 asserts the two exact URLs and answers every held request in its `finally`, the newer first; S-3's URL is the real one; finding 3 is text only, by the table of what throws (a `note`: the fallback is stored by `run`; a `write` or the first `report(null)`: it is passed to `report`; the last `report`: the entry is already cleared and there is no fallback; the error reaches the caller in every case); and the spec's seven results are recorded, with `-MaxMinutes 12` in place of the script's default of 10.
- **Round 2, the delta** (revision 1 against revision 0; brief `review-bf1130-contract-r1-brief.md` of 13,126 bytes saved at 15:25:11Z, report `review-bf1130-contract-r1-report.md` saved at 15:40:42Z; 841 s): `NOT READY`, one finding, `Size findings: 0`. R1-1 (P3, text; section 2 rule 1): the sentence "A reporter that throws again shows nothing." promised a display outcome that the code cannot guarantee, because a reporter can publish the fallback text and then throw (the scenario is injected-only; the reviewer asked for a text edit, not a stronger recovery). Round 1's findings 1, 2 and 4 were resolved and finding 3 except for that sentence; seven of its eight properties held. **The Architect's revision 2** (`w20-w7-rev2`, 15:41:06 to 15:41:41Z, exit 0; request `architect-wave20-w7-rev2.req.md`, answer `architect-wave20-w7-rev2.out.txt`; R1-1 upheld, 3 exact-text patches applied mechanically): the sentence now reads "If that report also throws, display is not guaranteed and that second error reaches the caller", and TP's header comment, which carried a weaker form of the same overclaim, and the status line changed with it; no code, assertion or row changed.
- **Round 3, the delta** (revision 2 against revision 1; brief `review-bf1130-contract-r2-brief.md` of 5,750 bytes saved at 15:43:16Z, report `review-bf1130-contract-r2-report.md` saved at 15:46:40Z; 184 s): `READY`, no finding, `Size findings: 0`: its three properties held (the boundary, claims and reach of a throwing reporter; no remaining guaranteed display outcome for one in the contract or the three emitted files; and a diff of exactly three hunks).
- **Revision 3, and why it had no fourth contract review.** After the build began, the orchestrator's Chromium run of the spec on the base (above) found that the spec's seventh test fails there. Section 12, step 2 of the contract says to stop and report a failure on the base to the Architect: the consult `w20-w7-rev3` (16:02:52 to 16:04:55Z, `claude-opus-5-6`, exit 4 for one denied `git grep` read; request `architect-wave20-w7-rev3.req.md`, answer `architect-wave20-w7-rev3.out.txt`) classified it as a stale assertion, decided to leave the test as it is and file a row, and returned 13 exact-text patches, applied mechanically (each OLD text once). They change only the status line, the expected results of sections 6.3, 12 and 13 and the notes of sections 9, 10, 11, 14 and 15: no block of section 3 or 4 changes, the emitted files and their sha256 are those of revision 2, and the Builder's work is unaffected. The orchestrator read the cited lines and commits before applying them (the c0b message). Revision 3 was not sent to a fourth contract review (the round-three brake); the candidate review, which read the contract at revision 3, and the audits of these Build notes read it again.
- **The built candidate** (the staged change in `speech-hxi-f135` on HEAD c0b, `967f4ddb8`, 7 files, 265 insertions and 100 deletions, index tree `50870a1f8745fd50797e30f8050b6f5ae252a5d9`; brief `review-bf1130-candidate-brief.md` of 9,105 bytes saved at 16:33:15Z, about 16:34Z to 16:43Z, report `review-bf1130-candidate-report.md` saved at 16:43:57Z; 519 s): `READY`, `Size findings: 0`, no finding. The brief gave the contract's section 10 as nine properties with the seams named and said what the orchestrator had measured at that time; the report holds all nine, by reading and searches, among them: unchanged behaviour and order for every answer a route gives today (`bridgeWrites.ts:140-149`, `BuildReviewButtons.tsx:23-33`); each throwing position as section 2 rule 1 states it, with the new comments claiming no more than the code does; the identity check and the callers; the nine older cases (17 instances) with their assertions preserved, premises inside the `try` and releases in the `finally`; the F296 fixtures and the spec's two answers against `system.py`, each wait before the assertion it governs; TP's premises before its failing assertions (TP:47, :79, :90 and :103) with S-2 green by design; the two source guards compatible and no import cycle; and the scope, exactly the seven files of section 0. It ran no test, build, mutation, probe, browser or server, and its list of what it did not verify is in the report.

### Departures

None from the contract's blocks. The seven files equal the oracle's stage final, and the Builder (a fresh `claude-sonnet-5.5` agent, four turns, launched 16:00Z, about 2,480 s in all, mostly waiting for host windows; the brief `builder-bf1130-m1m2-brief.md` of 20,270 bytes, and its first report began `BRIEF READ: 20270`) applied the blocks and returned no finding against the contract or the tree, no departure and no comment of its own (the `BF-1130` lines in the seven files, 1, 1, 2, 2, 0, 0 and 0, are the comments of the contract's blocks). Its reported details: each SEARCH occurred once on the first `edit`; in its first turn the window file `w7-host-window.txt` printed `False` twice, so it ran nothing and ended the turn after the file work, and its Run M1 and its Runs A and B ran in the orchestrator's windows, the first (opened 16:23Z) beside the other lane's gate and the second (opened 16:38Z) after that gate had ended; no command of its failed with `Access is denied`, it ran nothing that starts Python and no spec, dev server or browser, and it edited no file other than its seven allowed paths.

Two departures of the process, not of the contract's blocks. First, the Builder's Run M1 went through `vitest_beside.ps1` (the orchestrator's instruction when it opened the window, because the other lane's broad gate `bf1129` was running); the brief it was given named `vitest_guarded.ps1`. Its Runs A and B and the orchestrator's campaign and probes ran after that gate had ended, through `vitest_guarded.ps1`. Second, revision 3 of the contract (the saved file is stamped 16:06:27Z, the commit c0b 16:09:15Z) was written after the Builder's brief (saved at 15:59:38Z) and its launch; it moved no block and no emitted hash (above), so the Builder's blocks and files did not change.

### Findings recorded

- **Nothing from the candidate review is left to file:** it returned no finding. The findings of round 1 (four) and round 2 (one) were repaired in the contract (Review), and round 3 returned none.
- **The spec's seventh test, to file on #2034 after the merge and a duplicate search (the Architect's draft of the row is in `architect-wave20-w7-rev3.out.txt`, its section 4; found by the base run of this change).** `live CrewSession room refreshes and repairs through the sole stream`, in `ui/e2e/crew-session-live-refresh.spec.ts`, fails on the base `c68be017f` at `:541:55` (`toBeLessThanOrEqual`, Expected `<= 102`, Received `519`); at stage `final` the same line is 551, because PW-E1 to PW-E4 add 0, 5, 3 and 2 lines above it (a `grep` of the spec at `342c26b73` finds the assertion at line 551). It expects the Files rail beside the task panel; since `e3c67dc55` (2026-09-15, #1369) the rail covers a room narrower than 660 px, by design (`WorkspaceFilesRail.tsx:878` and `:948` at the base), and the test opens the default 420 px room (content box x 101 to x 519). While it fails, the steps after that line do not run in the browser (the live projection, the refresh, the gap repair, the reconnect and the cleanup). Reach: one Playwright test, no screen is wrong; pre-existing. Repair, test only: seed a wide room as line 178 does (the Architect's recommendation) or assert the overlay (`data-compact` is `true`), then run the whole test. Owner: the HXI lane, in the next contract that edits this spec. The Architect's search of #2034 for "live-refresh" and "files rail" found only F295 and its filing note; the usual duplicate search is still to run before filing.
- **Section 9's conditional row is not filed.** The contract names five other Bridge test files that hold a request with no `finally` around it: `BridgeNotifications.issue1414.test.tsx:79`, `BridgeFaults.test.tsx:133`, `:256` and `:279`, `BridgeFaults.resolution.bf1010.test.tsx:256`, `:365`, `:396` and `:472`, `BridgeEnvironmentFeed.ad1202.test.tsx:144`, and `ShipsLockerPanel.truth.ad1312s1b.test.tsx:187`, `:284`, `:335` and `:410` (the contract's lines at the base; none of the five files is in this change). The contract files a row for them only if a base probe of section 6.2 makes another case of its file fail, and otherwise names them in F293's tick; no probe run failed another case of its file (Campaign of record), so they are named in F293's tick.
- **F313 considered and left as it is:** the thread rows' missing key in `FullSystem.tsx`, a different defect in a file this change does not touch; its React `unique key` warning for `ThreadTable` is on stderr in the base's runs and in the candidate's.
- **Settled here, to tick on #2034:** F293, F294, F295, F296 and F320 (the row F320 is the filed row for `useBuildReview`), with the note of section 9 in F293's tick (the five other files above, and that the probes did not show an unreleased request making another case fail).
- **The number.** BF-1130 was named for this change on #2173 in the merge note of BF-1128 (comment `8036803839`, 14:49:08Z). The Architect's enumeration in the consult `w20-w7` (section 4 of its answer; the contract's absence A6: the subjects of `git log --all`, the prompts on any ref and in the work trees, the branches, the issue titles in all states and the roadmap) found BF-1130 free in the sources it listed, the highest being the main lane's BF-1129 (issue #2254); the c0 message records it free in every source of the numbering rule when it was committed. The main lane's note on #2173 (comment `8036905008`, 14:53:01Z) says that its own draft had also been numbered BF-1130 (allocated at 14:36:53Z, after that consult had started at 14:34:42Z) and that it renumbered its draft to BF-1131.
- **Stated limits** (the contract's sections 2, 8, 12 and 14): the change shows only when the HXI's own code throws while it handles an answer, which no answer a route gives today causes, so no screen changes and the Captain has no live check; requests are unchanged; a thrown error still reaches the caller (in a click handler an unhandled rejection in the console, as on the base), and the lines that follow a write that throws in its caller do not run (a Revoke confirmation stays open); a reporter that throws on the fallback call does not guarantee that any text shows, and the second error is the one the caller gets; when an assertion fails and the release in a `finally` throws as well, the release's error is the one reported; the three `sendWrite` sites that take no callback keep their form; the spec's seventh test fails on the base and is not repaired here; external prior art was not searched, because this is test hygiene and one guard on patterns the repository already has (section 14).
