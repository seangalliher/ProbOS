/* BF-1119 (#2034 F105): Start sends one create request at a time, and a creation that hands back no thread says why.
 * The modal, threadApi and store are real; `fetch` is stubbed and the destination presenter is a recorder, so a success
 * ends at the request to present the room. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';

import type { DestinationPresenter } from '../../../navigation/destinations';
import { DestinationPresenterContext } from '../../../navigation/presenterContext';
import type { Agent } from '../../../store/types';
import { useStore } from '../../../store/useStore';
import { NewChatModal } from '../NewChatModal';

const THREAD = { id: 'new-1', title: 'Bones, Scott', participants: ['mccoy', 'scotty'], created_at: 0, last_active_at: 0 };
const REFUSED = 'The vessel refused to create the group (503).';

const create = vi.fn<() => Promise<Response>>();
const present = vi.fn<DestinationPresenter>(() => 'opened');
const onClose = vi.fn();

function mkAgent(id: string, callsign: string): Agent {
  return {
    id, agentType: 'crew', callsign, displayName: '', pool: 'bridge', state: 'active',
    confidence: 1, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
}

const refusal = () => Response.json({ detail: 'Chat thread store not available' }, { status: 503 });
const statusText = () => screen.getByTestId('new-chat-status').textContent;

/** The modal with both crew members picked; returns its Start button. */
function pickTwo(): HTMLElement {
  render(
    <DestinationPresenterContext.Provider value={present}>
      <NewChatModal onClose={onClose} />
    </DestinationPresenterContext.Provider>,
  );
  fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Bones (mccoy)
  fireEvent.click(screen.getAllByTestId('add-participant-row')[0]); // Scott (scotty)
  return screen.getByTestId('new-chat-start');
}

/** The next create request stays unanswered until the returned function is called. */
function holdNextCreate(): (answer: Response) => void {
  let release!: (answer: Response) => void;
  create.mockReturnValueOnce(new Promise<Response>((resolve) => { release = resolve; }));
  return release;
}

beforeEach(() => {
  create.mockReset();
  present.mockClear();
  onClose.mockClear();
  vi.stubGlobal('fetch', vi.fn(async (url: RequestInfo | URL, init?: RequestInit) => (
    String(url) === '/api/threads' && init?.method === 'POST' ? create() : Response.json({})
  )));
  useStore.setState({
    agents: new Map([['mccoy', mkAgent('mccoy', 'Bones')], ['scotty', mkAgent('scotty', 'Scott')]]),
    chatThreads: new Map(),
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
});

describe('New Chat group creation (BF-1119, #2034 F105)', () => {
  it.each([
    ['a refusal', refusal, REFUSED],
    ['no answer', () => { throw new TypeError('Failed to fetch'); },
      'Creating the group got no answer from the vessel. The group may still have been created.'],
    ['a body that is not JSON', () => new Response('<html></html>', { status: 200 }),
      "The vessel's answer about the new group could not be read. The group may have been created."],
    ['a body with no thread id', () => Response.json({}),
      "The vessel's answer about the new group could not be read. The group may have been created."],
  ] as Array<[string, () => Response, string]>)('G-N1 a failed creation says why and keeps the selection: %s', async (_name, answer, text) => {
    create.mockImplementation(async () => answer());
    const start = pickTwo();

    fireEvent.click(start);
    expect(create).toHaveBeenCalledTimes(1);

    await waitFor(() => expect(statusText()).toBe(text));
    expect(screen.getByTestId('new-chat-selected-mccoy')).toBeInTheDocument();
    expect(screen.getByTestId('new-chat-selected-scotty')).toBeInTheDocument();
    expect(start).toBeEnabled();
    expect(start).not.toHaveAttribute('aria-busy');
    expect(present).not.toHaveBeenCalled();
    expect(onClose).not.toHaveBeenCalled();
  });

  it('G-P1 while a creation runs, a second press sends nothing and the selection cannot change; the answer requests one room presentation', async () => {
    const release = holdNextCreate();
    const start = pickTwo();
    const picker = screen.getByTestId('add-participant-popover');
    const chip = screen.getByTestId('new-chat-selected-mccoy');
    expect(picker.closest('[inert]')).toBeNull();
    expect(chip.closest('[inert]')).toBeNull();
    try {
      fireEvent.click(start);
      expect(create).toHaveBeenCalledTimes(1);
      expect(start).toHaveAttribute('aria-busy', 'true');
      expect(start.textContent).toBe('Creating…');
      expect(picker.closest('[inert]')).not.toBeNull();
      expect(chip.closest('[inert]')).not.toBeNull();

      fireEvent.click(start);
      expect(create).toHaveBeenCalledTimes(1);
    } finally {
      release(Response.json(THREAD));
    }
    await waitFor(() => expect(present).toHaveBeenCalledTimes(1));
    expect(present).toHaveBeenCalledWith({ kind: 'room', hostId: 'mccoy', threadId: 'new-1' });
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(create).toHaveBeenCalledTimes(1);
  });

  it('G-P2 pressing Start again after a failure clears the text and sends one new request', async () => {
    create.mockImplementationOnce(async () => refusal());
    const start = pickTwo();
    fireEvent.click(start);
    expect(create).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(statusText()).toBe(REFUSED));

    const release = holdNextCreate();
    try {
      fireEvent.click(start);
      expect(create).toHaveBeenCalledTimes(2);
      expect(statusText()).toBe('');
    } finally {
      release(Response.json(THREAD));
    }
    await waitFor(() => expect(present).toHaveBeenCalledTimes(1));
  });
});
