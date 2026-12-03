/**
 * AD-1202 slice 1a: the mounted Bridge shell.
 *
 * The shared controls have their own tests (`components/ui/__tests__`). This
 * file mounts what a user meets: `IntentSurface`, which owns the BRIDGE
 * launcher and renders `BridgePanel`, beside the self-gating approvals centre
 * (the composition `App.tsx` mounts; rendering `App` would drag in the three.js
 * canvas for nothing). It drives the Bridge with the keyboard, because the
 * defects this slice repairs are the ones a pointer-driven test cannot see: a
 * launcher left in the Tab order under the panel that covers it, a closed
 * panel still reachable by Tab and by assistive technology, and focus that
 * never moves into the panel or back out of it.
 *
 * The styles case holds the styles the migration must not move. Its expected
 * values were read from the pre-change source at `HEAD`, never from the
 * converted code.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { act, render, screen, cleanup, fireEvent, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useStore } from '../../../store/useStore';
import type { NotificationView } from '../../../store/types';
import { IntentSurface } from '../../IntentSurface';
import { ApprovalsCenterPanel } from '../../approvals/ApprovalsCenterPanel';
import { NotificationCard } from '../BridgeNotifications';
import { closedSurfaceProps } from '../../ui/overlay';

const NOW_S = Math.floor(Date.now() / 1000);

/** The notification context route takes 64 hex characters. */
const NOTIFICATION_ID = 'a'.repeat(64);

const CAPABILITY_ROW = {
  id: 'cap-1',
  agent_id: 'engineering-3',
  kind: 'continue',
  target: 'continue: summarise the incident log',
  rationale: 'cut off after 3 passes',
  work_item_id: null,
  status: 'pending',
  created_at: NOW_S,
  decided_at: null,
  decided_by: '',
  decision_reason: '',
  payload: null,
  can_retry_fulfilment: false,
};

function okJson(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 200 });
}

/** The abort signals of the notification context reads, which never answer. */
let contextSignals: AbortSignal[] = [];

/** The capability queue holds one pending row, the skill queue none, and a
 *  notification context read never answers, so a pending open stays pending. */
function shellFetch() {
  return vi.fn((input: RequestInfo | URL, options?: RequestInit): Promise<Response> => {
    const url = String(input);
    if (url.includes('/context')) {
      if (options?.signal) contextSignals.push(options.signal);
      return new Promise<Response>(() => {});
    }
    if (url.startsWith('/api/capability-requests')) {
      return Promise.resolve(okJson({ view: 'actionable', requests: [CAPABILITY_ROW] }));
    }
    if (url.startsWith('/api/skill-requests')) return Promise.resolve(okJson({ requests: [] }));
    return Promise.resolve(okJson([]));
  });
}

function resetShellState(): void {
  contextSignals = [];
  useStore.getState().cancelPendingApprovals();
  const initial = useStore.getInitialState();
  useStore.setState({
    approvalResources: initial.approvalResources,
    approvalPoll: initial.approvalPoll,
    approvalControllers: { capability: null, skill: null },
    approvalIssuedSeq: { capability: 0, skill: 0 },
    pendingApprovals: [],
    decidedApprovals: new Set<string>(),
    approvalRequestSeq: 0,
    capabilityDecisionRevision: 0,
    capabilityApprovalEpoch: 0,
    liveRepairEpoch: 0,
    approvalAppliedSeq: { capability: 0, skill: 0 },
    approvalsCenterOpen: false,
    bridgeOpen: false,
    agentTasks: [],
    notifications: [],
    notificationNavigation: null,
    missionControlTasks: [],
    wardRoomDmChannels: [],
    wardRoomUnread: {},
  });
}

function makeNotification(overrides: Partial<NotificationView> = {}): NotificationView {
  return {
    id: NOTIFICATION_ID,
    agent_id: 'p',
    agent_type: 'producer',
    department: 'ops',
    notification_type: 'action_required',
    title: 'Crew session failed',
    detail: 'd',
    action_url: '',
    created_at: NOW_S,
    acknowledged: false,
    ...overrides,
  };
}

