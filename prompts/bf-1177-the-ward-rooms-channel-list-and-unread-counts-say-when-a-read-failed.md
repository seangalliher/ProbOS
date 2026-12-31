# BF-1177 -- the Ward Room's channel list and unread counts say when a read failed

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-30
**Revised by:** the HXI orchestrator, 2026-12-30, after round 1 of the contract review (thirteen findings) and round 2, the review of the delta (four wording findings), and `claude-architect` (Claude Code, Opus 5.6) after the review of the built code (one P2: a failure over channels that an older read had brought).

**Status:** revision 1c, after the review of the built code
**Issue:** #2034 (F425). It stays open.
**Depends on:** BF-1151 (merged): its read states, `ReadOrder` and `ListReadLine`. BF-1176 and BF-1178 may merge before or after it: no code file is shared.
**Tests:** 23 new runs in 1 new file. One shared test helper gets a route and an export. No existing case changes and none is retired.
**Tree of every anchor:** `4427cee04b6d810de5d7c148698275471b7bc91f`, `HEAD:ui` = `a7156692f76f727d90be434b75484062dc2e5a63`. Line numbers are those of this tree. The orchestrator re-anchors on the merged tree.

## 0. Scope

In the Ward Room, a channel list or a set of unread counts that could not be read says so and can be read again. UI only.

**Short names:** **ST** `ui/src/store/useStore.ts`; **RL** `ui/src/store/wardRoomLists.ts`; **WL** `ui/src/components/wardroom/WardRoomChannelList.tsx`; **LL** `ui/src/components/ui/ListReadLine.tsx` (not changed); **NW** `ui/src/components/wardroom/__tests__/wardRoomNetwork.ts`; **WP** `ui/src/__tests__/WardRoomPanel.test.tsx` (not changed); **TA** `ui/src/components/wardroom/__tests__/WardRoomChannels.readFailed.bf1177.test.tsx` (new).

## 1. Problem

| Premise | Evidence |
|---|---|
| Opening the Ward Room reads the channels only when the page holds none, and swallows an error answer and a rejection | ST:2667-2680 |
| The counts are read after that, after each snapshot that carries channels, and 300 ms after a Ward Room event. Every failure is swallowed | ST:2688, 3541, 1190, 2753-2761 |
| The page then shows the heading "Channels" with nothing below it, or channels without counts | WL:40-77 |
| Neither read has a time limit, and neither has an order. An older answer overwrites a newer one | the two `fetch` calls |
| The vessel's snapshot also sets the channel list | ST:3539-3542 |
| No entry is checked. A channel with an empty id, once chosen, leaves an idle thread list without a request, a line or Retry | ST:2676-2677, 3540, 2737; WL:50 |

**What the routes answer** (`src/probos/routers/wardroom.py:247-252, 415-420`): `{ channels }` and `{ unread }`. While the Ward Room is not running, both answer 200 with nothing in them. The page cannot tell that from a good empty answer (section 9).

**Reach.** Ordinary: he opens the Ward Room before a snapshot has arrived while the vessel is down or fails; or the counts fail at any time. An entry without an id is injected-only.

## 2. Solution

Each of the two reads gets a read state of BF-1151's model beside its list, and WL draws it with LL.

### Rules

1. **A good read.** For the channels: a 2xx answer whose body has an array `channels`. For the counts: one whose body has an `unread` that is an object (a list passes too: see Limits) and holds only numbers. A body that carries an accepted availability envelope is not a good read, as in BF-1151's rule 1: after a 401, 403, 404 or 410, which come first, it is checked before the other statuses and the list's shape (`ui/src/utils/resourceState.ts:62-79`); neither route sends one today. Any other outcome is a failure, with the words and the 15 s limit of BF-1151's rule 1.
2. **The channel line** stands under the heading "Channels", with the label `Channels`. Its Retry repeats the opening: it reads the channels, chooses the first one if none is chosen, and reads the counts.
3. **The counts line** stands below it, with the label `Unread counts`, and only while at least one channel is shown. Its Retry reads the counts alone.
4. **While a read runs.** Before the first read has ended the line says `Loading.` An ordinary refresh shows nothing. A failure stays until a read ends.
5. **Counts that were read before stay** after a failed read, and the line marks them as old. After a first failure no channel has a count.
6. **Which answer counts.** `ReadOrder` decides for each list, as in BF-1151. A snapshot that carries a channels array counts as a newer channel list than every read that still runs; a snapshot without the array changes nothing here. For the channels there is one more condition: a failed read is kept only while the store holds no channel. Two openings can overlap, and the older read can bring the channels before the newer one fails; Retry reads the channels only while there are none, so a line over them could not be retried.
7. **Ids.** An entry without a non-empty string `id`, or without a string `name` (the list sorts by it), is left out and a console warning says how many. This holds for the answer and for the snapshot. The other channels stay usable.

### What the Captain sees

| Order | On screen |
|---|---|
| he opens the Ward Room and the channel read fails | "Channels: Unavailable. Retry the request." or "Channels: Request failed. Retry the request.", with Retry |
| he presses Retry and it is good | the channels, the first one chosen, its threads, the counts |
| a snapshot with channels arrives after the failure | the channels, no channel line |
| the channels are there and the counts fail | the channels without counts, or with the last good ones marked as old, and "Unread counts: ..." with Retry |

### Limits

- The channel list has no words for an empty list, before and after this change. A good empty list, or one whose entries were all left out, shows only the heading.
- After a snapshot that follows a failure no channel is chosen for him, unless an opening is still waiting for its answer. That opening goes on when its read ends: its late answer is dropped, and it then selects as it always does, the channel it was asked for or, if none is chosen, the first of the store's list, which is the snapshot's (C-5; on the base it kept its own empty list and chose none). Otherwise he clicks one.
- After a good Retry of the channels the counts line can show its earlier failure until the counts' own read ends.
- While no channel is shown, a failed read of the counts is not mentioned. Should the last channel go while Retry of the counts has the focus, the focus falls to the page (injected-only: it needs a snapshot without a channel to show).
- **The channel rail can go while a Retry has the focus,** by a change of the view or of the layout. The DM Log tab, a thread in a window narrower than 680 px, and the dock, undock, maximize and restore controls (`WardRoomPanel.tsx:344, 356, 377-390, 429-456`) are `span` and `div` elements that take no focus, so the click that uses one moves the focus to the panel (`tabIndex={-1}`, `:299-300`) before the rail goes, and no Retry has it then. Dragging the window's resize handle across 680 px is the exception: its mousedown is cancelled (`:178-182`), so the focus stays on Retry, and when the width passes the threshold (`:212-221`) the rail is drawn in another place and the focus falls to the page, as for any control that a layout change drops while it has the focus. No hand-over was built for it.
- Only the id and the name of a channel are checked. A channel whose `department` is not text can still stop the list from drawing, where its colour is looked up (`WardRoomChannelList.tsx:15`): injected-only, F429's class, and F429 gets this consumer (section 9).
- An `unread` that is a list passes the check, because `isObject` admits arrays (`ui/src/store/wardRoomLists.ts:21`): an empty list is a good read with no counts, a list of numbers is read by position (`[3]` gives the count 3 for a channel named `0`), and a list with anything else fails. Injected-only: the route answers an object (`src/probos/routers/wardroom.py:418, 420`). It is recorded in section 9, not repaired here.
- A good answer of a read that was asked before a snapshot with a channels array is dropped. A vessel whose Ward Room runs sends its channels in its snapshots (section 15), so a dropped answer loses nothing; a snapshot with an empty list is injected-only. A snapshot without the array (the Ward Room is off) neither brings channels nor takes a failed line down; the channel routes then answer 200 with nothing in them, not a failure (section 9).
- After a denied answer the counts stay without the mark, as BF-1151's Limits say for its lists. Neither route asks for a token today.
- The Bridge's Ward Room count and the greeting of the empty chat still read missing counts as none (section 9).

### Rejected

| Option | Why not |
|---|---|
| one line for both reads | the counts fail without the channels in the usual case, where the snapshot brought the channels |
| the counts line also without channels | a vessel that is down would give two lines and two Retry buttons for one cause |
| the whole channel read fails on one bad entry, as in BF-1151 | the channel list is the way to every thread; one bad entry would hide all of them |
| calling `openWardRoom` from WL | `singleEntry.guard.ad1308` allows it only in ST and in `navigation/destinations.ts` |
| words for an empty list | not part of the row |
| dropping a failure over held rows in `ReadOrder` | the thread lists, the DM list and the counts share it, and there a failure over old rows is right: their Retry reads |
| keeping the line over held channels and letting Retry read them | it reports a failure for a list that a read has just brought, and it adds a second way to read the channels |

## 3. The change

Apply the blocks byte for byte, in this order. Each SEARCH occurs once in its file when it is applied.

**RL-1.** `ui/src/store/wardRoomLists.ts`, two pairs:

