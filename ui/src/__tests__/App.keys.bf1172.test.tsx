/** BF-1172 (#2034 F453): a printable key does not start the command line behind a modal dialog. App, its key handler, the
 * command line, the Approvals dialog and the stores are real. Every request is answered with a 503, and one that is not in
 * READS fails the case. What the Captain sees is measured in a browser: section 12 of the contract
 * `prompts/bf-1172-a-printable-key-does-not-start-the-command-line-behind-a-modal-dialog.md`.
 * BF-1185 (#2034 F461, F462) adds the L cases: a key that belongs to another element, and a letter typed beside the open line. */
import type { ReactNode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import App from '../App';
import { BrowserStreamPanel } from '../components/browser/BrowserStreamPanel';
import { useSettingsStore } from '../store/useSettingsStore';
import { useStore } from '../store/useStore';

vi.mock('../hooks/useWebSocket', () => ({ useWebSocket: () => {} }));
vi.mock('../components/CognitiveCanvas', () => ({ CognitiveCanvas: () => null }));
vi.mock('../components/GlassLayer', () => ({ GlassLayer: () => null }));
vi.mock('../components/BridgePanel', () => ({ BridgePanel: () => null }));
vi.mock('../components/WelcomeOverlay', () => ({ WelcomeOverlay: () => null }));
vi.mock('../components/perception/VisionBudgetBadge', () => ({ VisionBudgetBadge: () => null }));
vi.mock('../audio/voiceActivity', () => ({ startVoiceActivity: vi.fn(), stopVoiceActivity: vi.fn() }));

/** The command line's field. It is in the document only while the line is open. */
const commandLine = (): HTMLElement | null => screen.queryByPlaceholderText('Ask ProbOS...');
const modal = (): Element | null => document.querySelector('[aria-modal="true"]');
const closeButton = (): HTMLElement => screen.getByRole('button', { name: 'Close Approvals' });

async function mount(beside?: ReactNode): Promise<void> {
  await act(async () => { render(<><App /><button type="button">Behind</button>{beside}</>); });
  expect(commandLine(), 'premise: the command line is closed').toBeNull();
}

async function openApprovals(): Promise<void> {
  await act(async () => { useStore.setState({ approvalsCenterOpen: true }); });
  const dialog = screen.getByTestId('approvals-center-panel');
  expect(modal(), 'premise: the dialog is modal').toBe(dialog);
  expect(dialog, 'premise: the dialog took the focus').toHaveFocus();
}

/** Puts the focus on an element, or on the page itself when that element is the body. */
function focusOn(target: HTMLElement): void {
  act(() => {
    if (target === document.body) (document.activeElement as HTMLElement | null)?.blur();
    else target.focus();
  });
  expect(document.activeElement, 'premise: the focus is where the case needs it').toBe(target);
}

function expectNothingOpened(): void {
  expect(commandLine()).toBeNull();
  expect(useStore.getState().pendingChar).toBe('');
}

/** The reads that the App makes in these cases. */
const READS = new Set([
  'GET /api/config',
  'GET /api/config/avatars-enabled',
  'GET /api/hearing/state',
  'GET /api/system/extensions',
  'GET /api/capability-requests/actionable',
  'GET /api/skill-requests?status=pending',
]);
let unexpected: string[] = [];

/** Answers every request with a 503 and notes one that is not in READS. Throwing would not fail the case: the App's reads catch it. */
async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const key = `${init?.method ?? 'GET'} ${String(input)}`;
  if (!READS.has(key)) unexpected.push(key);
  return new Response('{}', { status: 503 });
}

