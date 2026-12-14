/**
 * AD-1312 S4 (S4-D3, S4-D4, review rounds 1 and 2), section 6.3: useAccessDraft and AccessDraftStrip. A harness renders the hook,
 * two Disclosure openers (data-access-opener) inside a <section> that holds regionRef, and AccessDraftStrip while a draft is open.
 * The render-phase clear makes React discard a render, so the harness records host.access in a layout effect, once per committed
 * render, with the agent and the active flag of that render. Presses and keys go through user-event.
 */
import { StrictMode, useLayoutEffect } from 'react';
import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, screen, cleanup, act, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { Disclosure } from '../../ui/Disclosure';
import { AccessDraftStrip, useAccessDraft, type AccessHost, type AccessState } from '../AccessDraftStrip';
import type { AccessDraft } from '../accessDraft';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.clear();
});

interface Committed { agentId: string; active: boolean; access: AccessState | null }
interface Probe { host: AccessHost | null; committed: Committed[]; applyPresses: number }

const newProbe = (): Probe => ({ host: null, committed: [], applyPresses: 0 });
const ROWS = ['row-1', 'row-2'] as const;
const STRIP = 'h';

const draftFor = (agentId: string, rowKey: string): AccessDraft => ({
  kind: 'skill', enabled: false, agentId, callsign: agentId, itemId: rowKey, itemName: `Item ${rowKey}`, rowKey,
  from: 'F', fromText: 'On', sourceText: 'Source not reported',
});

function Harness({ agentId, active = true, probe }: { agentId: string; active?: boolean; probe: Probe }) {
  const host = useAccessDraft(agentId, active);
  useLayoutEffect(() => {
    probe.host = host;
    probe.committed.push({ agentId, active, access: host.access });
  });
  return (
    <section ref={host.regionRef} tabIndex={-1} aria-label="Draft region" data-testid="region">
      {ROWS.map(rowKey => {
        const access = host.access !== null && host.access.draft.rowKey === rowKey ? host.access : null;
        return (
          <div key={rowKey}>
            <Disclosure
              expanded={access !== null}
              controls={host.stripId}
              data-access-opener={rowKey}
              data-testid={`opener-${rowKey}`}
              onToggle={() => host.toggle(draftFor(agentId, rowKey))}
            >
              Opener {rowKey}
            </Disclosure>
            {access !== null && (
              <AccessDraftStrip host={host} access={access} testId={STRIP} status="open" nowText="On" onApply={() => { probe.applyPresses += 1; }} />
            )}
          </div>
        );
      })}
      <div data-testid="outcome">{host.outcome}</div>
    </section>
  );
}

type User = ReturnType<typeof userEvent.setup>;

const liveHost = (probe: Probe): AccessHost => {
  if (probe.host === null) throw new Error('the harness has not committed a render');
  return probe.host;
};
const liveAccess = (probe: Probe): AccessState => {
  const { access } = liveHost(probe);
  if (access === null) throw new Error('no draft is open');
  return access;
};

/** Presses the first opener and begins its draft; returns the draft. */
async function openAndBegin(user: User, probe: Probe): Promise<AccessDraft> {
  await user.click(screen.getByTestId('opener-row-1'));
  const draft = liveAccess(probe).draft;
  act(() => { expect(liveHost(probe).begin(draft)).toBe(true); });
  return draft;
}