```
<<<<<<< SEARCH
import type { WardRoomThread } from './types';
=======
import type { WardRoomChannel, WardRoomThread } from './types';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  readList('/api/wardroom/dms', isDmChannelList, (channels) => channels);
=======
  readList('/api/wardroom/dms', isDmChannelList, (channels) => channels);

/** BF-1177 (#2034 F425): the entries of a channel list that can be chosen and sorted. An entry without an id names no channel,
 *  and the list on screen is sorted by name. The others are left out, so one bad entry does not hide the rest. The other fields
 *  are not checked (F429). */
export function usableChannels(entries: readonly unknown[]): WardRoomChannel[] {
  const usable = entries.filter((entry): entry is WardRoomChannel => (
    isObject(entry) && isId(entry.id) && typeof entry.name === 'string'
  ));
  if (usable.length < entries.length) {
    console.warn('BF-1177: Ward Room channels without an id or a name were left out:', entries.length - usable.length);
  }
  return usable;
}

const isChannelAnswer = (body: unknown): body is { channels: unknown[] } => isObject(body) && Array.isArray(body.channels);

/** The channels answer `{ channels }` (`routers/wardroom.py`). */
export const readChannels = (): Promise<WardRoomChannel[] | ReadFailure> =>
  readList('/api/wardroom/channels', isChannelAnswer, (body) => usableChannels(body.channels));

/** A channel's id and how many of its threads the Captain has not seen. */
export type UnreadCount = [channelId: string, count: number];

function isUnreadAnswer(body: unknown): body is { unread: Record<string, number> } {
  return isObject(body) && isObject(body.unread)
    && Object.values(body.unread).every((count) => typeof count === 'number');
}

/** The unread counts answer `{ unread }`, a count for each channel id (`routers/wardroom.py`). */
export const readUnreadCounts = (): Promise<UnreadCount[] | ReadFailure> =>
  readList('/api/wardroom/notifications?agent_id=captain', isUnreadAnswer, (body): UnreadCount[] => Object.entries(body.unread));
>>>>>>> REPLACE
```

**ST-1.** `ui/src/store/useStore.ts`, eleven pairs:

```
<<<<<<< SEARCH
import { ReadOrder, readDmChannels, readThreads, readingList, settledList, takenList } from './wardRoomLists';
import type { ListRead, WardRoomDmChannel } from './wardRoomLists';
=======
import {
  ReadOrder, readChannels, readDmChannels, readThreads, readUnreadCounts, readingList, settledList, takenList, usableChannels,
} from './wardRoomLists';
import type { ListRead, UnreadCount, WardRoomDmChannel } from './wardRoomLists';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  // Ward Room (AD-407)
  wardRoomChannels: WardRoomChannel[];
=======
  // Ward Room (AD-407)
  wardRoomChannels: WardRoomChannel[];
  wardRoomChannelsRead: ListRead<WardRoomChannel>; // BF-1177 (#2034): how the read of the channels stands
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  wardRoomUnread: Record<string, number>;
=======
  wardRoomUnread: Record<string, number>;
  wardRoomUnreadRead: ListRead<UnreadCount>; // BF-1177 (#2034): the same for the unread counts
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  openWardRoom: (channelId?: string) => void;
=======
  openWardRoom: (channelId?: string) => void | Promise<void>;
  rereadWardRoomChannels: () => void | Promise<void>;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  refreshWardRoomUnread: () => void;
=======
  refreshWardRoomUnread: () => void | Promise<void>;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
const _dmListReads = new ReadOrder();
=======
const _dmListReads = new ReadOrder();
// BF-1177 (#2034): the same for the channels, where a snapshot takes a number too, and for the unread counts.
const _channelListReads = new ReadOrder();
const _unreadReads = new ReadOrder();
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  wardRoomChannels: [],
=======
  wardRoomChannels: [],
  wardRoomChannelsRead: idleResource(),
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  wardRoomUnread: {},
=======
  wardRoomUnread: {},
  wardRoomUnreadRead: idleResource(),
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    // Ensure channels are loaded (fallback fetch if snapshot hasn't arrived)
    let channels = get().wardRoomChannels;
    if (channels.length === 0) {
      try {
        const resp = await fetch('/api/wardroom/channels');
        if (resp.ok) {
          const data = await resp.json();
          channels = data.channels || [];
          set({ wardRoomChannels: channels });
        }
      } catch { /* swallow */ }
    }
    if (channelId) {
      get().selectWardRoomChannel(channelId);
    } else {
      if (channels.length > 0 && !get().wardRoomActiveChannel) {
        get().selectWardRoomChannel(channels[0].id);
      }
    }
    get().refreshWardRoomUnread();
  },
=======
    // Ensure channels are loaded (fallback read if snapshot hasn't arrived). BF-1177 (#2034 F425): a failed read is kept
    // beside the list, and the channel list says so.
    if (get().wardRoomChannels.length === 0) {
      const read = _channelListReads.next();
      set({ wardRoomChannelsRead: readingList(get().wardRoomChannelsRead, 'channels') });
      const outcome = await readChannels();
      if (_channelListReads.counts(read, typeof outcome === 'string')) {
        const wardRoomChannelsRead = settledList(get().wardRoomChannelsRead, outcome);
        if (typeof outcome !== 'string') set({ wardRoomChannels: outcome, wardRoomChannelsRead });
        // A failure is not kept over channels that an older read brought while this one ran: Retry would then read nothing.
        else if (get().wardRoomChannels.length === 0) set({ wardRoomChannelsRead });
      }
    }
    if (channelId) {
      get().selectWardRoomChannel(channelId);
    } else {
      // From the store and not from this read: a snapshot can have brought the channels while it ran.
      const [first] = get().wardRoomChannels;
      if (first && !get().wardRoomActiveChannel) get().selectWardRoomChannel(first.id);
    }
    get().refreshWardRoomUnread();
  },
  // BF-1177: Retry of the channel list's line. The opening once more: the channels, a first channel if none is chosen, the counts.
  rereadWardRoomChannels: () => get().openWardRoom(),
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  refreshWardRoomUnread: async () => {
    try {
      const resp = await fetch('/api/wardroom/notifications?agent_id=captain');
      if (resp.ok) {
        const data = await resp.json();
        set({ wardRoomUnread: data.unread || {} });
      }
    } catch { /* swallow */ }
  },
=======
  refreshWardRoomUnread: async () => {
    const read = _unreadReads.next();
    set({ wardRoomUnreadRead: readingList(get().wardRoomUnreadRead, 'unread') });
    const outcome = await readUnreadCounts();
    if (!_unreadReads.counts(read, typeof outcome === 'string')) return;
    set({
      wardRoomUnreadRead: settledList(get().wardRoomUnreadRead, outcome),
      ...(typeof outcome === 'string' ? {} : { wardRoomUnread: Object.fromEntries(outcome) }),
    });
  },
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        if ((data as any).ward_room_channels) {
          set({ wardRoomChannels: (data as any).ward_room_channels as WardRoomChannel[] });
=======
        if (Array.isArray((data as any).ward_room_channels)) {
          // BF-1177 (#2034 F425): the snapshot's list is newer than every read that still runs, and it takes the line of a
          // failed read down.
          const wardRoomChannels = usableChannels((data as any).ward_room_channels);
          _channelListReads.counts(_channelListReads.next(), false);
          set({ wardRoomChannels, wardRoomChannelsRead: takenList('channels', wardRoomChannels) });
>>>>>>> REPLACE
```

**WL-1.** `ui/src/components/wardroom/WardRoomChannelList.tsx`, three pairs:

```
<<<<<<< SEARCH
import type { WardRoomChannel } from '../../store/types';
=======
import type { WardRoomChannel } from '../../store/types';
import { ListReadLine } from '../ui/ListReadLine';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const unread = useStore(s => s.wardRoomUnread);
=======
  const unread = useStore(s => s.wardRoomUnread);
  const channelsRead = useStore(s => s.wardRoomChannelsRead);
  const readChannelsAgain = useStore(s => s.rereadWardRoomChannels);
  const unreadRead = useStore(s => s.wardRoomUnreadRead);
  const readUnreadAgain = useStore(s => s.refreshWardRoomUnread);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      }}>Channels</div>
=======
      }}>Channels</div>
      {/* BF-1177 (#2034 F425): a list that could not be read says so. The counts have their own line, and only beside channels. */}
      <ListReadLine label="Channels" read={channelsRead} onRetry={readChannelsAgain} />
      {visible.length > 0 && <ListReadLine label="Unread counts" read={unreadRead} onRetry={readUnreadAgain} />}
>>>>>>> REPLACE
```

## 4. Tests

**NW-1.** `ui/src/components/wardroom/__tests__/wardRoomNetwork.ts`, two pairs:

```
<<<<<<< SEARCH
function channelOf(id: string, name: string, type: WardRoomChannel['channel_type']): WardRoomChannel {
=======
export function channelOf(id: string, name: string, type: WardRoomChannel['channel_type']): WardRoomChannel {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  ['GET /api/wardroom/dms', dmChannels],
=======
  ['GET /api/wardroom/channels', () => ({ channels: [channelOf(SHIP, 'ship', 'ship'), channelOf(LAB, 'lab', 'custom')] })],
  ['GET /api/wardroom/dms', dmChannels],
>>>>>>> REPLACE
```

**TA-1.** New file `ui/src/components/wardroom/__tests__/WardRoomChannels.readFailed.bf1177.test.tsx`:

