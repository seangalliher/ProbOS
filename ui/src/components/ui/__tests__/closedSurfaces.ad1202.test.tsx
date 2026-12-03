/**
 * AD-1202 1a (section 4): the Ward Room and the Crew Personnel Console are mounted
 * for good (App renders both) and only their `open` flag changes, so closing has to
 * take them out of the Tab order and the accessibility tree as well as off the
 * screen. Each row mounts one surface in one display mode and walks it closed, open
 * and closed again through the store.
 *
 * The other half of the contract is that the new attributes moved no pixel:
 * `transform`, `visibility` and `pointerEvents` must read back what the container
 * style produced before 1a. The expected values below are those literals, read from
 * the container styles as they were before this change, not from the component. A
 * docked surface slides and sets no `visibility`; a floating or maximized one fades
 * and sets no `transform`. jsdom does not implement `inert`, so it is only an
 * attribute here; what a real browser does with it belongs to the AD-1202 browser
 * spec.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { act, render, screen, cleanup } from '@testing-library/react';

import { useStore } from '../../../store/useStore';
import { WardRoomPanel } from '../../wardroom/WardRoomPanel';
import CrewPersonnelConsole from '../../personnel/CrewPersonnelConsole';

type Mode = 'docked' | 'floating' | 'maximized';
interface Look { transform: string; visibility: string; pointerEvents: string }
type Looks = { open: Look; closed: Look };

const WINDOW: Looks = {
  open: { transform: '', visibility: 'visible', pointerEvents: 'auto' },
  closed: { transform: '', visibility: 'hidden', pointerEvents: 'none' },
};

const sidebar = (offscreen: string): Looks => ({
  open: { transform: 'translateX(0)', visibility: '', pointerEvents: 'auto' },
  closed: { transform: offscreen, visibility: '', pointerEvents: 'none' },
});

const SURFACES = {
  'Ward Room': {
    testId: 'wardroom-panel',
    element: <WardRoomPanel />,
    show: (open: boolean, mode: Mode) => useStore.setState({ wardRoomOpen: open, wardRoomDisplayMode: mode }),
  },
  Personnel: {
    testId: 'personnel-console',
    element: <CrewPersonnelConsole />,
    show: (open: boolean, mode: Mode) => useStore.setState({ personnelConsoleOpen: open, personnelDisplayMode: mode }),
  },
};

const ROWS: { surface: keyof typeof SURFACES; mode: Mode; looks: Looks }[] = [
  { surface: 'Ward Room', mode: 'docked', looks: sidebar('translateX(-100%)') },
  { surface: 'Ward Room', mode: 'floating', looks: WINDOW },
  { surface: 'Ward Room', mode: 'maximized', looks: WINDOW },
  { surface: 'Personnel', mode: 'docked', looks: sidebar('translateX(100%)') },
  { surface: 'Personnel', mode: 'floating', looks: WINDOW },
  { surface: 'Personnel', mode: 'maximized', looks: WINDOW },
];

const initial = useStore.getState();

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({ ok: true, json: async () => ({}) })));
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState({
    wardRoomOpen: initial.wardRoomOpen,
    wardRoomDisplayMode: initial.wardRoomDisplayMode,
    personnelConsoleOpen: initial.personnelConsoleOpen,
    personnelDisplayMode: initial.personnelDisplayMode,
  });
});

describe('closed surfaces (AD-1202 1a, section 4)', () => {
  it.each(ROWS)(
    '$surface, $mode: closed is inert and aria-hidden, open is neither, and the look is unchanged',
    async ({ surface, mode, looks }) => {
      const { testId, element, show } = SURFACES[surface];
      await act(async () => { show(false, mode); });
      render(element);

      const expectState = (open: boolean) => {
        // Closed does not unmount: the root has to be there to carry the attributes.
        const panel = screen.getByTestId(testId);
        expect(panel.getAttribute('data-mode')).toBe(mode);
        if (open) {
          expect(panel).not.toHaveAttribute('inert');
          expect(panel).not.toHaveAttribute('aria-hidden');
        } else {
          expect(panel).toHaveAttribute('inert', '');
          expect(panel).toHaveAttribute('aria-hidden', 'true');
        }
        expect({
          transform: panel.style.transform,
          visibility: panel.style.visibility,
          pointerEvents: panel.style.pointerEvents,
        }).toEqual(looks[open ? 'open' : 'closed']);
      };

      expectState(false);
      await act(async () => { show(true, mode); });
      expectState(true);
      await act(async () => { show(false, mode); });
      expectState(false);
    },
  );
});
