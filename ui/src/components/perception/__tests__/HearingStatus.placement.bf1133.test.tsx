/** BF-1133 (#1990 UH-F5): the two placements of the hearing block. */
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { fixtures, installRoutes, uninstallRoutes, type InstalledRoutes } from '../../../__tests__/helpers/ad1378Routes';
import { startHearingLink } from '../../../audio/hearingLink';
import { useCameraStore } from '../../../store/useCameraStore';
import { resetHearingStoreForTests, useHearingStore } from '../../../store/useHearingStore';
import { useScreenStore } from '../../../store/useScreenStore';
import { useStore } from '../../../store/useStore';
import { getInsets } from '../../ui/indicatorInset';
import HearingStatus from '../HearingStatus';

vi.mock('../../../audio/hearingLink', () => ({ startHearingLink: vi.fn() }));

let routes: InstalledRoutes | undefined;

function reset(): void {
  resetHearingStoreForTests();
  useCameraStore.setState({ active: false, indicatorCorner: 'tr' });
  useScreenStore.setState({ active: false });
  useStore.setState({ connected: false, liveGeneration: null, liveSequence: 0, liveRepairEpoch: 0 });
  localStorage.clear();
}

/** Renders the block with one crew member and returns its region. */
async function renderBlock(element: React.ReactElement): Promise<HTMLElement> {
  routes = installRoutes({ 'GET /api/hearing/state': { body: fixtures.hearingState } });
  render(element);
  await waitFor(() => expect(useHearingStore.getState().status).toBe('ready'));
  return screen.getByRole('region', { name: 'Hearing' });
}

beforeEach(() => {
  reset();
  vi.mocked(startHearingLink).mockReset().mockReturnValue(vi.fn());
});

afterEach(() => {
  cleanup();
  const installed = routes;
  routes = undefined;
  reset();
  uninstallRoutes(installed);
});

describe('BF-1133 the placement of the hearing block', () => {
  it('P-1 in the flow placement it is a wrapping strip that covers nothing, also with a live camera', async () => {
    useCameraStore.setState({ active: true, indicatorCorner: 'tr' });
    const strip = await renderBlock(<HearingStatus placement="flow" />);
    const { position, zIndex, overflow, overflowX, overflowY, maxHeight, flexWrap } = strip.style;
    expect([position, zIndex, overflow, overflowX, overflowY, maxHeight]).toEqual(['', '', '', '', '', '']);
    expect(flexWrap).toBe('wrap');
    expect(strip).not.toHaveAttribute('data-corner');
    expect(getInsets().hearing ?? null).toBeNull();
  });

  it('P-2 by default it is fixed in the corner and publishes its rect', async () => {
    const block = await renderBlock(<HearingStatus />);
    expect(block.style.position).toBe('fixed');
    expect(block.style.top).toBe('44px');
    expect(block.style.zIndex).toBe('999');
    expect(block).toHaveAttribute('data-corner', 'tr');
    expect(getInsets().hearing ?? null).not.toBeNull();
  });
});