```tsx
/** BF-1177 (#2034 F425): the Ward Room's channel list and its unread counts say when they could not be read. The panel and the
 *  store are real; `WardRoomNetwork` doubles `fetch`, lists the routes, and builds a new body for each usual answer. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';

import { WardRoomPanel } from '../WardRoomPanel';
import { useStore } from '../../../store/useStore';
import {
  LAB, SHIP, WardRoomNetwork, channelOf, flush, resetWardRoom, type Answer, type Plan,
} from './wardRoomNetwork';

const CHANNELS = 'GET /api/wardroom/channels';
const UNREAD = 'GET /api/wardroom/notifications';
const THREADS = (channelId: string): string => `GET /api/wardroom/channels/${channelId}/threads`;
const listed = (...channels: unknown[]): Answer => ({ status: 200, body: { channels } });
const counts = (ship: unknown): Answer => ({ status: 200, body: { unread: { [SHIP]: ship } } });
const ERROR: Answer = { status: 500, body: { detail: 'Internal Server Error' } };
const FAILED = 'Request failed. Retry the request.';
const UNAVAILABLE = 'Unavailable. Retry the request.';
const STALE = ' Stale: showing last successful result.';

let net: WardRoomNetwork;

beforeEach(() => { net = new WardRoomNetwork(); });

afterEach(async () => {
  cleanup();
  // The only timer that these reads start is their time limit, and a read that ends clears it. This ends the held ones.
  await net.dispose();
  const { unexpected, holding } = net;
  resetWardRoom();
  vi.restoreAllMocks();
  expect(unexpected).toEqual([]);
  expect(holding).toBe(0);
});

const rail = () => within(screen.getByTestId('wardroom-pane-channels'));
const shown = (): string[] => ['ship', 'lab', 'old', 'nameless'].filter((name) => rail().queryByText(name) !== null);
const badge = (): string | null => rail().queryByText(/^\d+$/)?.textContent ?? null;
const line = (list: string): string | null => screen.queryByRole('status', { name: `${list} status` })?.textContent ?? null;
const chosen = (): string | null => useStore.getState().wardRoomActiveChannel;
const focusInPanel = (): boolean => screen.getByTestId('wardroom-panel').contains(document.activeElement);

/** The three panes of a page that holds no channel yet. */
async function show(): Promise<void> {
  useStore.setState({ wardRoomDisplayMode: 'maximized' });
  render(<WardRoomPanel />);
  await flush();
}

async function openWardRoom(channelId?: string): Promise<void> {
  act(() => { void useStore.getState().openWardRoom(channelId); });
  await flush();
}

/** What a Ward Room event runs once its 300 ms are over. The read may still run when this returns. */
async function refreshCounts(): Promise<void> {
  act(() => { void useStore.getState().refreshWardRoomUnread(); });
  await flush();
}

async function snapshot(...channels: unknown[]): Promise<void> {
  act(() => {
    useStore.getState().handleEvent({
      type: 'state_snapshot', timestamp: 1, stream: { generation: 'c'.repeat(32), sequence: 0 },
      data: {
        agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0, ward_room_channels: channels,
      },
    });
  });
  await flush();
}

async function pressRetry(list: string): Promise<void> {
  const retry = screen.getByRole('button', { name: `Retry ${list}` });
  act(() => { retry.focus(); });
  expect(document.activeElement, 'premise: Retry has the focus').toBe(retry);
  fireEvent.click(retry);
  await flush();
}

describe('BF-1177 the channel list', () => {
  it.each<{ what: string; plan: Plan; words: string }>([
    { what: 'an error', plan: ERROR, words: FAILED },
    { what: 'no answer', plan: 'reject', words: UNAVAILABLE },
    { what: 'a body without the list', plan: { status: 200, body: {} }, words: FAILED },
  ])('C-1 $what: the list says so once, and Retry opens it as the first opening would have', async ({ plan, words }) => {
    net.plan(CHANNELS, plan);
    net.plan(UNREAD, ERROR, counts(3));
    await show();
    await openWardRoom();
    expect(line('Channels')).toBe(`Channels: ${words}`);
    expect(line('Unread counts')).toBeNull();
    expect(shown()).toEqual([]);
    expect(chosen()).toBeNull();

    await pressRetry('Channels');
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
    expect(line('Unread counts')).toBeNull();
    expect(badge()).toBe('3');
    expect(chosen()).toBe(SHIP);
    expect(focusInPanel()).toBe(true);
    expect(net.of(CHANNELS)).toHaveLength(2);
    expect(net.of(UNREAD)).toHaveLength(2);
    expect(net.of(THREADS(SHIP))).toHaveLength(1);
  });

  it('C-2 while the first read runs the list says that it is being read', async () => {
    net.plan(CHANNELS, 'hold');
    await show();
    await openWardRoom();
    expect(line('Channels')).toBe('Channels: Loading.');
    expect(shown()).toEqual([]);

    await net.settle(CHANNELS);
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
    expect(chosen()).toBe(SHIP);
  });

  it('C-3 a good empty list shows no line', async () => {
    net.plan(CHANNELS, listed());
    await show();
    await openWardRoom();
    expect(net.of(CHANNELS)).toHaveLength(1);
    expect(shown()).toEqual([]);
    expect(line('Channels')).toBeNull();
  });

  it('C-4 a snapshot after a failed read brings the channels and takes the line down', async () => {
    net.plan(CHANNELS, ERROR);
    await show();
    await openWardRoom();
    expect(line('Channels')).toBe(`Channels: ${FAILED}`);

    await snapshot(channelOf(SHIP, 'ship', 'ship'), channelOf(LAB, 'lab', 'custom'));
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
  });

  it.each<{ what: string; outcome: Answer }>([
    { what: 'a failure', outcome: ERROR },
    { what: 'an older list', outcome: listed(channelOf('wr-old', 'old', 'custom')) },
  ])('C-5 $what of a read that a snapshot overtook changes nothing, and the first channel opens', async ({ outcome }) => {
    net.plan(CHANNELS, 'hold');
    await show();
    await openWardRoom();
    await snapshot(channelOf(SHIP, 'ship', 'ship'), channelOf(LAB, 'lab', 'custom'));
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();

    await net.settle(CHANNELS, outcome);
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
    expect(chosen()).toBe(SHIP);
  });

  it('C-6 he opens it again while the first read runs: a late failure of that read shows nothing', async () => {
    net.plan(CHANNELS, 'hold');
    await show();
    await openWardRoom();
    expect(line('Channels')).toBe('Channels: Loading.');
    await openWardRoom();
    expect(shown()).toEqual(['ship', 'lab']);

    await net.settle(CHANNELS, 'reject');
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
    expect(net.of(CHANNELS)).toHaveLength(2);
  });

  it('C-7 a late good answer after a newer failure is shown, and the line goes', async () => {
    net.plan(CHANNELS, 'hold', ERROR);
    await show();
    await openWardRoom();
    await openWardRoom();
    expect(line('Channels')).toBe(`Channels: ${FAILED}`);

    await net.settle(CHANNELS);
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
  });

  it('C-8 Retry leaves the channel he opened by name', async () => {
    net.plan(CHANNELS, ERROR);
    await show();
    await openWardRoom(LAB);
    expect(line('Channels')).toBe(`Channels: ${FAILED}`);
    expect(chosen()).toBe(LAB);

    await pressRetry('Channels');
    expect(shown()).toEqual(['ship', 'lab']);
    expect(chosen()).toBe(LAB);
    expect(net.of(THREADS(SHIP))).toHaveLength(0);
  });

  it('C-9 a vessel that never answers is reported at the time limit', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
    net.plan(CHANNELS, 'hold');
    await show();
    await openWardRoom();
    expect(net.of(CHANNELS)).toHaveLength(1);
    expect(line('Channels')).toBe('Channels: Loading.');
    await act(async () => { await vi.advanceTimersByTimeAsync(14_999); });
    await flush();
    expect(line('Channels')).toBe('Channels: Loading.');
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    await flush();
    expect(line('Channels')).toBe(`Channels: ${UNAVAILABLE}`);
  });

  it.each<{ where: string; arrive: (...channels: unknown[]) => Promise<void> }>([
    {
      where: 'the answer',
      arrive: async (...channels) => {
        net.plan(CHANNELS, listed(...channels));
        await openWardRoom();
      },
    },
    {
      where: 'a snapshot',
      arrive: async (...channels) => {
        net.plan(CHANNELS, listed());
        await openWardRoom();
        await snapshot(...channels);
      },
    },
  ])('C-10 $where: entries without an id or a name are left out, and the others stay', async ({ arrive }) => {
    const warned = vi.spyOn(console, 'warn').mockImplementation(() => {});
    await show();
    await arrive(
      channelOf('', 'nameless', 'custom'), null, { ...channelOf('wr-odd', '', 'custom'), name: null }, channelOf(SHIP, 'ship', 'ship'),
    );
    expect(shown()).toEqual(['ship']);
    expect(line('Channels')).toBeNull();
    expect(warned.mock.calls).toEqual([[expect.stringContaining('BF-1177'), 3]]);
  });

  it('C-11 when every entry is left out nothing is shown and nothing is opened', async () => {
    const warned = vi.spyOn(console, 'warn').mockImplementation(() => {});
    net.plan(CHANNELS, listed(channelOf('', 'nameless', 'custom')));
    await show();
    await openWardRoom();
    expect(shown()).toEqual([]);
    expect(line('Channels')).toBeNull();
    expect(chosen()).toBeNull();
    expect(warned.mock.calls).toEqual([[expect.stringContaining('BF-1177'), 1]]);
  });

  it('C-12 he opens it twice and the first read brings the channels: a failure of the second shows nothing', async () => {
    net.plan(CHANNELS, 'hold', 'hold');
    await show();
    await openWardRoom();
    await openWardRoom();
    expect(net.holding, 'premise: both openings read the channels').toBe(2);
    await net.settle(CHANNELS);
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();

    await net.settle(CHANNELS, ERROR);
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
    expect(screen.queryByRole('button', { name: 'Retry Channels' })).toBeNull();
  });
});

describe('BF-1177 the unread counts', () => {
  it.each<{ what: string; plan: Plan; words: string }>([
    { what: 'an error', plan: ERROR, words: FAILED },
    { what: 'no answer', plan: 'reject', words: UNAVAILABLE },
    { what: 'a body without the counts', plan: { status: 200, body: {} }, words: FAILED },
    { what: 'a count that is not a number', plan: counts('many'), words: FAILED },
  ])('U-1 $what: the channels show, the counts say so, and Retry reads the counts alone', async ({ plan, words }) => {
    net.plan(UNREAD, plan, counts(3));
    await show();
    await openWardRoom();
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Channels')).toBeNull();
    expect(line('Unread counts')).toBe(`Unread counts: ${words}`);
    expect(badge()).toBeNull();

    await pressRetry('Unread counts');
    expect(badge()).toBe('3');
    expect(line('Unread counts')).toBeNull();
    expect(focusInPanel()).toBe(true);
    expect(net.of(UNREAD)).toHaveLength(2);
    expect(net.of(CHANNELS)).toHaveLength(1);
  });

  it('U-2 a refresh shows nothing while it runs; when it fails the counts stay, marked as old', async () => {
    net.plan(UNREAD, counts(3), 'hold', counts(4));
    await show();
    await openWardRoom();
    expect(badge()).toBe('3');
    await refreshCounts();
    expect(line('Unread counts')).toBeNull();

    await net.settle(UNREAD, 'reject');
    expect(line('Unread counts')).toContain(`Unread counts: ${UNAVAILABLE}${STALE}`);
    expect(badge()).toBe('3');

    await refreshCounts();
    expect(line('Unread counts')).toBeNull();
    expect(badge()).toBe('4');
  });

  it('U-3 older counts do not replace newer ones', async () => {
    net.plan(UNREAD, counts(1), 'hold', counts(5));
    await show();
    await openWardRoom();
    await refreshCounts();
    await refreshCounts();
    expect(badge()).toBe('5');

    await net.settle(UNREAD, counts(3));
    expect(badge()).toBe('5');
  });

  it('U-4 while the first read of the counts runs they say that they are being read', async () => {
    net.plan(UNREAD, 'hold');
    await show();
    await openWardRoom();
    expect(shown()).toEqual(['ship', 'lab']);
    expect(line('Unread counts')).toBe('Unread counts: Loading.');

    await net.settle(UNREAD, counts(3));
    expect(badge()).toBe('3');
    expect(line('Unread counts')).toBeNull();
  });
});
```