/** The composition `App.tsx` mounts, plus whatever else a case needs beside it. */
function mountShell(extra?: React.ReactNode) {
  return render(
    <>
      <IntentSurface />
      <ApprovalsCenterPanel />
      {extra}
    </>,
  );
}

const launcher = () => screen.getByRole('button', { name: /^BRIDGE/ });
const panel = () => screen.getByTestId('bridge-panel');
const bridgeHeading = () => screen.getByRole('heading', { name: 'Bridge' });
const bridgeOpen = () => useStore.getState().bridgeOpen;

/** Open the Bridge from its launcher with Enter, as a keyboard user does. */
async function openFromLauncher(user: ReturnType<typeof userEvent.setup>): Promise<void> {
  launcher().focus();
  await user.keyboard('{Enter}');
  expect(bridgeOpen()).toBe(true);
}

/** The panel with every shell control on screen: a pending approval, an unread
 *  notification and the Communications station expanded. */
async function mountPopulatedShell(user: ReturnType<typeof userEvent.setup>) {
  useStore.setState({ notifications: [makeNotification({ id: 'b'.repeat(64), notification_type: 'info' })] });
  mountShell();
  await user.click(launcher());
  await screen.findByTestId('bridge-approval-row');
  await user.click(screen.getByRole('button', { name: /^Communications \(/ }));
  await screen.findByTestId('ward-room-action');
}

beforeEach(() => {
  resetShellState();
  vi.stubGlobal('fetch', shellFetch());
});

afterEach(() => {
  cleanup();
  resetShellState();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('AD-1202 1a the Bridge shell', () => {
  it('closed Bridge carries inert and aria-hidden; open Bridge carries neither', async () => {
    const user = userEvent.setup();
    mountShell();
    const bridge = panel();
    expect(bridge).toHaveAttribute('inert');
    expect(bridge).toHaveAttribute('aria-hidden', 'true');

    await user.click(launcher());
    expect(bridgeOpen()).toBe(true);
    expect(panel()).toBe(bridge);
    expect(bridge).not.toHaveAttribute('inert');
    expect(bridge).not.toHaveAttribute('aria-hidden');

    await user.click(screen.getByRole('button', { name: 'Close Bridge' }));
    expect(bridgeOpen()).toBe(false);
    expect(bridge).toHaveAttribute('inert');
    expect(bridge).toHaveAttribute('aria-hidden', 'true');
  });

  it('launcher: aria-expanded and aria-controls track the Bridge; tabIndex -1 only while open; still found by role while open', async () => {
    const user = userEvent.setup();
    mountShell();
    const toggle = launcher();
    expect(toggle).toHaveAttribute('id', 'bridge-launcher');
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(toggle).toHaveAttribute('aria-controls', 'bridge-panel');
    expect(toggle).not.toHaveAttribute('tabindex');
    expect(document.getElementById('bridge-panel')).toBe(panel());

    await user.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(toggle).toHaveAttribute('aria-controls', 'bridge-panel');
    expect(toggle).toHaveAttribute('tabindex', '-1');
    // It reports and toggles the panel's state, so it stays in the accessibility tree.
    expect(toggle).not.toHaveAttribute('aria-hidden');
    expect(toggle).not.toHaveAttribute('inert');
    expect(screen.getByRole('button', { name: /^BRIDGE/ })).toBe(toggle);

    await user.click(screen.getByRole('button', { name: 'Close Bridge' }));
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(toggle).not.toHaveAttribute('tabindex');
  });

  it('Enter on the launcher opens the Bridge and focuses its heading', async () => {
    const user = userEvent.setup();
    mountShell();
    launcher().focus();
    await user.keyboard('{Enter}');
    expect(bridgeOpen()).toBe(true);
    expect(bridgeHeading()).toHaveFocus();
    expect(bridgeHeading()).toHaveAttribute('tabindex', '-1');
    expect(panel()).toHaveAttribute('aria-labelledby', bridgeHeading().id);
    expect(screen.getByRole('region', { name: 'Bridge' })).toBe(panel());
  });

  it('Escape inside the Bridge closes it and returns focus to the launcher', async () => {
    const user = userEvent.setup();
    mountShell();
    await openFromLauncher(user);
    // Escape from a control inside the panel, not only from the heading.
    await user.tab();
    expect(panel()).toContainElement(document.activeElement as HTMLElement);
    expect(document.activeElement).not.toBe(bridgeHeading());

    await user.keyboard('{Escape}');
    expect(bridgeOpen()).toBe(false);
    expect(launcher()).toHaveFocus();
    expect(launcher()).toHaveAttribute('aria-expanded', 'false');
  });

  it('Close Bridge returns focus to the launcher', async () => {
    const user = userEvent.setup();
    mountShell();
    await openFromLauncher(user);
    screen.getByRole('button', { name: 'Close Bridge' }).focus();
    await user.keyboard('{Enter}');
    expect(bridgeOpen()).toBe(false);
    expect(launcher()).toHaveFocus();
  });

  it('opened by another opener (a button outside), closing returns focus to that opener', async () => {
    const user = userEvent.setup();
    mountShell(
      <button type="button" onClick={() => useStore.setState({ bridgeOpen: true })}>
        Open the Bridge from elsewhere
      </button>,
    );
    const opener = screen.getByRole('button', { name: 'Open the Bridge from elsewhere' });
    await user.click(opener);
    expect(bridgeOpen()).toBe(true);
    expect(bridgeHeading()).toHaveFocus();

    await user.keyboard('{Escape}');
    expect(bridgeOpen()).toBe(false);
    expect(opener).toHaveFocus();
    expect(launcher()).not.toHaveFocus();
  });

  it('opened with nothing focused, closing falls back to the launcher', async () => {
    // A store-driven open has no opener to return to; the launcher is the only place focus can go back to.
    const user = userEvent.setup();
    mountShell();
    (document.activeElement as HTMLElement).blur();
    expect(document.activeElement).toBe(document.body);

    act(() => { useStore.setState({ bridgeOpen: true }); });
    expect(bridgeHeading()).toHaveFocus();

    await user.keyboard('{Escape}');
    expect(bridgeOpen()).toBe(false);
    expect(launcher()).toHaveFocus();
  });

  it('closing while focus is in another surface leaves focus there', async () => {
    const user = userEvent.setup();
    mountShell(<input aria-label="Elsewhere" />);
    await user.click(launcher());
    expect(bridgeOpen()).toBe(true);
    const elsewhere = screen.getByLabelText('Elsewhere');
    elsewhere.focus();
    expect(elsewhere).toHaveFocus();

    act(() => { useStore.setState({ bridgeOpen: false }); });
    expect(bridgeOpen()).toBe(false);
    expect(elsewhere).toHaveFocus();
    expect(launcher()).not.toHaveFocus();
  });

  it('every shell control is a Button primitive', async () => {
    const user = userEvent.setup();
    await mountPopulatedShell(user);
    const controls: Record<string, HTMLElement> = {
      launcher: launcher(),
      close: screen.getByRole('button', { name: 'Close Bridge' }),
      markAllRead: screen.getByRole('button', { name: 'Mark all read' }),
      sectionDisclosure: screen.getByRole('button', { name: /^Approvals \(/ }),
      sectionExpand: screen.getByRole('button', { name: 'Expand Approvals to full view' }),
      refresh: screen.getByRole('button', { name: 'Refresh approval queues' }),
      approvalRow: screen.getByTestId('bridge-approval-row'),
      stationRow: screen.getByTestId('ward-room-action'),
    };
    for (const [name, control] of Object.entries(controls)) {
      expect(control.tagName, name).toBe('BUTTON');
      expect(control, name).toHaveAttribute('type', 'button');
      expect(control, name).toHaveAttribute('data-hxi-focus');
      expect(control.style.minWidth, name).toBe('24px');
      expect(control.style.minHeight, name).toBe('24px');
    }
    // The glyph-only controls name themselves and keep the tooltip the Expand control always had.
    expect(controls.sectionExpand).toHaveAttribute('title', 'Expand to full view');
    expect(controls.refresh).toHaveAttribute('title', 'Refresh approval queues');

    // The disclosure names the body it controls only while that body is rendered.
    const { sectionDisclosure } = controls;
    expect(sectionDisclosure).toHaveAttribute('aria-expanded', 'true');
    const bodyId = sectionDisclosure.getAttribute('aria-controls');
    expect(bodyId).toBeTruthy();
    expect(document.getElementById(bodyId!)).toContainElement(controls.refresh);
    await user.click(sectionDisclosure);
    expect(sectionDisclosure).toHaveAttribute('aria-expanded', 'false');
    expect(sectionDisclosure).not.toHaveAttribute('aria-controls');
    expect(document.getElementById(bodyId!)).toBeNull();
  });

  it('styles the 1a migration must not change', async () => {
    const user = userEvent.setup();
    await mountPopulatedShell(user);
    // Each expectation below was read from the pre-change source at HEAD.
    expect(screen.getByRole('button', { name: /^Approvals \(/ }), 'disclosure')
      .toHaveStyle({ padding: '8px 0', cursor: 'pointer' });
    expect(screen.getByRole('button', { name: 'Expand Approvals to full view' }), 'expand')
      .toHaveStyle({ padding: '8px 4px', fontSize: '10px', color: '#666', cursor: 'pointer' });
    expect(screen.getByTestId('ward-room-action'), 'station row')
      .toHaveStyle({ padding: '5px 6px', borderRadius: '4px', width: '100%', cursor: 'pointer' });
    expect(screen.getByTestId('bridge-approval-row'), 'approval row')
      .toHaveStyle({ padding: '5px 6px', borderRadius: '4px', width: '100%', cursor: 'pointer' });
    expect(screen.getByRole('button', { name: 'Close Bridge' }), 'close')
      .toHaveStyle({ fontSize: '16px', padding: '0 4px', lineHeight: '1', color: '#888', cursor: 'pointer' });
    // The old button had no inline alignment; it took the UA's centring, which the shared reset replaces with
    // a start edge. The glyph must stay centred in its 24 px target.
    expect(screen.getByRole('button', { name: 'Close Bridge' }), 'close alignment').toHaveStyle({ textAlign: 'center' });
    expect(screen.getByRole('button', { name: 'Mark all read' }), 'mark all read')
      .toHaveStyle({ fontSize: '9px', textDecoration: 'underline', color: '#888', cursor: 'pointer' });
    expect(screen.getByRole('button', { name: 'Refresh approval queues' }), 'refresh')
      .toHaveStyle({ color: '#f0b060', cursor: 'pointer' });
    // Open: the launcher is invisible but still the topmost thing under the panel.
    expect(launcher(), 'launcher open').toHaveStyle({
      position: 'fixed', top: '12px', right: '12px', padding: '3px 8px', fontSize: '9px',
      letterSpacing: '1px', zIndex: '25', fontFamily: "'JetBrains Mono', monospace",
      transition: 'opacity 0.15s ease-out', opacity: '0', pointerEvents: 'auto',
    });
    expect(panel(), 'panel').toHaveStyle({
      position: 'fixed', width: '380px', right: '0', zIndex: '26',
      fontFamily: "'JetBrains Mono', monospace", transition: 'transform 0.25s ease-out',
      pointerEvents: 'auto',
    });

    await user.click(screen.getByRole('button', { name: 'Close Bridge' }));
    expect(launcher(), 'launcher closed').toHaveStyle({ opacity: '1', pointerEvents: 'auto' });
    expect(panel(), 'panel closed').toHaveStyle({ pointerEvents: 'none' });
  });

  it('reduced motion: no slide transition and a steady attention edge', async () => {
    const mountOpen = () => {
      useStore.setState({ bridgeOpen: true });
      mountShell();
    };
    const alertingSection = async () => {
      await screen.findByTestId('bridge-approval-row');
      const section = screen.getByRole('button', { name: /^Approvals \(/ }).parentElement!;
      expect(section).toHaveAttribute('data-alerting', 'true');
      return section;
    };
    const keyframes = () => Array.from(document.querySelectorAll('style'))
      .filter(style => style.textContent?.includes('bridgeApprovalAttention'));

    // Premise: without the preference the Bridge slides and the alerting edge pulses.
    mountOpen();
    const pulsing = await alertingSection();
    expect(pulsing.style.animation).toContain('bridgeApprovalAttention');
    expect(keyframes()).toHaveLength(1);
    expect(panel().style.transition).toContain('transform');
    cleanup();
    resetShellState();

    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: query === '(prefers-reduced-motion: reduce)',
      media: query,
      addEventListener() {},
      removeEventListener() {},
      addListener() {},
      removeListener() {},
    }));
    mountOpen();
    const steady = await alertingSection();
    expect(panel().style.transition).toBe('none');
    expect(steady.style.animation).toBe('');
    expect(keyframes()).toHaveLength(0);
    // The state is still shown: a 2px edge at full colour.
    expect(steady.style.borderLeftWidth).toBe('2px');
    expect(steady.style.borderLeftStyle).toBe('solid');
    expect(steady.style.borderLeftColor).toBe('rgb(240, 176, 96)');
  });

  it('the #1373 source check still cancels a pending open when the Bridge closes', async () => {
    const user = userEvent.setup();
    useStore.setState({ notifications: [makeNotification()] });
    mountShell();
    await user.click(launcher());
    const card = await screen.findByRole('button', { name: 'Open room context: Crew session failed' });
    await user.click(card);
    // Premise: the open is pending on a read that never answers.
    expect(useStore.getState().notificationNavigation).not.toBeNull();
    expect(contextSignals).toHaveLength(1);
    expect(contextSignals[0].aborted).toBe(false);

    await user.click(screen.getByRole('button', { name: 'Close Bridge' }));
    expect(bridgeOpen()).toBe(false);
    await waitFor(() => expect(useStore.getState().notificationNavigation).toBeNull());
    // The card is now inside the closed Bridge's aria-hidden subtree, so only a hidden-aware query sees it.
    expect(screen.queryByRole('button', { name: 'Open room context: Crew session failed' })).toBeNull();
    const status = within(card.parentElement!).getByRole('status', { hidden: true });
    expect(status).toHaveTextContent('cancelled');
    expect(contextSignals[0].aborted).toBe(true);
  });

  it('the same cancellation from inert and aria-hidden alone', async () => {
    // pointer-events stays 'auto' throughout: only the two new attributes change. jsdom has no `inert`
    // property, so the observer's reaction here comes from its `aria-hidden` branch; its `inert` branch
    // is not exercised by this case.
    const Source = ({ open }: { open: boolean }) => (
      <div data-testid="bridge-source" {...closedSurfaceProps(open)} style={{ pointerEvents: 'auto' }}>
        <NotificationCard notification={makeNotification()} />
      </div>
    );
    const view = render(<Source open />);
    fireEvent.click(screen.getByRole('button', { name: 'Open room context: Crew session failed' }));
    expect(useStore.getState().notificationNavigation).not.toBeNull();

    view.rerender(<Source open={false} />);
    const source = screen.getByTestId('bridge-source');
    expect(source).toHaveAttribute('inert');
    expect(source).toHaveAttribute('aria-hidden', 'true');
    expect(source.style.pointerEvents).toBe('auto');
    await waitFor(() => expect(within(source).getByRole('status', { hidden: true })).toHaveTextContent('cancelled'));
    expect(useStore.getState().notificationNavigation).toBeNull();
  });
});