describe('useAccessDraft and AccessDraftStrip (AD-1312 S4, 6.3)', () => {
  it("6.3-1 agent A's draft ends when the host renders for agent B, in no committed render, and B's opener then opens a draft", async () => {
    const user = userEvent.setup();
    const probe = newProbe();
    const { rerender } = render(<Harness agentId="A" probe={probe} />);

    await user.click(screen.getByTestId('opener-row-1'));
    expect(screen.getByTestId(STRIP)).toBeInTheDocument();
    expect(liveAccess(probe).draft.agentId).toBe('A');

    rerender(<Harness agentId="B" probe={probe} />);
    const forB = probe.committed.filter(entry => entry.agentId === 'B');
    expect(forB.length).toBeGreaterThan(0);
    expect(forB.every(entry => entry.access === null)).toBe(true);
    expect(screen.queryByTestId(STRIP)).toBeNull();

    await user.click(screen.getByTestId('opener-row-1'));
    expect(liveAccess(probe).draft.agentId).toBe('B');
    expect(screen.getByTestId(STRIP)).toBeInTheDocument();
  });

  it('6.3-2 active false ends the draft during render, and active true again shows none', async () => {
    const user = userEvent.setup();
    const probe = newProbe();
    const { rerender } = render(<Harness agentId="A" probe={probe} />);

    await user.click(screen.getByTestId('opener-row-1'));
    expect(screen.getByTestId(STRIP)).toBeInTheDocument();

    rerender(<Harness agentId="A" active={false} probe={probe} />);
    const closed = probe.committed.filter(entry => !entry.active);
    expect(closed.length).toBeGreaterThan(0);
    expect(closed.every(entry => entry.access === null)).toBe(true);
    expect(screen.queryByTestId(STRIP)).toBeNull();

    rerender(<Harness agentId="A" probe={probe} />);
    expect(liveHost(probe).access).toBeNull();
    expect(screen.queryByTestId(STRIP)).toBeNull();
  });

  it("6.3-3 with a draft open the other opener is refused; the open draft's own opener, Discard and Escape each discard it and leave focus on the opener", async () => {
    const user = userEvent.setup();
    const probe = newProbe();
    render(<Harness agentId="A" probe={probe} />);
    const first = screen.getByTestId('opener-row-1');
    const second = screen.getByTestId('opener-row-2');

    await user.click(first);
    expect(first.parentElement).toContainElement(screen.getByTestId(STRIP));
    expect(screen.getByTestId(`${STRIP}-cancel`)).toHaveFocus();

    await user.click(second);
    expect(liveAccess(probe).draft.rowKey).toBe('row-1');
    expect(first.parentElement).toContainElement(screen.getByTestId(STRIP));
    expect(second.parentElement).not.toContainElement(screen.queryByTestId(STRIP));

    await user.click(first);
    expect(screen.queryByTestId(STRIP)).toBeNull();
    expect(liveHost(probe).access).toBeNull();
    expect(first).toHaveFocus();

    await user.click(first);
    expect(screen.getByTestId(`${STRIP}-cancel`)).toHaveFocus();
    await user.click(screen.getByTestId(`${STRIP}-cancel`));
    expect(screen.queryByTestId(STRIP)).toBeNull();
    expect(first).toHaveFocus();

    await user.click(first);
    expect(screen.getByTestId(`${STRIP}-cancel`)).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(screen.queryByTestId(STRIP)).toBeNull();
    expect(first).toHaveFocus();
  });

  it("6.3-4 a settle or finish for a replaced draft leaves the draft that replaced it alone, and its outcome stays with its own crew member", async () => {
    const user = userEvent.setup();
    const probe = newProbe();
    const { rerender } = render(<Harness agentId="A" probe={probe} />);

    await user.click(screen.getByTestId('opener-row-1'));
    const first = liveAccess(probe).draft;
    act(() => { expect(liveHost(probe).begin(first)).toBe(true); });

    rerender(<Harness agentId="B" probe={probe} />);
    expect(liveHost(probe).access).toBeNull();
    await user.click(screen.getByTestId('opener-row-1'));
    const second = liveAccess(probe).draft;
    expect(second).not.toBe(first);
    expect(second.agentId).toBe('B');
    expect(liveAccess(probe).message).toBeNull();
    expect(screen.getByTestId(`${STRIP}-cancel`)).toHaveFocus();

    act(() => liveHost(probe).settle(first, 'x'));
    expect(liveAccess(probe).draft).toBe(second);
    expect(liveAccess(probe).message).toBeNull();
    expect(within(screen.getByTestId(STRIP)).getByRole('status')).toBeEmptyDOMElement();

    act(() => liveHost(probe).finish(first, 'done', STRIP));
    expect(liveAccess(probe).draft).toBe(second);
    expect(screen.getByTestId(`${STRIP}-cancel`)).toHaveFocus();
    expect(screen.getByTestId('outcome')).toBeEmptyDOMElement();

    rerender(<Harness agentId="A" probe={probe} />);
    expect(screen.getByTestId('outcome')).toHaveTextContent('done');
    expect(liveHost(probe).outcome).toBe('done');
    expect(liveHost(probe).access).toBeNull();
  });

  it('6.3-5 begin returns true and then false; while applying, discard and Escape in the strip do nothing', async () => {
    const user = userEvent.setup();
    const probe = newProbe();
    const escapes: boolean[] = [];
    render(
      <div onKeyDown={event => { if (event.key === 'Escape') escapes.push(event.defaultPrevented); }}>
        <Harness agentId="A" probe={probe} />
      </div>,
    );

    await user.click(screen.getByTestId('opener-row-1'));
    const draft = liveAccess(probe).draft;
    const apply = screen.getByTestId(`${STRIP}-confirm`);
    await user.click(apply);
    expect(apply).toHaveFocus();
    expect(probe.applyPresses).toBe(1);

    let first = false;
    act(() => { first = liveHost(probe).begin(draft); });
    expect(first).toBe(true);
    expect(liveAccess(probe).applying).toBe(true);
    expect(apply).toHaveAttribute('aria-busy', 'true');
    let second = true;
    act(() => { second = liveHost(probe).begin(draft); });
    expect(second).toBe(false);

    act(() => liveHost(probe).discard());
    expect(screen.getByTestId(STRIP)).toBeInTheDocument();
    expect(liveAccess(probe).draft).toBe(draft);
    expect(apply).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(escapes).toEqual([true]);
    expect(screen.getByTestId(STRIP)).toBeInTheDocument();
    expect(liveAccess(probe).applying).toBe(true);
    expect(apply).toHaveFocus();

    // Premise: once the write has settled, the same discard closes the strip, so the no-ops above were the write's doing.
    act(() => liveHost(probe).settle(draft, null));
    expect(liveAccess(probe).applying).toBe(false);
    act(() => liveHost(probe).discard());
    expect(screen.queryByTestId(STRIP)).toBeNull();
    expect(screen.getByTestId('opener-row-1')).toHaveFocus();
  });

  it('6.3-6 finish moves focus to the opener only when focus was in the strip or on body, and to the region when asked', async () => {
    const user = userEvent.setup();

    const body = newProbe();
    const bodyView = render(<Harness agentId="A" probe={body} />);
    const onBody = await openAndBegin(user, body);
    (document.activeElement as HTMLElement).blur();
    expect(document.activeElement).toBe(document.body);
    act(() => liveHost(body).finish(onBody, 'done', STRIP));
    expect(screen.queryByTestId(STRIP)).toBeNull();
    expect(screen.getByTestId('opener-row-1')).toHaveFocus();
    bodyView.unmount();

    const away = newProbe();
    const awayView = render(<><button type="button" data-testid="outside">Outside</button><Harness agentId="A" probe={away} /></>);
    const elsewhere = await openAndBegin(user, away);
    screen.getByTestId('outside').focus();
    expect(screen.getByTestId('outside')).toHaveFocus();
    act(() => liveHost(away).finish(elsewhere, 'done', STRIP));
    expect(screen.queryByTestId(STRIP)).toBeNull();
    expect(screen.getByTestId('outside')).toHaveFocus();
    expect(screen.getByTestId('outcome')).toHaveTextContent('done');
    awayView.unmount();

    const inStrip = newProbe();
    const stripView = render(<Harness agentId="A" probe={inStrip} />);
    const inApply = await openAndBegin(user, inStrip);
    screen.getByTestId(`${STRIP}-confirm`).focus();
    expect(screen.getByTestId(`${STRIP}-confirm`)).toHaveFocus();
    act(() => liveHost(inStrip).finish(inApply, 'done', STRIP));
    expect(screen.queryByTestId(STRIP)).toBeNull();
    expect(screen.getByTestId('opener-row-1')).toHaveFocus();
    stripView.unmount();

    const region = newProbe();
    render(<Harness agentId="A" probe={region} />);
    const toRegion = await openAndBegin(user, region);
    screen.getByTestId(`${STRIP}-confirm`).focus();
    expect(screen.getByTestId(`${STRIP}-confirm`)).toHaveFocus();
    act(() => liveHost(region).finish(toRegion, 'done', STRIP, true));
    expect(screen.queryByTestId(STRIP)).toBeNull();
    expect(screen.getByTestId('region')).toHaveFocus();
    expect(screen.getByTestId('opener-row-1')).not.toHaveFocus();
  });

  it('6.3-7 an unmounted host has no current draft, so begin, isCurrent and finish do nothing, and the same holds under StrictMode', async () => {
    const user = userEvent.setup();

    const plain = newProbe();
    render(<button type="button" data-testid="outside">Outside</button>);
    const plainView = render(<Harness agentId="A" probe={plain} />);
    await user.click(screen.getByTestId('opener-row-1'));
    const draft = liveAccess(plain).draft;
    act(() => { expect(liveHost(plain).begin(draft)).toBe(true); });
    expect(liveHost(plain).isCurrent(draft)).toBe(true);
    const committed = liveHost(plain);
    plainView.unmount();

    screen.getByTestId('outside').focus();
    expect(screen.getByTestId('outside')).toHaveFocus();
    expect(committed.isCurrent(draft)).toBe(false);
    expect(committed.begin(draft)).toBe(false);
    act(() => committed.finish(draft, 'done', STRIP));
    expect(screen.getByTestId('outside')).toHaveFocus();

    const strict = newProbe();
    const strictView = render(<StrictMode><Harness agentId="A" probe={strict} /></StrictMode>);
    await user.click(screen.getByTestId('opener-row-1'));
    const strictDraft = liveAccess(strict).draft;
    act(() => { expect(liveHost(strict).begin(strictDraft)).toBe(true); });
    expect(liveHost(strict).isCurrent(strictDraft)).toBe(true);
    const strictHost = liveHost(strict);
    strictView.unmount();
    expect(strictHost.isCurrent(strictDraft)).toBe(false);
  });
});