| Case | On the base |
|---|---|
| C-1 (three), C-2, C-4, C-6, C-7, C-8, C-9 | fail at the first `line('Channels')` that expects words |
| C-3, C-12 | pass: controls. The base draws no line at all |
| C-5 ['a failure'] | fails at the end: no channel was chosen |
| C-5 ['an older list'] | fails: `old` replaces the snapshot's channels |
| C-10 (two) | fail: the `null` entry throws while the list is drawn. React can print its error report |
| C-11 | fails: `nameless` is shown |
| U-1 (four), U-2, U-4 | fail at the first `line('Unread counts')` that expects words |
| U-3 | fails: 3 replaces 5 |

**Time and requests.** No case waits for real time: `flush` runs promise callbacks only, and C-9 uses fake timers. The number of reads comes from `net.of(...)`. A request that NW does not list fails the case after its cleanup.

## 5. Enumeration

**The lists in production files:**

| | Writers | Readers |
|---|---|---|
| `wardRoomChannels` | ST:1904 (default), 2677 (the read), 3540 (the snapshot) | ST:2670; WL:26; `WardRoomPanel.tsx:126` and `WardRoomThreadList.tsx:15` (the chosen channel's name) |
| `wardRoomUnread` | ST:1922 (default), 2758 (the read) | WL:29; `BridgePanel.tsx:280, 325`; `IntentSurface.tsx:168-170`; `YeoEmptyGreeting.tsx:52, 74` |

`openWardRoom` is called only by `navigation/destinations.ts:70, 72`. `refreshWardRoomUnread` is called only by ST:1190, 2688, 3541. Rows F426 to F428 read the DM list and change no line of this one.

**Tests and their doubles** (13 files, Run B):

| File | What its double answers to the two reads | Now |
|---|---|---|
| WP | nothing is doubled; the relative address rejects. Its channels are seeded, so three cases open without a channel read | the counts' state says "unavailable"; nothing is mounted, no case reads it |
| `wardroomDestination.consumers.ad1308s3d` 6.6-7 | `{ channels: [], unread: {} }` | two good reads |
| `hostPaths.ad1308s2` (`:519` opens it) | `[]` to both | both now count as failed; the case reads only that the Ward Room is open |
| `WardRoomThread.onScreen.bf1142` | NW: `{ unread: {} }`; its live event (`:35`) starts a counts read 300 ms later (ST:1177-1192); the channels are seeded and never read | a good read, no line |
| `WardRoomLists.readFailed.bf1151`, `WardRoomSends.bf1143`, `WardRoomPanel.leaveThread.bf1144` | NW; none calls `openWardRoom` or `refreshWardRoomUnread` or sends an event; the channels are seeded and never read | both states stay idle, no line |
| `WardRoomPanel.lifecycle.ad1308s3a`, `WardRoomPanel.windowmode`, `dockedPanels.ad1308s2b`, `closedSurfaces.ad1202` | `{}` or another object; no case makes either read | both states stay idle, no line |
| `singleEntry.guard.ad1308` | reads sources | WL names no initializer |
| `threadLists.readFailed.bf1151` | its own double; it opens no Ward Room | unchanged |

- No test sends a snapshot with `ward_room_channels`. TA is the first.
- The other tests that name `openWardRoom` replace it with a spy or define it on a fake store. The others that name `wardRoomUnread` only seed it.
- The one test that mocks the store and mounts a Ward Room part (`WardRoomThreadList.multiAgent`) does not mount WL.

**Browser specs** (`ui/e2e`; CI runs none):

| State | Specs |
|---|---|
| the Ward Room is opened, channels answered with a good list | `ad1202-bridge-shell`:514, `ad1308s2b-band`:614-620, `ad1308s3a-lifecycle`; with an empty list `ad1308s3d-rooms`:431, `ad1308s3e-closing`:622 |
| opened, neither read listed, so both are refused | `ad1308s2-host`:327. It asserts that the panel is visible. It now shows the channel line |
| the routes are answered, but no step opens the Ward Room | `ad1308s3c-layout`, `ad1312s1a-crew`, `ad1312s1b-records`, `ad1312s2-knowledge`, `ad1312s3-settings`, `ad1312s4-administration`, `bf1064-pending-focus`; `ad1202-bridge-stations` answers the counts only |

None needs an edit.

## 6. Mutation table

20 rows. Each `old` is a part of one line and occurs once in its file on the final tree. "(none)" removes it. A case named without a bracket means every run of it. Killers are by reading: a named case fails with its row applied, and others may fail too. The base's code has none of these lines, which is why the 21 cases of TA that are red there (section 4) kill these rows; C-3 kills none, and C-12 (row 20) and the two WP cases of row 13 are green on the base as well. With row 7 or row 8 applied C-5 ['a failure'] stays green, because the condition that row 20 removes also stops that failure. Row 3 takes `isObject` out through a cast, because `entry` is `unknown` and a bare `entry.id` would not compile under `strict`. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | RL | `isObject(entry) && isId(entry.id) && typeof entry.name === 'string'` | `isObject(entry) && typeof entry.name === 'string'` | C-10, C-11 |
| 2 | RL | the same as row 1 | `isObject(entry) && isId(entry.id)` | C-10 |
| 3 | RL | the same as row 1 | `isId((entry as Fields).id) && typeof (entry as Fields).name === 'string'` | C-10 |
| 4 | RL | `if (usable.length < entries.length) {` | `if (false) {` | C-10, C-11 |
| 5 | RL | `&& Object.values(body.unread).every((count) => typeof count === 'number')` | (none) | U-1 ['a count that is not a number'] |
| 6 | ST | `set({ wardRoomChannelsRead: readingList(get().wardRoomChannelsRead, 'channels') });` | (none) | C-2, C-6 |
| 7 | ST | `if (_channelListReads.counts(read, typeof outcome === 'string')) {` | `if (true) {` | C-5 ['an older list'] |
| 8 | ST | `_channelListReads.counts(_channelListReads.next(), false);` | (none) | C-5 ['an older list'] |
| 9 | ST | `set({ wardRoomChannels, wardRoomChannelsRead: takenList('channels', wardRoomChannels) });` | `set({ wardRoomChannels });` | C-4, C-5 |
| 10 | ST | `const [first] = get().wardRoomChannels;` | `const first = undefined as WardRoomChannel \| undefined;` (`\|` stands for the bar) | C-1, C-2, C-5 |
| 11 | ST | `if (first && !get().wardRoomActiveChannel)` | `if (first)` | C-8 |
| 12 | ST | `rereadWardRoomChannels: () => get().openWardRoom(),` | `rereadWardRoomChannels: () => {},` | C-1, C-8 |
| 13 | ST | `if (get().wardRoomChannels.length === 0) {` | `if (true) {` | WP "openWardRoom with channelId sets active channel" and "openWardRoom auto-selects first channel if none active" |
| 14 | ST | `usableChannels((data as any).ward_room_channels)` | `(data as any).ward_room_channels` | C-10 ['a snapshot'] |
| 15 | ST | `set({ wardRoomUnreadRead: readingList(get().wardRoomUnreadRead, 'unread') });` | (none) | U-4 |
| 16 | ST | `if (!_unreadReads.counts(read, typeof outcome === 'string')) return;` | (none) | U-3 |
| 17 | ST | `{ wardRoomUnread: Object.fromEntries(outcome) }` | `{}` | C-1, U-1, U-2, U-3, U-4 |
| 18 | WL | `{visible.length > 0 && <ListReadLine` | `{<ListReadLine` | C-1 |
| 19 | WL | `onRetry={readChannelsAgain}` | `onRetry={readUnreadAgain}` | C-1, C-8 |
| 20 | ST | `else if (get().wardRoomChannels.length === 0)` | `else` | C-12 |

`Array.isArray(body.channels)` in RL has no row: without it `usableChannels` throws inside `readList`, which gives the same failure.

The campaign runs once, on the reviewed tree. Its baseline is TA (23 runs) and WP, and every row runs both. Record the base tree and the sha256 of RL, ST and WL.

## 7. Milestones

One Builder delegation, about 10 tool calls; stop and report at 25. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** Any hunk in RL, ST, WL, LL, NW, `ui/src/utils/resourceState.ts` or the files of Run B since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Records** the sha256 of the five files as the blocks produce them.
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Runs the page of section 12 on the base.**
5. **Measures the base counts** and the `not wrapped in act` lines of each file of Run B, in both streams (the stdout log and the stderr file), and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B (13) | WP; in `ui/src/components/wardroom/__tests__/`: `WardRoomLists.readFailed.bf1151`, `WardRoomThread.onScreen.bf1142`, `WardRoomSends.bf1143`, `WardRoomPanel.leaveThread.bf1144`, `WardRoomPanel.lifecycle.ad1308s3a`, `WardRoomPanel.windowmode`; in `ui/src/navigation/__tests__/`: `wardroomDestination.consumers.ad1308s3d`, `hostPaths.ad1308s2`, `singleEntry.guard.ad1308`; `ui/src/components/__tests__/dockedPanels.ad1308s2b`; `ui/src/components/ui/__tests__/closedSurfaces.ad1202`; `ui/src/components/bridge/__tests__/threadLists.readFailed.bf1151` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** For Run B I counted the lines that match `^\s*(it|test)(\.each)?[<(]`. An `.each` line counts once, so these are lower bounds, in the order of the table: 12, 17, 13, 30, 4, 6, 15, 3, 10, 4, 2, 1, 9.

**Act lines.** Report the count for each file of Run B on the base and on the candidate, both streams. TA is expected to read 0. More than 0 there, or a rise elsewhere, goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | NW-1 and TA-1 on the base; Run A | 23 run, 21 fail, 2 pass (C-3, C-12) |
| M2 | RL-1, ST-1, WL-1; Runs A and B | A 23; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page and the existing specs on the candidate | exit 0; section 12's counts; 20 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- When the two lists are read, their addresses, and that they carry no token. Retry is new.
- The thread lists, the DM channels and their lines (BF-1151), the open thread (BF-1142), LL and `resourceState.ts`.
- The channel list's order, colours, counts and layout apart from the new lines, and that it has no words for an empty list.
- The Communications header, the profile and the DM reply's direct path (F426 to F428).
- The files of BF-1171 to BF-1173, BF-1176 and BF-1178. The vessel.

## 9. Follow-ups (not here)

By reading. **Closed by this change,** after the merge: F425 on #2034.

**New rows for #2034:**

- **Unread counts that could not be read still count as none outside the channel list** (P4, ordinary reach, pre-existing). The Bridge's "Ward Room" action counts 0 (`BridgePanel.tsx:325, 579`; `stations.tsx:113`), and the greeting of the empty chat can say "All quiet." (`YeoEmptyGreeting.tsx:74-89`). `wardRoomUnreadRead` now says how the read stands, so a repair needs no new read. F426 is the same defect for the DM list.
- **An `unread` that is a list passes the counts check** (P3, injected-only, not a regression; by reading; size: no). `isUnreadAnswer` (RL-1) tests `isObject(body.unread)`, and `isObject` admits arrays (`ui/src/store/wardRoomLists.ts:21`), so `{ unread: [] }` clears the counts line as a read with no counts, and a list of numbers is read by position. The route answers an object (`src/probos/routers/wardroom.py:418, 420`). Cure: `!Array.isArray(body.unread)` in `isUnreadAnswer` and a case in U-1.

**Row to amend:** F429 (injected-only). The channel list looks its colour up with `DEPT_COLORS[ch.department]` (`ui/src/components/wardroom/WardRoomChannelList.tsx:15`), and a `department` that is not text can throw there while the list is drawn.

**Row to amend, for the main lane:** F424. `/api/wardroom/channels` and `/api/wardroom/notifications` also answer 200 with nothing in them while the Ward Room is not running (`src/probos/routers/wardroom.py:249-250, 417-418`). The channel list then shows only its heading.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. Every way the channel read can fail ends in the channel line, unless the store holds a channel or a newer list was taken; every way the counts read can fail ends in the counts line, while a channel is shown and no newer read has ended.
2. No channel line stands while the store holds a channel, whether a read or a snapshot brought it, in any order of the ends of any number of reads and snapshots. After a good empty list a newer failed read has its line, and its Retry reads the channels.
3. Retry of the channels reads the channels once and the counts once, and never moves him from a chosen channel. Retry of the counts reads the counts alone.
4. With channels held, `openWardRoom` chooses the channel in the same call, before any await, as on the base.
5. No entry without a non-empty string id reaches the list, from the answer or from the snapshot.
6. A read that ends after the Ward Room was closed or opened again leaves no state that says a read runs when none does.
7. The focus stays in the Ward Room when either Retry leaves, except as Limits say.
8. Each test and browser spec of section 5 is in its right state.
9. Each `old` of section 6 occurs once in its file, and TA fails on a request that NW does not list.
10. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1177, claimed on #2173 (`8228326658`). The Architect found no other use in the commit messages of all refs or in this tree on 2026-12-30. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope. Give the Chromium version and the readings of section 12 on both trees.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies in any order of merge and whether or not the other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1177 -- the Ward Room's channel list and unread counts say when a read failed (<date>, #2034 F425)
- **The rule.** The channel list and the unread counts use BF-1151's read states and its line. Each has its own line and its own Retry, because the snapshot usually brings the channels while the counts always come by a request. The counts line shows only while a channel is shown.
- **The snapshot.** A snapshot that carries a channels array counts as a newer channel list than every read that still runs: it takes the line of a failed read down, and the late answer of an older read is dropped (the opening that asked it still goes on). A snapshot without the array changes nothing. A snapshot chooses no channel for the Captain. An opening that is still pending carries on when its read ends: it selects the channel it was asked for or, if none is chosen, the first one of the store's list, which is the snapshot's if the snapshot came first.
- **Overlapping openings.** A failed read of the channels is kept only while the store holds no channel. If an older read brought the channels while a newer one ran, the newer one's failure shows nothing: Retry reads the channels only while there are none, so a line over them could not be retried. The thread lists, the DM list and the counts keep their failure over old rows, because their Retry reads.
- **Entries.** A channel entry without a non-empty string `id` or without a string `name` is left out (an empty name stays), with a console warning, in the answer and in the snapshot. This differs from BF-1151, where one malformed entry fails the whole read: the channel list is the way to every thread, so one bad entry must not hide the others.
- **What it does not cover.** The channel list has no words for an empty list. The Bridge's Ward Room count and the greeting of the empty chat still read missing counts as none. While the Ward Room is not running the vessel answers with empty lists, and the page cannot tell the difference.
- **Rejected.** One line for both reads, a counts line without channels, and calling the Ward Room's opener from the component (the single-entry guard).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1177 (<date>), #2034 -- the Ward Room's channel list and unread counts say when a read failed.**`
  - The ledger reads a status word in the first 120 characters of a heading. Neither heading holds one, by reading; the orchestrator runs the word search on both before the commit.
  - It keeps the qualifications of the DECISIONS entry, and it says that only Chromium was measured.
  - Remaining: the new rows and the amended rows (F424 and F429) of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: the Ward Room's channel list and unread counts say when a read failed`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1177: the Ward Room's channel list and unread counts say when a read failed (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1177 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - When the Ward Room's channels could not be read, the list was empty without a word. Now it says so, with a Retry button. When the vessel's live connection brings the channels (its snapshot with the Ward Room's list), the message goes by itself. The snapshot chooses no channel: unless an opening is still waiting for its answer, he clicks one.
  - When the unread counts could not be read, the channel list says so beside the channels. Counts read before stay and are marked as old, except after an answer that denied access.
  - A channel entry without a non-empty text id, or without a text name, is left out of the list (an empty name stays).
  - What it does not change: an empty channel list still has no words of its own. While the Ward Room is not running, the vessel answers with empty lists, and the page shows them as empty. The Bridge's Ward Room count and the empty chat's greeting still show missing counts as none.
  - The measurement: the Chromium version, and the readings on the base and on the candidate. No other browser was measured.
