/**
 * AD-1308 S3a 6.6: Ship's Records on the one lifecycle (S3a-D1, S3a-D2). The real KnowledgeBrowserPanel and the real store; the
 * graph view (react-force-graph-3d) is mocked as Ad562KnowledgeBrowserPanel.test.tsx mocks it, and fetch answers an empty record
 * list. The opener and the cases' bystanders live OUTSIDE React, so a case can remove the opener while Records is open; case 5
 * renders the real ShipNav for the band item it returns to. The store, innerWidth and localStorage are put back after each case.
 */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../components/knowledge/RecordsGraphView', () => ({
  default: () => <div data-testid="mock-records-graph-view" />,
}));
vi.mock('../components/CommercialOverlayBadge', () => ({ default: () => null }));

import KnowledgeBrowserPanel from '../components/KnowledgeBrowserPanel';
import { ShipNav } from '../components/shell/ShipNav';
import { useSettingsStore } from '../store/useSettingsStore';
import { useStore } from '../store/useStore';

const initialViewport = window.innerWidth;
const outsideReact: HTMLElement[] = [];

const openRecords = (): void => { act(() => { useStore.setState({ knowledgeBrowserOpen: true }); }); };
const setWidth = (width: number): void => {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width });
};

function addButton(label: string): HTMLButtonElement {
  const button = document.createElement('button');
  button.textContent = label;
  document.body.appendChild(button);
  outsideReact.push(button);
  return button;
}

function snapshotStorage(): Array<[string, string]> {
  const entries: Array<[string, string]> = [];
  for (let i = 0; i < localStorage.length; i += 1) {
    const key = localStorage.key(i);
    if (key !== null) entries.push([key, localStorage.getItem(key) ?? '']);
  }
  return entries;
}

let storageBefore: Array<[string, string]> = [];

beforeEach(() => {
  storageBefore = snapshotStorage();
  localStorage.clear();
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response(JSON.stringify({ documents: [] }), {
    status: 200, headers: { 'Content-Type': 'application/json' },
  }))));
  useStore.setState({ knowledgeBrowserOpen: false });
});

afterEach(() => {
  cleanup();
  outsideReact.splice(0).forEach((element) => element.remove());
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  setWidth(initialViewport);
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

describe("Ship's Records on the one lifecycle (AD-1308 S3a)", () => {
  it("opening Ship's Records moves focus to its root", () => {
    render(<KnowledgeBrowserPanel />);
    expect(screen.queryByTestId('knowledge-browser-panel')).toBeNull();

    openRecords();

    const root = screen.getByTestId('knowledge-browser-panel');
    expect(root).toHaveAttribute('tabindex', '-1');
    expect(root).toHaveFocus();
  });

  it('Escape inside closes it', () => {
    render(<KnowledgeBrowserPanel />);
    openRecords();
    const root = screen.getByTestId('knowledge-browser-panel');
    expect(root).toHaveFocus();

    // The root's handler takes the Escape (fireEvent returns false when a handler called preventDefault) and closes Records.
    expect(fireEvent.keyDown(root, { key: 'Escape' })).toBe(false);
    expect(useStore.getState().knowledgeBrowserOpen).toBe(false);
    expect(screen.queryByTestId('knowledge-browser-panel')).toBeNull();

    // From a control inside it, not only from the root.
    openRecords();
    expect(fireEvent.keyDown(screen.getByTestId('knowledge-tab-list'), { key: 'Escape' })).toBe(false);
    expect(useStore.getState().knowledgeBrowserOpen).toBe(false);
    expect(screen.queryByTestId('knowledge-browser-panel')).toBeNull();
  });

  it('an Escape dispatched on window no longer closes it', () => {
    render(<KnowledgeBrowserPanel />);
    openRecords();
    // Premise: the lifecycle is engaged, so the only thing that could close Records here is a listener outside its root.
    expect(screen.getByTestId('knowledge-browser-panel')).toHaveFocus();

    fireEvent.keyDown(window, { key: 'Escape' });
    fireEvent.keyDown(document, { key: 'Escape' });
    fireEvent.keyDown(document.body, { key: 'Escape' });

    expect(useStore.getState().knowledgeBrowserOpen).toBe(true);
    expect(screen.getByTestId('knowledge-browser-panel')).toBeInTheDocument();
  });

  it('an Escape already prevented inside does not close it', () => {
    render(<KnowledgeBrowserPanel />);
    openRecords();
    const inside = screen.getByTestId('knowledge-refresh');

    // An Escape an inner layer took: a native listener on the target runs before React's listener on the root.
    const taken = (event: Event): void => event.preventDefault();
    inside.addEventListener('keydown', taken);
    expect(fireEvent.keyDown(inside, { key: 'Escape' })).toBe(false);
    inside.removeEventListener('keydown', taken);

    expect(useStore.getState().knowledgeBrowserOpen).toBe(true);
    expect(screen.getByTestId('knowledge-browser-panel')).toBeInTheDocument();
  });

  it('with its opener gone, focus goes to hxi-nav-knowledge at 1440 and hxi-nav-more at 390', async () => {
    const user = userEvent.setup();
    for (const [width, anchor] of [[1440, 'hxi-nav-knowledge'], [390, 'hxi-nav-more']] as const) {
      setWidth(width);
      useStore.setState({ knowledgeBrowserOpen: false });
      render(<><ShipNav /><KnowledgeBrowserPanel /></>);
      act(() => { window.dispatchEvent(new Event('resize')); });
      const opener = addButton('opener');
      opener.focus();
      openRecords();
      expect(screen.getByTestId('knowledge-browser-panel')).toHaveFocus();
      opener.remove();

      await user.keyboard('{Escape}');

      expect(useStore.getState().knowledgeBrowserOpen).toBe(false);
      const target = document.getElementById(anchor);
      expect(target).not.toBeNull();
      expect(target).toHaveFocus();
      cleanup();
    }
  });

  it("6.12-4 the Ship's Records root draws no browser focus ring (outline none)", () => {
    render(<KnowledgeBrowserPanel />);
    openRecords();

    const root = screen.getByTestId('knowledge-browser-panel');
    // Premise: the root is the element the lifecycle focused, so the pin sits on the box that would draw the ring.
    expect(root).toHaveFocus();
    expect(root.style.outline).toBe('none');
  });
});
