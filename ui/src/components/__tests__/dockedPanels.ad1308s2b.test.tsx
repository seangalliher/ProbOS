/* AD-1308 S2b M2 (6.8): docked side panels start below the top band (S2b-D9). */
import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { useStore } from '../../store/useStore';
import CrewPersonnelConsole from '../personnel/CrewPersonnelConsole';
import { TOP_BAND_BOTTOM } from '../shell/topBand';
import { WardRoomPanel } from '../wardroom/WardRoomPanel';

let savedStorage: Array<[string, string]> = [];

beforeEach(() => {
  savedStorage = Object.keys(localStorage).map((key) => [key, localStorage.getItem(key) ?? ''] as [string, string]);
  localStorage.clear();
  useStore.setState({
    wardRoomOpen: true,
    wardRoomChannels: [],
    wardRoomDmChannels: [],
    wardRoomThreads: [],
    wardRoomActiveThread: null,
    wardRoomActiveChannel: null,
    wardRoomView: 'channels',
    wardRoomWindowRect: { x: 80, y: 80, w: 720, h: 640 },
    personnelConsoleOpen: true,
    personnelWindowRect: { x: 120, y: 80, w: 880, h: 660 },
  });
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({ ok: true, json: async () => ({ crew: [], count: 0 }) }) as any));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
  for (const [key, value] of savedStorage) localStorage.setItem(key, value);
});

describe('docked panels clear the band (S2b-D9)', () => {
  it('6.8-1 the docked Ward Room\'s top is 40px; floating stays 80px', () => {
    expect(TOP_BAND_BOTTOM).toBe(40);
    useStore.setState({ wardRoomDisplayMode: 'docked' });
    const docked = render(<WardRoomPanel />);
    const dockedPanel = screen.getByTestId('wardroom-panel');
    expect(dockedPanel.getAttribute('data-mode')).toBe('docked');
    expect(dockedPanel.style.top).toBe('40px');
    docked.unmount();

    useStore.setState({ wardRoomDisplayMode: 'floating' });
    render(<WardRoomPanel />);
    const floatingPanel = screen.getByTestId('wardroom-panel');
    expect(floatingPanel.getAttribute('data-mode')).toBe('floating');
    expect(floatingPanel.style.top).toBe('80px');
  });

  it('6.8-2 the docked Personnel console\'s top is 40px', () => {
    useStore.setState({ personnelDisplayMode: 'docked' });
    render(<CrewPersonnelConsole />);
    const panel = screen.getByTestId('personnel-console');
    expect(panel.getAttribute('data-mode')).toBe('docked');
    expect(panel.style.top).toBe('40px');
  });
});