- `npx tsc -b`, and the whole UI suite on the candidate: **622** files, **7,665** passed, 1 skipped on this tree. If the measured base differs from 621 files and 7,642 passed, add 1 file and 23 passed to it. With BF-1176 (1 file, 4 runs) also in the tree, that is 623 files and 7,669 passed.

**The existing specs,** on the candidate, in the lab, with the tree's own `e2e/_helpers.ts`, one worker, every project of the configuration:

- `npx playwright test -c playwright.ad1202.config.ts --workers=1 -g "Communications Expand loads channels"`
- `npx playwright test -c playwright.ad1308s2.config.ts --workers=1 -g "a link typed into the address bar opens the room"`

Expected: all pass. If a run fails, run the same project on the base. The same failure there is not this change: record it and go on. If the base passes, stop: it goes to the Architect.

**The page.** Lab files outside the repository, in `D:\ProbOS-worktrees\speech-hxi-lab1312s3\ui`.

| File | Made from | Changes |
|---|---|---|
| `e2e/bf1177-probe.spec.ts` | `e2e/bf1151-probe.spec.ts`: its isolation, fixtures, `boot`, `queueAnswer`, `readLine`, `settled`, `readFocus`, `finish` and its test of "in view" | the rows below in place of P-1 to P-6; no write is permitted. The boot snapshot carries no `ward_room_channels`. The Ward Room is opened by the store's `openWardRoom()` without a channel |
| `playwright.bf1177probe.config.ts` | `playwright.bf1151probe.config.ts` | its own spec, port, Vite configuration and output folder (`chromium-bf1177`); the project d1280 at 1280 x 800 |
| `vite.bf1177probe.config.ts` | `vite.bf1151probe.config.ts` | its own port |

