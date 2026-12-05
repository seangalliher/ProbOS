/**
 * AD-1308 S3a 6.9: one Escape, one layer, across the band and Ship's Records (S3a-D2; 2b section 8, the Records half). The real
 * ShipNav and the real KnowledgeBrowserPanel at 390 px, where the band folds everything but Conversations under Navigate. The
 * graph view is mocked as Ad562KnowledgeBrowserPanel.test.tsx mocks it, and fetch answers an empty record list. The store,
 * innerWidth and localStorage are put back after each case.
 */
import { act, cleanup, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../../knowledge/RecordsGraphView', () => ({
  default: () => <div data-testid="mock-records-graph-view" />,
}));
vi.mock('../../CommercialOverlayBadge', () => ({ default: () => null }));

import { useSettingsStore } from '../../../store/useSettingsStore';
import { useStore } from '../../../store/useStore';
import KnowledgeBrowserPanel from '../../KnowledgeBrowserPanel';
import { ShipNav } from '../ShipNav';

const initialViewport = window.innerWidth;

const setWidth = (width: number): void => {
  Object.defineProperty(window, 'innerWidth', { configurable: true, value: width });
};

/** Ship's Records open and the band at 390: Records took focus when it mounted open. */
function mountAt390(): { band: HTMLElement; toggle: HTMLElement; records: HTMLElement } {
  setWidth(390);
  useStore.setState({ knowledgeBrowserOpen: true });
  render(<><ShipNav /><KnowledgeBrowserPanel /></>);
  act(() => { window.dispatchEvent(new Event('resize')); });
  const band = screen.getByRole('navigation', { name: 'Ship navigation' });
  return {
    band,
    toggle: within(band).getByRole('button', { name: 'Navigate' }),
    records: screen.getByTestId('knowledge-browser-panel'),
  };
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
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  useSettingsStore.setState(useSettingsStore.getInitialState(), true);
  setWidth(initialViewport);
  localStorage.clear();
  for (const [key, value] of storageBefore) localStorage.setItem(key, value);
});

describe("one Escape, one layer: the band and Ship's Records (AD-1308 S3a)", () => {
  it("with Ship's Records open, Escape in the open Navigate list closes only the list", async () => {
    const user = userEvent.setup();
    const { toggle, records } = mountAt390();
    // Premise: Records is open and holds the focus the band then takes.
    expect(records).toHaveFocus();

    // Focus on Navigate with its list open: Escape closes the list and nothing else.
    await user.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    expect(toggle).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByRole('list')).toBeNull();
    expect(toggle).toHaveFocus();
    expect(useStore.getState().knowledgeBrowserOpen).toBe(true);
    expect(screen.getByTestId('knowledge-browser-panel')).toBe(records);

    // Focus on an item of the open list: the same.
    await user.click(toggle);
    within(screen.getByRole('list')).getByRole('button', { name: 'Work' }).focus();
    await user.keyboard('{Escape}');
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByRole('list')).toBeNull();
    expect(toggle).toHaveFocus();
    expect(useStore.getState().knowledgeBrowserOpen).toBe(true);
    expect(screen.getByTestId('knowledge-browser-panel')).toBe(records);
  });

  it("Escape inside Ship's Records closes it and leaves the band as it was", async () => {
    const user = userEvent.setup();

    // The list closed: the band's markup is what it was, and focus lands on Navigate, which stands for the folded Knowledge item.
    const closedList = mountAt390();
    const before = closedList.band.outerHTML;
    expect(closedList.records).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(useStore.getState().knowledgeBrowserOpen).toBe(false);
    expect(screen.queryByTestId('knowledge-browser-panel')).toBeNull();
    expect(closedList.band.outerHTML).toBe(before);
    expect(closedList.toggle).toHaveAttribute('aria-expanded', 'false');
    expect(closedList.toggle).toHaveFocus();
    cleanup();
    useStore.setState({ knowledgeBrowserOpen: false });

    // The list open: the Escape inside Records does not reach it.
    const openList = mountAt390();
    await user.click(openList.toggle);
    expect(openList.toggle).toHaveAttribute('aria-expanded', 'true');
    act(() => { openList.records.focus(); });
    expect(openList.records).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(useStore.getState().knowledgeBrowserOpen).toBe(false);
    expect(screen.queryByTestId('knowledge-browser-panel')).toBeNull();
    expect(openList.toggle).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByRole('list')).toBeInTheDocument();
  });
});
