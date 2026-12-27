/** BF-1144 (#2034): he can leave a Ward Room thread in every layout, and the DM Log tab shows the log. The real panel, its
 *  parts and the real store; the network is the only double. */
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { useStore } from '../../../store/useStore';
import { WardRoomPanel } from '../WardRoomPanel';
import {
  A, B, LOG_WORDS, WardRoomNetwork, composer, flush, openThread, resetWardRoom, seedWardRoom, typeInto,
} from './wardRoomNetwork';

const back = (): HTMLElement | null => screen.queryByRole('button', { name: 'Back to the thread list' });

let net: WardRoomNetwork;

beforeEach(() => { net = new WardRoomNetwork(); });
afterEach(() => { cleanup(); resetWardRoom(); expect(net.unexpected).toEqual([]); });

describe('BF-1144 the way out of a thread', () => {
  it('L-1 a DM thread in the default floating window has Back, and Escape still works after it', async () => {
    const user = userEvent.setup();
    seedWardRoom('dm-detail', 'floating');
    render(<WardRoomPanel />);
    await openThread(A);
    expect(composer()).not.toBeNull();
    expect(screen.queryByTestId('wardroom-three-pane')).toBeNull();

    await user.click(screen.getByRole('button', { name: 'Back to the thread list' }));

    expect(useStore.getState().wardRoomActiveThread).toBeNull();
    expect(screen.queryByText(`Thread ${B}`)).not.toBeNull();
    expect(back()).toBeNull();
    expect(screen.getByTestId('wardroom-panel')).toHaveFocus();
    await user.keyboard('{Escape}');
    expect(useStore.getState().wardRoomOpen).toBe(false);
  });

  it('L-2 the docked Back is a button with a name, and it closes the thread', async () => {
    seedWardRoom('channels', 'docked');
    render(<WardRoomPanel />);
    await openThread(A);
    expect(useStore.getState().wardRoomActiveThread).toBe(A);

    fireEvent.click(screen.getByRole('button', { name: 'Back to the thread list' }));

    expect(useStore.getState().wardRoomActiveThread).toBeNull();
    expect(screen.queryByText(`Thread ${B}`)).not.toBeNull();
  });

  it('L-3 the three panes show the list beside the thread, so they have no Back', async () => {
    seedWardRoom('channels', 'floating');
    render(<WardRoomPanel />);
    await openThread(A);

    expect(composer()).not.toBeNull();
    expect(screen.queryByTestId('wardroom-three-pane')).not.toBeNull();
    expect(back()).toBeNull();
  });

  it('L-4 the DM Log tab shows the log over an open thread, and the thread keeps its draft', async () => {
    seedWardRoom('channels', 'floating');
    render(<WardRoomPanel />);
    await openThread(A);
    typeInto(composer(), 'Half a thought');

    fireEvent.click(screen.getByText('DM Log'));
    await flush();

    expect(composer()).toBeNull();
    expect(screen.queryByText(LOG_WORDS)).not.toBeNull();

    fireEvent.click(screen.getByText('Channels', { selector: 'span' }));
    await openThread(A);
    expect(composer()?.value).toBe('Half a thought');
  });
});