- **Port 5272,** from `PROBOS_BF1177_PORT` with that default, in both configurations. No lab configuration named it on 2026-12-30, and BF-1176 takes 5271. Check before every run that nothing listens on it. If something does, set the variable to a free port that no lab configuration names, and note it.
- **Command,** through the lane's capped runner, with `PROBE_LABEL` ending in `base` or `cand`: `npx playwright test -c playwright.bf1177probe.config.ts --workers=1 --max-failures=0`. Every run has its own label.
- **The tree.** The lab's `src` equals the tree under test by hash before each run. The record holds the sha256 of RL, ST, WL, LL and the helper. A `cand` label needs `wardRoomChannelsRead` in ST, and a `base` label needs it absent.
- **Type check** of the spec with the lane's lab configuration: no message.
- **Records.** Each reading is written to the row's JSON before anything is asserted on it. A product result that is missing is a failed verdict, not a failed premise, and it does not stop the later readings.
- **A reading** holds: the text of each line in the channel list and whether it and its Retry are in view; the channel names drawn; the counts drawn; the chosen channel; the focus.

**Premises of every row, asserted first, after they are recorded:** the store holds no channel before the Ward Room opens; the panel is open; the read that the row fails reached its stub and its answer was delivered.

| Row | Do | Expected on the base | Expected on the candidate |
|---|---|---|---|
| P-1 | docked; the channel read a 500, then two channels; the counts good. Take a reading. On the candidate click Retry, take a reading, press Escape | no channel, no line | "Channels: Request failed. Retry the request." and Retry in view. After the click: both channels in view, no line, the first one chosen, the focus inside the panel. Escape closes the Ward Room |
| P-2 | docked; two channels; the counts a 500, then 3 for the first channel. Take a reading. On the candidate click Retry and take a reading | both channels, no count, no line | the same channels, and "Unread counts: Request failed. Retry the request." with Retry in view above them. After the click: 3 beside the first channel, no line |
| P-3 | as P-2, in a floating window of 720 x 640, without the click | both channels, no line | the line and its Retry lie inside the 230 px channel pane, and both channels are in view |

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a page error, a denied request, a label that does not fit the tree, or a failed premise | the page is wrong. Repair it and run the row again |
| 2 | on the base, any difference from the base column | stop. The premise goes back to the Architect |
| 3 | on the candidate, any difference from the candidate column | stop. The finding goes to the Architect. A second run does not replace it |
| 4 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel. Open the Ward Room and leave it on the Channels tab, then stop the vessel. Close the Ward Room and open it again: the channels stay, and the unread counts say that they are unavailable, with a Retry button. Start the vessel and wait until the page is connected again: the message goes by itself, or after Retry.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 20 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. Every row of the page ends on line 4 of section 12's result table, on both trees, and the existing specs pass or fail as on the base.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** BF-1151 is the model: its states, its order of reads, its line and its focus rule are used unchanged. It differs in one point, the bad entry (rule 7). S1a-D4 of AD-1312 (a failed read keeps what was read) holds for the counts. AD-1308 S3d's single entry decided where Retry lives.

**External.** Not searched: this is ProbOS's own store and view, and the repository has the pattern.

**Blind spots that the row does not name:** the order of a read and a snapshot (C-4, C-5); two openings that overlap, in each order of their ends (C-6, C-7, and C-12, which the review of the built code found); older counts after a newer answer (U-3); a `null` entry or a name that is not text (C-10); and, considered and deferred, choosing the first channel when a snapshot fills an empty list on screen (Limits).

## 15. Verified Against Codebase (2026-12-30, tree `4427cee04`)

| Claim | Line |
|---|---|
| the opening, the counts read, the snapshot's list, the event's reads | ST:2667-2689, 2753-2761, 3538-3542, 1177-1192 |
| the store's types, defaults and actions of the two lists | ST:735, 756, 1904, 1922, 996, 1004 |
| the store does not read a channel without an id | ST:2737 |
| BF-1151's model for a list | ST:2735-2752; RL:36-91 |
| the time limit is the only timer of a read, and it is cleared when the read ends | `ui/src/utils/resourceState.ts:102-116` |
| the line, its Retry, its hold and its focus rule | LL (the whole file); `ui/src/components/ui/ResourceStatus.tsx:20-45`; `ui/src/components/ui/overlay.ts:145-164` |
| the channel list's order, counts and choice; no words for an empty list | WL:31-38, 40-77 |
| the channel pane is 230 px wide | `ui/src/components/wardroom/WardRoomPanel.tsx:397-402` |
| the one opener, and the guard that keeps it so | `ui/src/navigation/destinations.ts:67-74`; `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts:15-18` |
| the vessel sends the snapshot's channels only once the Ward Room has started, and starting makes default channels and fills the cache | `src/probos/runtime.py:6847-6849`; `src/probos/startup/communication.py:517-524`; `src/probos/ward_room/service.py:161-162` |
| the two routes | `src/probos/routers/wardroom.py:247-252, 415-420` |
| `ui/src` with its tests is type-checked with `strict`, against ES2020 | `ui/tsconfig.json:3-21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no other production writer or reader of the two lists | `wardRoomChannels\|wardRoomUnread\|refreshWardRoomUnread\|openWardRoom\b` over `ui/src` without `*.test.*` and `__tests__` (`\|` stands for the bar) | 31 lines in 9 files: the 21 that section 5 names (writers, readers and the five calls), four types, two definitions, three comments, and the dependency line `IntentSurface.tsx:180` |
| no other caller of the two routes | `wardroom/(channels\|notifications)` over `ui/src` without tests | ST:2673, 2740, 2755; `WardRoomThreadList.tsx:36` (a new thread) |
| with ST-1 applied, the channels are never set without their read state, and that state is set alone only while the store holds no channel | `wardRoomChannelsRead\|wardRoomChannels\b` over ST with ST-1 applied (`\|` stands for the bar) | 12 lines: two types, two defaults, the opening's guard and its loading state, three of the settle, the first channel, two of the snapshot |
| no test sends the snapshot's channels | `ward_room_channels` over `ui/src` and `ui/e2e` | ST:3539, 3540 only |
| five browser specs and `ad1308s2-host` open the Ward Room | `Ward Room`, `wardroom-panel`, `openWardRoom`, `wardroom/`, `view=wardroom` over `ui/e2e` | section 5 |
| four test files use NW, and none reads the channels | `wardRoomNetwork'` over `ui/src`; each file checks `unexpected` after every case, and the route was not listed | 4 files |
| the new names are free | `BF-1177`, `bf1177`, `wardRoomChannelsRead`, `wardRoomUnreadRead`, `rereadWardRoomChannels`, `readChannels`, `readUnread` over `ui/src`, `ui/e2e`, `prompts`, `src`; `git log --all --grep=BF-1177` | 0; 0 |
| the new rows are not filed on #2034 | `wardRoomUnread`, `totalUnread`, `unread count` over its comments; `isObject`, `Array.isArray` and `ch.department` over its body and comments (the dump of 2026-12-30, 16:58Z) | only F425; 0, 0 and 0. F429 (a wrongly typed field of an entry) is the row to amend |
| the anchors of the two trackers occur once | `^## Era V` followed by a space in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |
| port 5272 is free | `52[5-9][0-9]` over the lab's `playwright*.config.ts` and `vite*.config.ts` | not named |

Not run for this prompt: any test, build, type check, block checker or browser. The red and green tables, the act lines, the mutation killers and every browser column are by reading.

## Build notes