beforeEach(() => {
  unexpected = [];
  localStorage.clear();
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  useStore.setState({ ...useStore.getInitialState(), voiceEnabled: false, wakeWordEnabled: false, bridgeOpen: false }, true);
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async () => {
  cleanup();
  // The command line's focus (50 ms), thread scroll (100 ms) and picker close (150 ms) timers survive its unmount.
  await act(async () => { await new Promise<void>((resolve) => { setTimeout(resolve, 200); }); });
  useStore.getState().cancelPendingApprovals();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  localStorage.clear();
  expect(unexpected).toEqual([]);
});

describe('BF-1172: a printable key and a modal dialog', () => {
  it.each([
    { name: 'the page', target: () => document.body },
    { name: 'the dialog', target: () => screen.getByTestId('approvals-center-panel') },
    { name: 'a button in the dialog', target: closeButton },
    { name: 'a button behind the dialog', target: () => screen.getByRole('button', { name: 'Behind' }) },
  ])('K-1 [$name] a letter opens no command line behind the Approvals dialog', async ({ target }) => {
    const user = userEvent.setup();
    await mount();
    await openApprovals();
    const element = target();
    focusOn(element);
    await user.keyboard('x');
    expectNothingOpened();
    expect(document.activeElement).toBe(element);
  });

  it('K-2 the same holds for any modal dialog', async () => {
    const user = userEvent.setup();
    await mount(<div role="dialog" aria-modal="true" aria-label="Another dialog" />);
    expect(modal(), 'premise: a modal dialog is there').not.toBeNull();
    focusOn(document.body);
    await user.keyboard('x');
    expectNothingOpened();
  });

  it('K-3 after the dialog is closed a letter opens the command line again', async () => {
    const user = userEvent.setup();
    await mount();
    await openApprovals();
    await user.click(closeButton());
    expect(modal(), 'premise: the dialog is gone').toBeNull();
    focusOn(document.body);
    await user.keyboard('x');
    expect(commandLine()).toHaveValue('x');
    await waitFor(() => expect(commandLine()).toHaveFocus());
  });

  it('K-4 beside a dialog that is not modal a letter opens the command line', async () => {
    const user = userEvent.setup();
    await mount(<div role="dialog" aria-label="Side window"><button type="button">Inside</button></div>);
    expect(modal(), 'premise: no modal dialog is there').toBeNull();
    focusOn(screen.getByRole('button', { name: 'Inside' }));
    await user.keyboard('x');
    expect(commandLine()).toHaveValue('x');
  });

  it('K-5 a letter pressed in the dialog does not open the command line later', async () => {
    const user = userEvent.setup();
    await mount();
    await user.keyboard('a');
    expect(commandLine(), 'premise: the command line is open').toHaveValue('a');
    await waitFor(() => expect(commandLine()).toHaveFocus());
    await openApprovals();
    focusOn(closeButton());
    await user.keyboard('x');
    await user.keyboard('{Escape}');
    expect(modal(), 'premise: Escape closed the dialog').toBeNull();
    expect(commandLine(), 'premise: the focus is back in the command line').toHaveFocus();
    await user.keyboard('{Escape}');
    expectNothingOpened();
  });
});

describe('BF-1185: a key that belongs to another element, and a letter typed beside the open line', () => {
  it.each([
    { name: 'a select', field: <select aria-label="Own keys"><option>One</option></select> },
    // The shape of the code editor's focused element (monaco-editor 0.58.0, where the browser has EditContext).
    { name: 'a text box that is a div', field: <div role="textbox" aria-label="Own keys" tabIndex={0} /> },
  ])('L-1 [$name] a letter typed there opens no command line', async ({ field }) => {
    const user = userEvent.setup();
    await mount(field);
    const target = screen.getByLabelText('Own keys');
    focusOn(target);
    await user.keyboard('x');
    expectNothingOpened();
    expect(document.activeElement).toBe(target);
  });

  it('L-2 a letter typed in the driven browser is forwarded once and opens no command line', async () => {
    const user = userEvent.setup();
    const forward = vi.fn();
    await mount(<BrowserStreamPanel sessionId="s1" streamingUrl="/s" driveEnabled onForwardInput={forward} />);
    const stream = screen.getByTestId('browser-stream-panel-img');
    focusOn(stream);
    await user.keyboard('x');
    expect(forward).toHaveBeenCalledExactlyOnceWith({ kind: 'type', text: 'x' });
    expectNothingOpened();
    expect(document.activeElement).toBe(stream);
  });

  it('L-3 a space that an element uses and cancels opens no command line', async () => {
    const user = userEvent.setup();
    const used = vi.fn();
    await mount(
      <div role="button" aria-label="Card" tabIndex={0} onKeyDown={(e) => { if (e.key === ' ') { e.preventDefault(); used(); } }} />,
    );
    focusOn(screen.getByRole('button', { name: 'Card' }));
    await user.keyboard(' ');
    expect(used, 'premise: the element used the key').toHaveBeenCalledTimes(1);
    expectNothingOpened();
  });

  it('L-4 a letter typed beside the open command line does not open it again after it closes', async () => {
    const user = userEvent.setup();
    await mount();
    await user.keyboard('a');
    await waitFor(() => expect(commandLine()).toHaveFocus());
    focusOn(screen.getByRole('button', { name: 'Behind' }));
    await user.keyboard('x');
    const line = screen.getByPlaceholderText('Ask ProbOS...');
    expect(line, 'premise: the command line is still open, without the letter').toHaveValue('a');
    focusOn(line);
    await user.keyboard('{Escape}');
    expectNothingOpened();
  });
});