Built on 2026-12-30 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f191` on the branch `fix/bf-1177-the-ward-rooms-channel-list-and-unread-counts-say-when-a-read-failed-20261230`, cut from `106281711` (the merge of the HXI batch 5 as #2349, merged 2026-12-30 19:49:57Z; its `ui` tree is `a7156692f76f727d90be434b75484062dc2e5a63`), and merged, with the other items of batch 6 (BF-1176, BF-1177 and BF-1178), into the batch branch `fix/bf-1176-bf-1177-bf-1178-the-hxi-batch-6-20261230`, cut from `origin/main` `55aac7794f38c76cb372070294cbbec7b111fbaf` (the merge of the main lane's pull request #2350, merged 2026-12-30 22:24:36Z; its `ui` tree is `a7156692f76f727d90be434b75484062dc2e5a63`) by three merge commits (`e8ccd1011` for BF-1176, `d49e7326e` for BF-1177 and `afe52fe13` for BF-1178; the batch's `ui` tree is `0b45f77209c796feab644a191742c146a2b0678a`, which differs from `a7156692f76f` only by the 13 `ui/` paths of the three items). One change for #2034 (F425): **BF-1177**: the Ward Room's channel list and unread counts say when a read failed. UI and documents only; no new AD number. The number BF-1177 was claimed on #2173 (`8228326658`, with BF-1176 and BF-1178) and the main lane confirmed it as the HXI lane's (`8236552513`); the orchestrator enumerated the BF numbers again on 2026-12-30 at 22:59Z (`enum_bf_numbers.py --floor 1150`; the record is `bf-enum-b6-2259z.txt` in the lane's files): the highest number in use is BF-1180, which the main lane holds with BF-1175 and BF-1179, and BF-1176 to BF-1178 stand in this batch's own commits and contracts and in the claim notes, in no issue title and in no row of the roadmap's Bug Tracker. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1177-the-ward-rooms-channel-list-and-unread-counts-say-when-a-read-failed.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-30 and revised three times: revision 1 (the orchestrator) after contract review round 1 (thirteen findings, each verified against the tree: eleven repaired or recorded, one refuted with evidence and documented, and one size item removed), revision 1b after round 2, a delta review (four wording findings), and revision 1c, written by the Architect after the code review (one P2 in the contract's own code, see Review). It was committed before the code, as `8d79152dd` (revision 1b) and `9bc01c8ba` (revision 1c). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1177: the Ward Room's channel list and unread counts say when a read failed.** The Ward Room's channel read (`openWardRoom`, when the store holds no channel) and its unread-count read (`refreshWardRoomUnread`) swallowed every failure, so the rail showed the heading "Channels" with nothing below it, or channels without counts, and no list entry was checked, so a channel without an id left an idle thread list. Now each read has a read state beside its list (`wardRoomChannelsRead` and `wardRoomUnreadRead`, in BF-1151's model: `readList`, `ReadOrder`, `readingList`, `settledList`, `takenList`), and the channel list draws a line for each with `ListReadLine` and its own Retry. The channel line's Retry repeats the opening (`rereadWardRoomChannels`: it reads the channels, chooses the first one if none is chosen, and reads the counts); the counts line, shown only while a channel is shown, reads the counts alone. Before the first read has ended the line says "Loading."; an ordinary refresh shows nothing; a failure stays until a read ends; counts that were read before stay after a failed read, marked as old (after an answer that denied access they stay without the mark and without a Retry; neither route asks for a token today). A snapshot that carries a channels array counts as a newer channel list than every read that still runs: it takes a failed line down, and the late answer of an older read is dropped (the opening that asked for it still goes on); a snapshot without the array changes nothing, and a snapshot chooses no channel for the Captain. A failed read of the channels is kept only while the store holds no channel: with two overlapping openings the older read could bring the channels and the newer one then fail, and a line over held channels could not be retried, because Retry reads the channels only while there are none (the code review's P2). The thread lists, the DM list and the counts keep their failure over old rows, because their Retry reads. An entry without a non-empty string `id`, or without a string `name`, is left out, from an answer and from a snapshot, with a console warning (`usableChannels`); this differs from BF-1151, where one malformed entry fails the whole read, because the channel list is the way to every thread. Limits, as the contract states them: the channel list has no words for an empty list; the Bridge's Ward Room count and the empty chat's greeting still read missing counts as none; while the Ward Room is not running the vessel answers with empty lists and the page cannot tell that from a good empty answer; a `department` that is not text can still stop the list from drawing, and an `unread` that is a list passes the counts check (both injected-only); when the channel rail goes while a Retry has the focus (a drag of the resize handle across 680 px) the focus falls to the page; and the page of the contract's section 12 measures only Chromium.
- **The files.** Production (3): `ui/src/store/useStore.ts` (ST: 72 changed lines, +45 and -27), `ui/src/store/wardRoomLists.ts` (RL: 33, +32 and -1) and `ui/src/components/wardroom/WardRoomChannelList.tsx` (WL: +8). One shared test helper, `ui/src/components/wardroom/__tests__/wardRoomNetwork.ts` (NW: 3 changed lines, +2 and -1: the route `GET /api/wardroom/channels` and the export `channelOf`). Tests: 1 new file, `ui/src/components/wardroom/__tests__/WardRoomChannels.readFailed.bf1177.test.tsx` (TA, 331 lines, 23 runs); no existing case changes and none is retired. Five paths in all, 418 insertions and 29 deletions (the commit `cf1917b42`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **Commits.** The contract `8d79152dd` and `9bc01c8ba`; commit 1, the code, `cf1917b42` (the five `ui/` paths).
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied RL-1, ST-1, WL-1, NW-1 and TA-1 (revision 1b) and, after the code review, the Architect's hunks 5 and 6 (ST and TA, revision 1c), checked by hash. The orchestrator compared the hashes itself: RL `07C943700A9D3062A64653936F5CB2EB0E7B902A8013FFAE5E1D2D5896160901`, ST `21219BBFB4C09A5F3E7EB17E069F59150C20665BCE5F06DCE9316AB4940F43A7`, WL `3078C9D494F4A56277B20AE31254D849C6299CAD4B6F82746D60EE9E7EA808E6`, NW `1CDBAB3206B7868742D45B39BCC050B05B1A8AD1E173C0282A3B141A3AC0417F` and TA `067773D0BA2776B4866FFA5DA0AA196540F233430A4F4DF6295AB1DDD4CA01BF`, and the commit is that tree. The block checker read revision 1c CLEAN (4 production and helper blocks, 1 test block, 1 tracker block, 20 mutation rows).
- **Not changed,** as the contract's section 8 lists: when the two lists are read, their addresses, and that they carry no token (Retry is new); the thread lists, the DM channels and their lines (BF-1151), the open thread (BF-1142), `ListReadLine` and `resourceState.ts`; the channel list's order, colours, counts and layout apart from the new lines; the Communications header, the profile and the DM reply's direct path; and the files of BF-1176 and BF-1178.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TA (23 runs); **B** = 13 neighbouring files (`WardRoomPanel.test` 12 runs, `WardRoomLists.readFailed.bf1151` 20, `WardRoomThread.onScreen.bf1142` 17, `WardRoomSends.bf1143` 39, `WardRoomPanel.leaveThread.bf1144` 4, `WardRoomPanel.lifecycle.ad1308s3a` 6, `WardRoomPanel.windowmode` 15, `wardroomDestination.consumers.ad1308s3d` 3, `hostPaths.ad1308s2` 10, `singleEntry.guard.ad1308` 4, `dockedPanels.ad1308s2b` 2, `closedSurfaces.ad1202` 6 and `threadLists.readFailed.bf1151` 27), run in two calls of 12 and 1 files. **The base** is the tree of `106281711` (a clean scratch tree; the red table adds the candidate's NW and TA to it, as the contract's M1 says, "NW-1 and TA-1 on the base", and restores the helper and removes TA afterwards). The clock times are the starts of the Vitest runs and, for `npx tsc -b`, the stamps of the guarded wrapper's ledger (`tsc-guarded.csv`), written when each run ended; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the runs' own files are in `capped-b6`, and the records are `run-A-red-r1c.txt`, `run-AB-cand.txt`, `run-AB-cand-r1c.txt` and `run-B-base.txt`, all in the lane's files). TA was run twice, on the first TA of 22 runs and on the final one of 23 (after the code review's repair); B does not hold TA, and was run on the candidate twice with the same result and once on the base.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (20:12:20Z, and again after revision 1c at 22:25:56Z) | exit 0 both times (21.4 s, peak 1,444 MB; 23.5 s, peak 1,498 MB) |
| Green on the candidate, with the final TA (22:26:08Z) | **A 23 passed**, 0 `stderr` headers, 0 `not wrapped in act` lines (5.2 s, peak 349 MB); with the first TA 22 passed at 20:09:21Z |
| The red table (NW-1 and the final TA over the base's code, 22:32:20Z) | **A: 23 run, 21 failed and 2 passed**: 14 cases of "the channel list" (C-1 three runs, C-2, C-4, C-5 two runs, C-6, C-7, C-8, C-9, C-10 two runs and C-11) and 7 of "the unread counts" (U-1 four runs, U-2, U-3 and U-4) fail; C-3 and C-12 pass as controls (the base draws no line at all); exit 1 (4.3 s, peak 353 MB), as the contract says; with the first TA 22 run, 21 failed and 1 passed (C-3). A first attempt at the final table copied TA without NW-1 and failed at collection (`channelOf is not a function`, 22:31:25Z): it measured nothing, it is not counted, and it was repeated with both files |
| B on the candidate (22:26:22Z and 22:27:06Z) | **165 passed** (138 in 12 files and 27 in 1 file; 38.6 s, peak 504 MB, and 5.2 s, peak 353 MB), 9 `stderr |` headers (8 and 1) and 3 `not wrapped in act` lines (`dockedPanels.ad1308s2b` 1 and `hostPaths.ad1308s2` 2); the same at 20:09:34Z and 20:10:17Z before the repair |
| B on the base (20:10:42Z and 20:11:25Z) | **165 passed**, each file's passed, failed and skipped counts equal to the candidate's, and the same 9 headers and 3 act lines |

### Campaign of record

The mutation campaign is the 20 rows of the contract's section 6 over a baseline of 35 runs (TA 23 and `WardRoomPanel.test` 12; every row runs both files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the work tree whose files equal the oracle (hash-checked first, and restored by hash after every row), each row a one-part change in `useStore.ts`, `wardRoomLists.ts` or `WardRoomChannelList.tsx` that the cases its cell names are to kill. **It ran twice. The first run (the runner logs of its baseline and of its last row started 20:13:35Z and 20:17:49Z; on the first TA and the first contract: 19 rows over a baseline of 34) killed every row. After the code review's repair the second run (22:40:13Z and 22:44:32Z; on the final TA: 20 rows over a baseline of 35) did too: the baseline passed 35 of 35, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap (the peaks were 349 to 399 MB).** The new row 20 (`else if (get().wardRoomChannels.length === 0)` to `else`) is killed by C-12 alone, rows 7 and 8 by C-5 ['an older list'] alone (the condition that row 20 removes also stops C-5 ['a failure']), and row 13 by both cases of `WardRoomPanel.test` that open the Ward Room with a channel (named WP-1). The records are `campaign-bf1177.json` and `campaign-bf1177-r1c.json` in the lane's files (the base tree is `106281711`, and the sha256 of the three production files are the ones above); the campaign's parser reads a variant of the contract (`contract-r1c-campaign.md`: the same rows with the two notes about an escaped bar and the titles of the two WP cases shortened).

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TA 23 runs and WardRoomPanel.test 12 runs | none (baseline) | none | 35 passed (35) | none |
| 1 | `ui/src/store/wardRoomLists.ts` | C-10, C-11 | 3 failed, 32 passed (35) | **C-10**, **C-11** |
| 2 | `ui/src/store/wardRoomLists.ts` | C-10 | 2 failed, 33 passed (35) | **C-10** |
| 3 | `ui/src/store/wardRoomLists.ts` | C-10 | 2 failed, 33 passed (35) | **C-10** |
| 4 | `ui/src/store/wardRoomLists.ts` | C-10, C-11 | 3 failed, 32 passed (35) | **C-10**, **C-11** |
| 5 | `ui/src/store/wardRoomLists.ts` | U-1 ['a count that is not a number'] | 1 failed, 34 passed (35) | **U-1** |
| 6 | `ui/src/store/useStore.ts` | C-2, C-6 | 3 failed, 32 passed (35) | **C-2**, **C-6**, C-9 |
| 7 | `ui/src/store/useStore.ts` | C-5 ['an older list'] | 1 failed, 34 passed (35) | **C-5** |
| 8 | `ui/src/store/useStore.ts` | C-5 ['an older list'] | 1 failed, 34 passed (35) | **C-5** |
| 9 | `ui/src/store/useStore.ts` | C-4, C-5 | 3 failed, 32 passed (35) | **C-4**, **C-5** |
| 10 | `ui/src/store/useStore.ts` | C-1, C-2, C-5 | 7 failed, 28 passed (35) | **C-1**, **C-2**, **C-5**, WP-1 |
| 11 | `ui/src/store/useStore.ts` | C-8 | 1 failed, 34 passed (35) | **C-8** |
| 12 | `ui/src/store/useStore.ts` | C-1, C-8 | 4 failed, 31 passed (35) | **C-1**, **C-8** |
| 13 | `ui/src/store/useStore.ts` | WP-1 | 2 failed, 33 passed (35) | **WP-1** |
| 14 | `ui/src/store/useStore.ts` | C-10 ['a snapshot'] | 1 failed, 34 passed (35) | **C-10** |
| 15 | `ui/src/store/useStore.ts` | U-4 | 1 failed, 34 passed (35) | **U-4** |
| 16 | `ui/src/store/useStore.ts` | U-3 | 1 failed, 34 passed (35) | **U-3** |
| 17 | `ui/src/store/useStore.ts` | C-1, U-1, U-2, U-3, U-4 | 10 failed, 25 passed (35) | **C-1**, **U-1**, **U-2**, **U-3**, **U-4** |
| 18 | `ui/src/components/wardroom/WardRoomChannelList.tsx` | C-1 | 3 failed, 32 passed (35) | **C-1** |
| 19 | `ui/src/components/wardroom/WardRoomChannelList.tsx` | C-1, C-8 | 4 failed, 31 passed (35) | **C-1**, **C-8** |
| 20 | `ui/src/store/useStore.ts` | C-12 | 1 failed, 34 passed (35) | **C-12** |

### Type check, the whole UI suite, the existing specs and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1176-bf-1177-bf-1178-the-hxi-batch-6-20261230` at `afe52fe1365068871290a1c8a9ff82f48997c3c4` (its `ui` subtree `0b45f77209c796feab644a191742c146a2b0678a`; against `origin/main` `55aac7794`, whose `ui` subtree is `a7156692f76f727d90be434b75484062dc2e5a63`, thirteen `ui/` paths differ). `npx tsc -b` there: exit 0 (20.2 s, peak 1,570 MB; the ledger `tsc-guarded.csv`, 23:40:20Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, after the start note on the coordination issue (`8237713279`) and each after a read of that issue (shards at 23:16:09Z, 23:24:12Z and 23:32:15Z; the commit charges read at their starts: 57.1%, 54.5% and 54.6%): **624 files, 7,679 passed and 1 skipped** (shard 1: 208 files and 2,396 passed, 473.6 s, peak 1,404 MB; shard 2: 208 files and 2,783 passed, 474.1 s, peak 1,269 MB; shard 3: 208 files and 2,500 passed and 1 skipped, 444.6 s, peak 1,478 MB). The base is that `ui` subtree `a7156692f76f`, on which the whole-suite run of the previous batch measured **621 files, 7,642 passed and 1 skipped**; this batch adds 3 files and 37 runs (BF-1176 4 runs in its new file, BF-1177 23 and BF-1178 10; the helper and the comment that two of the items change add no run), and 621 + 3 and 7,642 + 37 are the measured 624 and 7,679. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The existing browser specs** of the contract's section 12, run in the Playwright lab (its own `node_modules`; its `src`, `e2e` and the two configurations synchronised from the candidate's tree by `sync_lab_for_specs.ps1`, so that `e2e/_helpers.ts` is the tree's `51528F3524EE434DF1CF70911FD55B9308B3C2809F4DBCCA2C90565F77411EA7`) through the capped runner, in every project of the configuration (w390, w768, w1440 and w1920): `ad1202` "Communications Expand loads channels" (`e2e/ad1202-bridge-shell.spec.ts:507`): **4 passed** (the runner's log started 23:12:43Z by its name; Playwright's own line is `4 passed (18.9s)`); `ad1308s2` "a link typed into the address bar opens the room" (`e2e/ad1308s2-host.spec.ts:317`): **4 passed** (23:13:18Z by the log's name; `4 passed (22.6s)`). Both passed on the candidate, so the contract's rule that the same project runs on the base after a failure did not apply. The lab's own guarded helper was put back afterwards (sha256 `54D890846A44ACD34FA82D40656D9E4153009B3F6563B5FF3F46CA65B9F00E28`).

**The page (the probe in Chromium 148.0.7778.96, 2026-12-30; port 5272; the project `d1280`, the full App at 1280 x 800; every request answered by the probe's own stubs, the boot snapshot with no `ward_room_channels`, the Ward Room opened by the store's `openWardRoom()` without a channel; the lab's source made equal to each tree's by file count and SHA-1).** The probe was written by a `general-purpose` agent on `claude-sonnet-5.5` from the contract's section 12 and the lane's `bf1151-probe` files, and nothing was run by it; the orchestrator type-checked it (`npx tsc --noEmit -p tsconfig.bf1177-e2e.json`, a lab file; the first run, 20:48:52Z, showed type messages at the generic `judge<T>`, which the writer repaired with `expect.soft<unknown>`, and the second, 20:51:40Z, exit 0). The runs went through the orchestrator's runner on the base first (a scratch tree at `106281711`; the three rows' records start at 20:52:00Z, 20:52:03Z and 20:52:06Z) and then on the candidate (20:53:50Z), and, because the code review's repair changed the store, once more on the repaired candidate (22:51:33Z, 22:51:36Z and 22:51:40Z, the record's tree identity reading `useStore.ts` `21219BBF...`): **all three rows passed on all three runs, with no failed premise and no failed verdict, and no request was denied or escaped and the page raised no error.**

| Row | On the base | On the candidate |
|---|---|---|
| P-1 (docked; the channel read a 500, then two channels; the counts good; then on the candidate Retry and Escape) | no channel and no line | "Channels: Request failed. Retry the request." with Retry in view; after the click both channels are in view, no line, the first one chosen, the focus inside the panel; Escape closes the Ward Room |
| P-2 (docked; two channels; the counts a 500, then 3 for the first channel) | both channels, no count and no line | the same channels and "Unread counts: Request failed. Retry the request." with Retry in view above them; after the click 3 stands beside the first channel and no line |
| P-3 (as P-2, in a floating window of 720 x 640, without the click) | both channels, no line | the line and its Retry lie inside the 230 px channel pane, and both channels are in view |

Only Chromium was measured, and not against the real vessel. The evidence is in the lane's files (`chromium-bf1177`, the labels `bf1177-r1-base`, `bf1177-r1-cand` and `bf1177-r2-cand`).

### Review

- **Contract:** round 1 NOT READY (thirteen findings; repaired, recorded, refuted or removed as above), round 2 (a delta review by the same reviewer) NOT READY (four wording findings; repaired as revision 1b); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run.
- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`; nothing was run): **NOT READY with one P2, one P4 and `Size findings` 0.** The P2 (ordinary reach, found in the contract's own code, not a regression): two overlapping openings of the Ward Room, the older read succeeds and the newer read fails; `ReadOrder` keeps that later failure, so the channel list drew a failure line over channels that were held, and its Retry could not retry it, because the opening's guard (`wardRoomChannels.length === 0`) skips the read; the contract's own property 2 did not hold for that order of the ends. **Repaired in revision 1c** (the Architect wrote the hunks): the settle in `openWardRoom` is split, so that a good list is set together with its state and a failure is set only while the store holds no channel; one new control case (C-12, green on the base like C-3) and one new mutation row (row 20) make 23 runs and 20 rows; rows 7 and 8 keep only C-5 ['an older list']. The P4 (the test's teardown does not reset the module's read orders) was refuted by the orchestrator: the orders only count up, every comparison is relative, and the teardown drains every held request.
- **Code, round 2** (a delta review by the same reviewer; nothing was run): **READY, no finding, `Size findings` 0**, and the P4 was withdrawn. All six properties held: the final state of every order of the ends of two reads (eight orders) and of a read and a snapshot (four orders), none of which leaves a state that says a read runs when none does; the success path with one `set` for the channels and their state, and no `set` for a failure over held channels; the new case C-12 and its red and green states; the contract text (its sixteen hunks reconstruct revision 1c, all 20 rows have their `old` once, and the whole-suite arithmetic of 622 files and 7,665 passed for this change alone); and the scope.
- **The page probe** (lab files outside the repository, not committed) was not given a review of its own: the orchestrator type-checked it as above and read each row's record against the contract's result table; the staged diff of the code review did not include it.
- **Follow-ups** (by reading, to be filed on #2034 after the merge, after a search for duplicates): the two new rows of the contract's section 9 (unread counts that could not be read still count as none outside the channel list: the Bridge's "Ward Room" action counts 0 and the empty chat's greeting can say "All quiet", P4, ordinary reach, pre-existing; and an `unread` that is a list passes the counts check, P3, injected-only, not a regression) and the two rows to amend (F429, for the channel list's colour lookup of a `department` that is not text, and F424, for the two routes that answer 200 with nothing in them while the Ward Room is not running).
