# BF-1151 -- a Ward Room list that could not be read says so

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28 -- revision 1, the repair of contract review round 1. LL holds every list whose Retry runs until that read ends, also when he comes back to its channel and when the read throws (LL-1, W-16, W-17). An empty id is a malformed entry (RL-1, L-1, D-1). The network double rejects what is still held when a case ends (NW-1, TB-1). W-14 also looks at a failed read after an empty list. The rules, Limits and the texts of sections 11 and 12 name the denied answer, the availability envelope and the fresh list of a DM. Section 9 has two more rows and two corrected ones. P-5 scrolls a real DM feed. The new runs went from 40 to 45 and the mutation rows from 35 to 38. Revision 2, the repair of contract review round 2, changes texts and four comments (two in LL-1, two in ST-1) and no code. The PR text on an opened DM names the channel he is already in. Rule 1 says which availability envelope the model accepts. The Limits, DC-1 and the PR text say that a later failure does not bring back what a denied answer dropped. Two more injected-only conditions are recorded: two presses of Retry before the next render, and an empty id in the channel list. The Limit on changing words names only a failure line, and the Captain's second step allows for a list that was read again before he pressed. The runs, the mutation rows and the pairs stay at 45, 38 and 36. Revision 3, the repair of code review round 1 (one P2, a regression), changes LL-1 and adds D-4 and D-5 to TA-1 and rows 39 and 40 to the mutation table. A line's region takes the focus only when that line's own Retry had it. The runs go from 45 to 47 and the mutation rows from 38 to 40; the pairs stay at 36.

**Status:** revision 3, after code review round 1 (one P2, no size finding)
**Issue:** #2034 (F311, F321, F388). It stays open.
**Depends on:** BF-1148, BF-1149 and BF-1150 are built before this change, so the base is main after them. Of the three, only BF-1149 changes a file of this one: `ui/src/store/useStore.ts`, in other places (section 7). All of them change `DECISIONS.md` and `PROGRESS.md` and regenerate `docs/development/open-ads-report.md` and `docs/development/ad-ledger-snapshot.json`. The orchestrator merges `origin/main` into the branch before the gate, keeps all entries and regenerates the ledger.
**Tests:** 47 new runs in 2 new files. Two existing test files change: the network double gets a route and the end of held requests, the store mock three lines. None is retired.
**Tree of every anchor:** `9ad98d9eb54397b85a44de993900e0c9cf1b9bcf`, `HEAD:ui` = `28823d0ec75bf028728c99068febb0b48360a9b7`. Line numbers are those of this tree; they move in the built file.

## 0. Scope

Four lists of the HXI show a failed read as an empty list, or as another channel's list. After this change a list that could not be read says so, keeps its own earlier rows marked as old, and can be read again. Section 2 names the exceptions. UI only.

**Short names:** **RL** `ui/src/store/wardRoomLists.ts` (new); **LL** `ui/src/components/ui/ListReadLine.tsx` (new); **TH** `ui/src/components/bridge/useThreadActivity.ts` (new); **ST** `ui/src/store/useStore.ts`; **BS** `ui/src/components/bridge/BridgeSystem.tsx`; **FS** `ui/src/components/bridge/FullSystem.tsx`; **BC** `ui/src/components/bridge/BridgeCommunications.tsx`; **WR** `ui/src/components/wardroom/WardRoomPanel.tsx`; **WL** `ui/src/components/wardroom/WardRoomThreadList.tsx`; **NW** `ui/src/components/wardroom/__tests__/wardRoomNetwork.ts`; **MA** `ui/src/__tests__/WardRoomThreadList.multiAgent.test.tsx`.

**The lists:**

| List | Where | Read | Row |
|---|---|---|---|
| the vessel's latest threads | the Bridge's Communications station, THREADS | `GET /api/wardroom/activity?limit=10&sort=recent` | F311 |
| the same, longer | the System view, WARD ROOM THREADS | the same with `limit=25` | F311 |
| the DM channels | the Bridge's Communications settings, and the Ward Room's DM Log | `GET /api/wardroom/dms` | F321 |
| a channel's threads | the Ward Room | `GET /api/wardroom/channels/<id>/threads?limit=50&sort=recent` | F388 |

**Parts.** Part A is F311. Part B is F321 and F388. They are built together. If a review keeps one part from READY after round three, the other may land alone:

| | Without part B | Without part A |
|---|---|---|
| Left out | ST, BC, WR, WL, NW, MA, the second test file, the D-cases; in RL `WardRoomDmChannel`, `isDmChannelList`, `readDmChannels` and `ReadOrder` | TH, BS, FS, the L-cases |
| Runs | 19 (L-1 14, L-2 2, L-3 2, L-4 1), 3 pass on the base (L-2 twice, L-4) | 28 (D-cases 8, W-cases 20), 3 pass on the base (D-3, W-4, W-8) |
| Mutation rows that stay | 6, 8, 9, 11, 12, 16 to 20, 38 (11; 29 leave) | all but 6 and 16 to 20 (34; 6 leave) |
| Stays unrepaired | F321 and F388 | F311 |
| Probe rows left out | P-2, P-4, P-5, P-6 | P-1, P-3 |

In a reduced variant the texts of sections 11 and 12 name only the part that lands. The orchestrator asks the Architect for the reduced files before a Builder starts.

## 1. Problem

| Premise | Evidence |
|---|---|
| The Bridge reads its threads once, parses the body without looking at the status and swallows a rejection. It then says "No threads" | BS:180-196, 204 |
| The System view does the same and says "WARD ROOM THREADS (0)" | FS:84-103, 136 |
| The DM read takes only an OK answer and swallows everything else, so on a first failure the list stays empty | ST:2769-2777 |
| Two places then say "No DM activity yet." | BC:166; WR:27-33 |
| Choosing a channel sets the new channel first and swallows a failed read, so the previous channel's rows stand under the new name | ST:2664-2685 |
| An empty list after a failed read says "No threads yet" | WL:57-61 |
| The two thread-list reads have no guard on the channel, and none of the three store reads has one on their order. A late answer for a channel he left, or an older answer, overwrites the list on screen | ST:2674-2683, 2718-2727, 2771-2775. BF-1142's guard (ST:2691-2712) covers only the open thread |
| A DM pressed in the log opens only after its read has ended | ST:2765-2768 |
| None of these reads has a time limit | the five `fetch` calls above |

**What the routes answer** (`src/probos/routers/wardroom.py`):

| Route | Good answer | Error |
|---|---|---|
| `/dms` (`:145-172`) | a bare list | an unhandled exception becomes a 500 in plain text |
| `/channels/{id}/threads` (`:269-274`) | `{ threads }` | the same |
| `/activity` (`:424-456`) | `{ threads }` | the same |

None of the three asks for the crew-scope token, and none of the five requests of this change names an actor. A request of `/activity` with a visiting officer's `agent_id` can get a 403 (`src/probos/ward_room/service.py:416`, `src/probos/api.py:244-255`). Each route answers 200 with an empty list while the Ward Room is not running (`:148-149`, `:271-272`, `:435-436`). The page cannot tell that from a vessel without threads; it needs the vessel (section 9).

**Reach.** Ordinary: a vessel that restarts, does not answer or fails while one of these lists is read.

## 2. Solution

The HXI already has a model for a resource that is not ready: `ResourceState` with `readResource` and `failedResource` (`ui/src/utils/resourceState.ts`), and one view for it, `ResourceStatus` (`ui/src/components/ui/ResourceStatus.tsx`). The lists use both.

- **RL** reads a list and holds the rules of its state.
- **LL** shows the line with Retry.
- **TH** is the one read of the Bridge and the System view.
- **ST** keeps a read state beside each of its two lists.

### Rules

1. **A good read** is a 2xx answer whose body is the list: for threads an object with an array `threads` whose entries have a non-empty string `id`; for DM channels an array whose entries have a channel with a non-empty string `id` and a string `name`. Any other outcome is a failure:

   | Outcome | Line, after the list's label |
   |---|---|
   | no answer, no answer within 15 s (`RESOURCE_TIMEOUT_MS`), or a 503 | `Unavailable. Retry the request.` |
   | another HTTP error, a body that is not JSON, a body without the list, a malformed entry | `Request failed. Retry the request.` |
   | 401 or 403 | `Access denied. Request appropriate access.`, without Retry. None of the five requests of this change gets one today (section 1) |

   The table holds unless the shared model accepts an availability envelope in the answer: an object `availability` with a `state` it knows, a `code` and a `message` in its form, and a boolean `retryable` (`resourceState.ts:50-60`). An `availability` with only a `state` is not accepted. Except for a 401, 403, 404 or 410, the shared model reads that envelope before it looks at the status or at the list (`resourceState.ts:68-79`), and the envelope's state decides the line. `disabled` says `Disabled. Review configuration with the operator.`, without Retry. No answer of `routers/wardroom.py` carries an envelope.

2. **Where the line stands.** In the list's own place, in the flow of the page:

   | List | Place | Label |
   |---|---|---|
   | Bridge THREADS | above the rows | `Ward Room threads` |
   | System view | between the heading and the table. Until a read is good, the heading has no count and the table's header row is hidden | `Ward Room threads` |
   | Communications settings | under "DM Channels", which has no count until a read is good | `DM channels` |
   | DM Log | at its top, above the scrolled rows | `DM log` |
   | a channel's threads | between "# channel" and the scrolled rows | `Threads` |

3. **The empty words** ("No threads", "WARD ROOM THREADS (0)", "No DM activity yet.", "No threads yet") appear only after a good read of an empty list.
4. **The same list's earlier rows stay** after a failed read. The line adds `Stale: showing last successful result.`, or `Stale: last successful result was empty.` when that read was empty, and the time of that read. This is S1a-D4 of AD-1312: "A failed read keeps the previous projection, and the resource marks it stale." A denied answer is the exception, also for the failures after it (Limits).
5. **Another channel's rows go** when he chooses a channel, before the read. They are not an earlier reading of this channel's list, so S1a-D4 does not ask to keep them. Until the answer the list says `Threads: Loading.` A list of that channel that was read less than 30 s ago is still used without a read, as before (AD-613). Choosing the channel he is already in keeps its rows and its line.
6. **While a read runs.** A list without a finished read says `Loading.` A list that was read shows nothing during an ordinary refresh. A failure stays on screen until a read ends, so the DM log's read every 15 s does not hide it. This follows `fetchPresence` (ST:2132-2133).
7. **Read again.** Retry reads the list once more. From the next render on, a second press on the same line and list sends nothing while that read runs, also when he went to another channel and came back. Without a held good read the line says `Loading.` and Retry is gone. With one, also an empty one, Retry stays, and the line adds `Refreshing last successful result.` The hold ends when that read ends or throws. It belongs to the line on screen: a line that is mounted again starts without it. The lists of the Ward Room are also read by its events and by the DM log's 15 s timer, and those take the line down when they succeed. The Bridge's and the System view's thread lists are read when they mount and on Retry.
8. **Focus.** When Retry leaves while it has the focus, the line's region takes the focus, so Escape still reaches the surface around it. A line whose Retry did not have the focus does not move it. This also holds when two lines lose their Retry at once: the Communications settings and the DM Log show the same list and can be open together.
9. **Which answer counts.** In the store, the end of a read for a channel he has left is dropped. A list counts unless a newer list was taken. A failure counts unless a newer read has ended.
10. **A DM pressed in the log opens at once.** If its list has to be read, the list says `Loading.` A list that is still fresh is shown without a read, and the channel he is already in keeps its rows and its line (rule 5).
11. **The token.** The reads stay plain, as today. Whether these routes should ask for a token is F324.

### The order of events

| Order | Result | Shown by |
|---|---|---|
| he chooses a channel; its read runs, then ends | no rows and "Loading.", then its rows | W-2 |
| he chooses a second channel while the first read runs, and the first one ends | nothing of the first channel | W-3 |
| an older read fails after a newer one was good | the rows stay, no line | W-4 |
| an older read is good after a newer one was good | the newer rows stay | W-5, W-14 |
| an older read is good after a newer one failed | its rows show and the line goes | W-6 |
| the vessel never answers while the DM log keeps asking | "Unavailable" from the first time limit on | W-9 |
| a Retry still runs in a channel he left | it does not hold the line of the channel he is in | W-15 |
| he retried in two channels and comes back to the first, whose Retry still runs | "Loading." without Retry until that read ends, then Retry works again | W-16 |
| he returns to a channel whose list is still fresh, after a failure elsewhere | its rows, no line, no read | W-13 |

These cases use the real components and the real store; only `fetch` and, in W-9 and W-10, the timers are doubled. A browser is needed for what is drawn and for real focus (section 12), not for the order.

### Limits

- A failure line whose list still holds a good read, also an empty one, changes its words while a refresh runs. In the DM log that is every 15 s. A list whose last read was good, also an empty one, shows no line during an ordinary refresh (rule 6).
- An older answer is dropped when a newer list was taken, also when that was another channel's. His present channel then waits for its own read.
- An answer for a channel he has left is not kept for his return.
- After a denied answer (a 401, a 403, or an accepted envelope that says `unauthorized`) `failedResource` drops the held data (F167). The two lists of the store keep their rows without the stale mark. The thread lists of the Bridge and the System view draw the held data itself, so their rows go. A later failure does not bring the held data back, so it marks nothing as stale. A good read brings it back, and for a channel's threads also a return to the channel while its list is still fresh (rule 5). None of the five requests of this change gets such an answer today (section 1).
- One malformed entry makes the whole read a failure.
- The check of an entry covers what rule 1 names and nothing else. An entry whose other fields have a wrong type passes and can throw while it is drawn, for example `.slice()` on the `latest_thread.body` of a DM. It could before this change, too (section 9).
- With no channel chosen, the Ward Room's list says nothing. Before, it said "No threads yet".
- The 30 s of AD-613 now always count from the answer; for a chosen channel they counted from the request.
- The thread lists of the Bridge and the System view do not follow later events, as before.
- The Communications header still shows its count as 0 while the DM list was not read (section 9).
- Injected-only: Retry's guard reads the state of the last render. Two presses before the next render start two reads, and the end of either one ends the hold of that list (section 9).

### Rejected

| Option | Why not |
|---|---|
| `failedReadNote` with `sendWrite` (BF-1123) | no time limit, no mark for old rows, no Retry; it would be a second form for the same thing |
| `UnsentLine` | it belongs to the Ward Room's composers |
| clear the rows only when the read fails | the old channel's rows would stand under the new name while the read runs |
| clear a list's own rows on failure | reverses S1a-D4 |
| show an old cached list while its channel is read | a second meaning of "stale" for a short wait |
| show a failure only for the newest read | with steady events a vessel that does not answer would never be reported |
| cancel an older read when a newer one starts | steady events could keep every read from ending |
| a boolean like `wardRoomThreadReadFailed` | it cannot say why, or how old the rows are |
| a retry by itself | the timer and the events already read again; the two mounted lists have Retry |
| send the token here | a separate decision (F324) |

## 3. The change

Apply the blocks byte for byte, in this order. Each SEARCH occurs once in its file when it is applied.

**RL-1.** New file `ui/src/store/wardRoomLists.ts`:

```ts
/* BF-1151 (#2034 F311, F321, F388): the reads of the Ward Room's lists: the thread lists of the Bridge and of the System view,
 * the DM channels, and a channel's threads. A read fails on an error answer, on a body that is not the list, and when no answer
 * comes within `RESOURCE_TIMEOUT_MS`. The failure is kept beside the rows read before (AD-1312 S1a, S1a-D4); only an
 * `unauthorized` one drops them (`failedResource`, F167). So a list that could not be read does not look like an empty one. */
import {
  failedResource, loadingResource, readErrorStatus, readResource, type ReadFailure, type ResourceState,
} from '../utils/resourceState';
import type { WardRoomThread } from './types';

/** One entry of `GET /api/wardroom/dms`. */
export interface WardRoomDmChannel {
  channel: { id: string; name: string; description: string; created_at: number };
  latest_thread: any;
  thread_count: number;
  target_agent_id: string | null;
}

export type ListRead<Row> = ResourceState<Row[]>;

type Fields = Record<string, unknown>;
const isObject = (value: unknown): value is Fields => typeof value === 'object' && value !== null;
/** An empty id names nothing: the store does not read a channel without one. */
const isId = (value: unknown): value is string => typeof value === 'string' && value !== '';

function isThreadList(body: unknown): body is { threads: WardRoomThread[] } {
  return isObject(body) && Array.isArray(body.threads)
    && body.threads.every((thread) => isObject(thread) && isId(thread.id));
}

function isDmChannelList(body: unknown): body is WardRoomDmChannel[] {
  return Array.isArray(body) && body.every((entry) => (
    isObject(entry) && isObject(entry.channel) && isId(entry.channel.id) && typeof entry.channel.name === 'string'
  ));
}

/** Reads a list once. It never rejects: a failure comes back as its kind. */
async function readList<Body, Row>(
  url: string, holdsList: (body: unknown) => body is Body, rowsOf: (body: Body) => Row[],
): Promise<Row[] | ReadFailure> {
  try {
    return rowsOf(await readResource(url, holdsList));
  } catch (error) {
    return readErrorStatus(error);
  }
}

/** The activity feed and a channel's threads answer `{ threads }` (`routers/wardroom.py`). */
export const readThreads = (url: string): Promise<WardRoomThread[] | ReadFailure> =>
  readList(url, isThreadList, (body) => body.threads);

/** The DM channels are a bare list (`routers/wardroom.py`). */
export const readDmChannels = (): Promise<WardRoomDmChannel[] | ReadFailure> =>
  readList('/api/wardroom/dms', isDmChannelList, (channels) => channels);

/** The state of a list that was read. */
export function takenList<Row>(identity: string, rows: Row[], observedAt = Date.now()): ListRead<Row> {
  const status = rows.length === 0 ? 'empty' : 'ready';
  return { identity, status, data: rows, refreshing: false, stale: false, observedAt, lastSuccess: status, retryable: false };
}

/** The state while a read runs. A list whose read has ended before keeps its status, as `fetchPresence` does: an ordinary
 *  refresh shows nothing, and a failure stays on screen until a read ends. */
export function readingList<Row>(held: ListRead<Row>, identity: string): ListRead<Row> {
  if (held.identity !== identity || held.status === 'idle') return loadingResource(held, identity);
  return { ...held, refreshing: held.data !== null };
}

/** The state after a read ended: its rows, or its failure over what was read before. */
export function settledList<Row>(held: ListRead<Row>, outcome: Row[] | ReadFailure): ListRead<Row> {
  return typeof outcome === 'string' ? failedResource(held, outcome) : takenList(held.identity, outcome);
}

/** Numbers the reads of one list in the order they were asked for, because their answers can come in another order. */
export class ReadOrder {
  private asked = 0;
  private answered = 0;
  private taken = 0;

  next(): number {
    this.asked += 1;
    return this.asked;
  }

  /** Whether the end of `read` counts: a list unless a newer list was taken, a failure unless a newer read has ended. */
  counts(read: number, failed: boolean): boolean {
    if (read < (failed ? this.answered : this.taken)) return false;
    this.answered = Math.max(this.answered, read);
    if (!failed) this.taken = read;
    return true;
  }
}
```

**LL-1.** New file `ui/src/components/ui/ListReadLine.tsx`:

```tsx
import { useRef, useState } from 'react';
import { loadingResource, type ResourceState } from '../../utils/resourceState';
import { ResourceStatus } from './ResourceStatus';
import { useFocusReturnOnClose } from './overlay';

/** BF-1151 (#2034): the line of a list whose first read runs or whose last read failed, with Retry when it can be read again.
 *  A list that was read shows no line: an empty one keeps the words of its own surface. From the next render on, a second
 *  press sends nothing while his Retry runs. When Retry goes with the focus on it, this region takes the focus, so Escape
 *  still reaches the surface around it. */
export function ListReadLine({ label, read, onRetry }: {
  label: string;
  read: ResourceState<unknown>;
  onRetry: () => void | Promise<void>;
}): React.JSX.Element {
  const region = useRef<HTMLDivElement>(null);
  // The identities of the lists whose Retry runs: he can press it in one channel and then in another. A press does nothing
  // when the last render has its list in here. So only two presses before the next render put a list in it twice, and then
  // the end of either read takes out both. The end of a Retry never takes out another list.
  const [retried, setRetried] = useState<readonly string[]>([]);
  const running = retried.includes(read.identity);
  // Without a held good read the failure would stand there unchanged while his Retry runs.
  const shown = running && read.retryable && read.data === null ? loadingResource(read, read.identity) : read;
  // Read in the render: a Retry that this render takes off is still on the page then. Once it is gone the focus is on the body,
  // and nothing tells whose Retry had it when several lines lose theirs together.
  const focusHere = region.current?.contains(document.activeElement) ?? false;
  useFocusReturnOnClose(shown.retryable, () => (focusHere ? region.current : null));

  const retry = async (): Promise<void> => {
    if (running) return;
    setRetried((now) => [...now, read.identity]);
    try {
      await onRetry();
    } catch (error) { // the reads of the lists do not throw; one that does must not hold the line
      console.warn('BF-1151: the read after Retry threw:', label, error);
    }
    setRetried((now) => now.filter((identity) => identity !== read.identity));
  };

  return (
    <div ref={region} tabIndex={-1} style={{ outline: 'none', flexShrink: 0 }}>
      {shown.status !== 'empty' && <ResourceStatus label={label} state={shown} onRetry={() => { void retry(); }} />}
    </div>
  );
}
```

**TH-1.** New file `ui/src/components/bridge/useThreadActivity.ts`:

```ts
/* BF-1151 (#2034 F311): the thread list of the Bridge and of the System view. Each surface reads the vessel's latest threads
 * when it mounts, and again on Retry. */
import { useCallback, useEffect, useState } from 'react';
import type { WardRoomThread } from '../../store/types';
import { readThreads, readingList, settledList, type ListRead } from '../../store/wardRoomLists';
import { idleResource } from '../../utils/resourceState';
import { useThreadLocks } from './useThreadLocks';

export function useThreadActivity(limit: number): ReturnType<typeof useThreadLocks> & {
  list: ListRead<WardRoomThread>;
  threads: WardRoomThread[];
  readAgain: () => Promise<void>;
} {
  const [list, setList] = useState<ListRead<WardRoomThread>>(() => idleResource<WardRoomThread[]>());

  const readAgain = useCallback(async (): Promise<void> => {
    setList((held) => readingList(held, 'activity'));
    const outcome = await readThreads(`/api/wardroom/activity?limit=${limit}&sort=recent`);
    setList((held) => settledList(held, outcome));
  }, [limit]);

  useEffect(() => { void readAgain(); }, [readAgain]);

  // BF-1121 (#2034 F39): the row changes when the vessel's answer says so; any other answer shows under the row.
  const { lockOf, toggleLock } = useThreadLocks((threadId, locked) => {
    setList((held) => ({
      ...held,
      data: held.data?.map((thread) => (thread.id === threadId ? { ...thread, locked } : thread)) ?? null,
    }));
  });

  return { list, threads: list.data ?? [], readAgain, lockOf, toggleLock };
}
```

**BS-1.** `ui/src/components/bridge/BridgeSystem.tsx`, five pairs:

```
<<<<<<< SEARCH
import { useState, useEffect, useCallback } from 'react';
=======
import { useState } from 'react';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
import { Input } from '../ui/Input';
=======
import { Input } from '../ui/Input';
import { ListReadLine } from '../ui/ListReadLine';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
import { useThreadLocks } from './useThreadLocks';
=======
import { useThreadActivity } from './useThreadActivity';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
interface ThreadSummary {
  id: string;
  title: string;
  author_callsign: string;
  locked: boolean;
  reply_count: number;
  channel_name: string;
}

/* ── Service Status List ── */
=======
/* ── Service Status List ── */
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const [threads, setThreads] = useState<ThreadSummary[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchThreads = useCallback(async () => {
    try {
      const res = await fetch('/api/wardroom/activity?limit=10&sort=recent');
      const data = await res.json();
      setThreads((data.threads || []).map((t: any) => ({
        id: t.id,
        title: t.title,
        author_callsign: t.author_callsign || t.author_id,
        locked: t.locked,
        reply_count: t.reply_count,
        channel_name: t.channel_name || '',
      })));
    } catch { /* swallow */ }
    setLoading(false);
  }, []);

  useEffect(() => { fetchThreads(); }, [fetchThreads]);

  // BF-1121 (#2034 F39): the row changes when the vessel's answer says so; any other answer shows under the row.
  const { lockOf, toggleLock } = useThreadLocks((threadId, locked) => {
    setThreads(prev => prev.map(t => (t.id === threadId ? { ...t, locked } : t)));
  });

  if (loading) return <div style={{ fontSize: 9, color: '#555' }}>Loading...</div>;
  if (threads.length === 0) return <div style={{ fontSize: 9, color: '#555', fontStyle: 'italic' }}>No threads</div>;

  return (
    <div>
      {threads.map(t => (
=======
  const { list, threads, readAgain, lockOf, toggleLock } = useThreadActivity(10);

  return (
    <div>
      <ListReadLine label="Ward Room threads" read={list} onRetry={readAgain} />
      {list.status === 'empty' && <div style={{ fontSize: 9, color: '#555', fontStyle: 'italic' }}>No threads</div>}
      {threads.map(t => (
>>>>>>> REPLACE
```

**FS-1.** `ui/src/components/bridge/FullSystem.tsx`, seven pairs:

```
<<<<<<< SEARCH
import { useState, useEffect, useCallback } from 'react';
=======
import { useState } from 'react';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
import { useThreadLocks } from './useThreadLocks';
=======
import { useThreadActivity } from './useThreadActivity';
import { ListReadLine } from '../ui/ListReadLine';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
interface ThreadSummary {
  id: string;
  title: string;
  author_callsign: string;
  locked: boolean;
  pinned: boolean;
  reply_count: number;
  channel_name: string;
  thread_mode: string;
  created_at: number;
}

const STATUS_COLORS: Record<string, string> = {
=======
const STATUS_COLORS: Record<string, string> = {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const [threads, setThreads] = useState<ThreadSummary[]>([]);
  const [loading, setLoading] = useState(true);

  const fetchThreads = useCallback(async () => {
    try {
      const res = await fetch('/api/wardroom/activity?limit=25&sort=recent');
      const data = await res.json();
      setThreads((data.threads || []).map((t: any) => ({
        id: t.id,
        title: t.title,
        author_callsign: t.author_callsign || t.author_id,
        locked: t.locked,
        pinned: t.pinned || false,
        reply_count: t.reply_count || 0,
        channel_name: t.channel_name || '',
        thread_mode: t.thread_mode || 'discuss',
        created_at: t.created_at || 0,
      })));
    } catch { /* swallow */ }
    setLoading(false);
  }, []);

  useEffect(() => { fetchThreads(); }, [fetchThreads]);

  // BF-1121 (#2034 F39): the row changes when the vessel's answer says so; any other answer shows under the row.
  const { lockOf, toggleLock } = useThreadLocks((threadId, locked) => {
    setThreads(prev => prev.map(t => (t.id === threadId ? { ...t, locked } : t)));
  });
=======
  const { list, threads, readAgain, lockOf, toggleLock } = useThreadActivity(25);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  if (loading) return <div style={{ fontSize: 10, color: '#555' }}>Loading threads...</div>;

  return (
=======
  return (
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        WARD ROOM THREADS ({threads.length})
      </div>
      <div style={{
        display: 'grid',
=======
        WARD ROOM THREADS{list.data !== null && ` (${threads.length})`}
      </div>
      <ListReadLine label="Ward Room threads" read={list} onRetry={readAgain} />
      <div style={{
        display: list.data !== null ? 'grid' : 'none',
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
            }}>{t.author_callsign}</div>
=======
            }}>{t.author_callsign || t.author_id}</div>
>>>>>>> REPLACE
```

**BC-1.** `ui/src/components/bridge/BridgeCommunications.tsx`, three pairs:

```
<<<<<<< SEARCH
import { Input } from '../ui/Input';
=======
import { Input } from '../ui/Input';
import { ListReadLine } from '../ui/ListReadLine';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const refreshDms = useStore(s => s.refreshWardRoomDmChannels);
=======
  const refreshDms = useStore(s => s.refreshWardRoomDmChannels);
  const dmRead = useStore(s => s.wardRoomDmRead);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
        <span style={labelStyle}>DM Channels ({dmChannels.length})</span>
        {dmChannels.length === 0 ? (
          <div style={{ color: '#6a6a7a', fontSize: 11 }}>No DM activity yet.</div>
        ) : (
          <div style={{ maxHeight: 150, overflowY: 'auto' }}>
=======
        <span style={labelStyle}>DM Channels{dmRead.data !== null && ` (${dmChannels.length})`}</span>
        {/* BF-1151 (#2034 F321): a list that could not be read says so. */}
        <ListReadLine label="DM channels" read={dmRead} onRetry={refreshDms} />
        {dmRead.status === 'empty' && <div style={{ color: '#6a6a7a', fontSize: 11 }}>No DM activity yet.</div>}
        {dmChannels.length > 0 && (
          <div style={{ maxHeight: 150, overflowY: 'auto' }}>
>>>>>>> REPLACE
```

**WR-1.** `ui/src/components/wardroom/WardRoomPanel.tsx`, two pairs:

```
<<<<<<< SEARCH
import { IconButton } from '../ui/IconButton';
=======
import { IconButton } from '../ui/IconButton';
import { ListReadLine } from '../ui/ListReadLine';
import type { WardRoomDmChannel } from '../../store/wardRoomLists';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
/** AD-485/BF-054/BF-080: DM Activity Log — chronological feed with navigation */
function DmActivityLog() {
  const dmChannels = useStore(s => s.wardRoomDmChannels);
  const refresh = useStore(s => s.refreshWardRoomDmChannels);
  const selectDm = useStore(s => s.selectDmChannel);
  const isOpen = useStore(s => s.wardRoomOpen);

  // BF-054 / AD-613: auto-refresh only when DM tab is visible AND panel is open
  useEffect(() => {
    if (!isOpen) return;
    refresh();
    const interval = setInterval(refresh, 15000);
    return () => clearInterval(interval);
  }, [refresh, isOpen]);

  if (dmChannels.length === 0) {
    return (
      <div style={{ padding: '16px', color: '#8888a0', fontSize: 11, textAlign: 'center' }}>
        No DM activity yet. Crew members can initiate direct messages with each other.
      </div>
    );
  }

  // Flatten all threads from all DM channels into a chronological feed
=======
/** AD-485/BF-054/BF-080: DM Activity Log — chronological feed with navigation. BF-1151 (#2034 F321): above it, the line of a
 *  list that is read for the first time or could not be read. */
function DmActivityLog() {
  const dmChannels = useStore(s => s.wardRoomDmChannels);
  const read = useStore(s => s.wardRoomDmRead);
  const refresh = useStore(s => s.refreshWardRoomDmChannels);
  const isOpen = useStore(s => s.wardRoomOpen);

  // BF-054 / AD-613: auto-refresh only when DM tab is visible AND panel is open
  useEffect(() => {
    if (!isOpen) return;
    refresh();
    const interval = setInterval(refresh, 15000);
    return () => clearInterval(interval);
  }, [refresh, isOpen]);

  return (
    <>
      <ListReadLine label="DM log" read={read} onRetry={refresh} />
      {read.status === 'empty' && (
        <div style={{ padding: '16px', color: '#8888a0', fontSize: 11, textAlign: 'center' }}>
          No DM activity yet. Crew members can initiate direct messages with each other.
        </div>
      )}
      {dmChannels.length > 0 && <DmFeed dmChannels={dmChannels} />}
    </>
  );
}

function DmFeed({ dmChannels }: { dmChannels: WardRoomDmChannel[] }) {
  const selectDm = useStore(s => s.selectDmChannel);

  // Flatten all threads from all DM channels into a chronological feed
>>>>>>> REPLACE
```

**WL-1.** `ui/src/components/wardroom/WardRoomThreadList.tsx`, three pairs:

```
<<<<<<< SEARCH
import { UnsentLine } from './UnsentLine';
=======
import { ListReadLine } from '../ui/ListReadLine';
import { UnsentLine } from './UnsentLine';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  const threads = useStore(s => s.wardRoomThreads);
=======
  const threads = useStore(s => s.wardRoomThreads);
  const read = useStore(s => s.wardRoomThreadsRead);
  const readAgain = useStore(s => s.refreshWardRoomThreads);
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
      <div style={{ flex: 1, overflowY: 'auto' }}>
        {threads.length === 0 && (
=======
      {/* BF-1151 (#2034 F388): above the scrolled rows, so scrolling them does not move it away. */}
      <ListReadLine label="Threads" read={read} onRetry={readAgain} />
      <div style={{ flex: 1, overflowY: 'auto' }}>
        {read.status === 'empty' && (
>>>>>>> REPLACE
```

**ST-1.** `ui/src/store/useStore.ts`, twelve pairs:

```
<<<<<<< SEARCH
import type { ResourceState, ResourcePoll } from '../utils/resourceState';
=======
import type { ResourceState, ResourcePoll } from '../utils/resourceState';
import { ReadOrder, readDmChannels, readThreads, readingList, settledList, takenList } from './wardRoomLists';
import type { ListRead, WardRoomDmChannel } from './wardRoomLists';
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  wardRoomThreads: WardRoomThread[];
=======
  wardRoomThreads: WardRoomThread[];
  // BF-1151 (#2034): how the read of the active channel's list stands. A failed read leaves the rows and marks them old. A
  // denied one leaves them without the mark, also when a later read fails, until a good list is held again (F167).
  wardRoomThreadsRead: ListRead<WardRoomThread>;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  wardRoomDmChannels: { channel: { id: string; name: string; description: string; created_at: number }; latest_thread: any; thread_count: number; target_agent_id: string | null }[];
=======
  wardRoomDmChannels: WardRoomDmChannel[];
  wardRoomDmRead: ListRead<WardRoomDmChannel>; // BF-1151 (#2034): the same for the DM channels
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  refreshWardRoomThreads: () => void;
=======
  refreshWardRoomThreads: () => void | Promise<void>;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  refreshWardRoomDmChannels: () => void;
=======
  refreshWardRoomDmChannels: () => void | Promise<void>;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
function _scheduleWardRoomRefresh(store: any) {
=======
// BF-1151 (#2034): the order of the reads of the active channel's thread list, and of the DM channels.
const _threadListReads = new ReadOrder();
const _dmListReads = new ReadOrder();

function _scheduleWardRoomRefresh(store: any) {
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  wardRoomThreads: [],
=======
  wardRoomThreads: [],
  wardRoomThreadsRead: idleResource(),
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  wardRoomDmChannels: [],
=======
  wardRoomDmChannels: [],
  wardRoomDmRead: idleResource(),
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  selectWardRoomChannel: async (channelId: string) => {
    set({ wardRoomActiveChannel: channelId, wardRoomActiveThread: null, wardRoomThreadDetail: null });
    // AD-613: Check cache first — use cached data if fresh (<30s)
    const cached = get()._wardRoomThreadCache.get(channelId);
    const now = Date.now();
    if (cached && (now - cached.fetchedAt) < 30_000) {
      set({ wardRoomThreads: cached.threads });
      return;
    }
    try {
      const resp = await fetch(`/api/wardroom/channels/${channelId}/threads?limit=50&sort=recent`);
      if (resp.ok) {
        const data = await resp.json();
        const threads = data.threads || [];
        set({ wardRoomThreads: threads });
        // AD-613: Update cache
        const cache = new Map(get()._wardRoomThreadCache);
        cache.set(channelId, { threads, fetchedAt: now });
        set({ _wardRoomThreadCache: cache });
      }
    } catch { /* swallow */ }
  },
=======
  selectWardRoomChannel: async (channelId: string) => {
    // AD-613: a list read less than 30 s ago is used as it is.
    const cached = get()._wardRoomThreadCache.get(channelId);
    const fresh = cached && Date.now() - cached.fetchedAt < 30_000 ? cached : null;
    const moved = get().wardRoomActiveChannel !== channelId;
    set({
      wardRoomActiveChannel: channelId, wardRoomActiveThread: null, wardRoomThreadDetail: null,
      // BF-1151 (#2034 F388): the list on screen belongs to the channel he leaves. In the channel he is already in, the rows
      // and a line about a failed read stay.
      ...(moved ? {
        wardRoomThreads: fresh?.threads ?? [],
        wardRoomThreadsRead: fresh ? takenList(channelId, fresh.threads, fresh.fetchedAt) : idleResource<WardRoomThread[]>(channelId),
      } : {}),
    });
    if (!fresh) await get().refreshWardRoomThreads();
  },
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  refreshWardRoomThreads: async () => {
    const channelId = get().wardRoomActiveChannel;
    if (!channelId) return;
    try {
      const resp = await fetch(`/api/wardroom/channels/${channelId}/threads?limit=50&sort=recent`);
      if (resp.ok) {
        const data = await resp.json();
        const threads = data.threads || [];
        set({ wardRoomThreads: threads });
        // AD-613: Update cache for current channel
        const cache = new Map(get()._wardRoomThreadCache);
        cache.set(channelId, { threads, fetchedAt: Date.now() });
        set({ _wardRoomThreadCache: cache });
      }
    } catch { /* swallow */ }
  },
=======
  refreshWardRoomThreads: async () => {
    const channelId = get().wardRoomActiveChannel;
    if (!channelId) return;
    const read = _threadListReads.next();
    set({ wardRoomThreadsRead: readingList(get().wardRoomThreadsRead, channelId) });
    const outcome = await readThreads(`/api/wardroom/channels/${channelId}/threads?limit=50&sort=recent`);
    if (get().wardRoomActiveChannel !== channelId) return; // BF-1151: he left it while it was read
    if (!_threadListReads.counts(read, typeof outcome === 'string')) return;
    const wardRoomThreadsRead = settledList(get().wardRoomThreadsRead, outcome);
    if (typeof outcome === 'string') {
      set({ wardRoomThreadsRead }); // the rows read before stay (S1a-D4)
      return;
    }
    // AD-613: Update cache for current channel
    const cache = new Map(get()._wardRoomThreadCache);
    cache.set(channelId, { threads: outcome, fetchedAt: Date.now() });
    set({ wardRoomThreads: outcome, wardRoomThreadsRead, _wardRoomThreadCache: cache });
  },
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
    await get().selectWardRoomChannel(channelId);
    set({ wardRoomView: 'dm-detail' as const });
=======
    const read = get().selectWardRoomChannel(channelId);
    set({ wardRoomView: 'dm-detail' as const }); // BF-1151: at once, not after the read
    await read;
>>>>>>> REPLACE
```

```
<<<<<<< SEARCH
  refreshWardRoomDmChannels: async () => {
    try {
      const resp = await fetch('/api/wardroom/dms');
      if (resp.ok) {
        const data = await resp.json();
        set({ wardRoomDmChannels: data || [] });
      }
    } catch { /* swallow */ }
  },
=======
  refreshWardRoomDmChannels: async () => {
    const read = _dmListReads.next();
    set({ wardRoomDmRead: readingList(get().wardRoomDmRead, 'dms') });
    const outcome = await readDmChannels();
    if (!_dmListReads.counts(read, typeof outcome === 'string')) return;
    set({
      wardRoomDmRead: settledList(get().wardRoomDmRead, outcome),
      ...(typeof outcome === 'string' ? {} : { wardRoomDmChannels: outcome }),
    });
  },
>>>>>>> REPLACE
```

**NW-1.** `ui/src/components/wardroom/__tests__/wardRoomNetwork.ts`, two pairs: the thread list of the DM channel, and the end of the requests that a case still holds. Both only add. It belongs to M1:

```
<<<<<<< SEARCH
  ['GET /api/wardroom/dms', dmChannels],
=======
  [`GET /api/wardroom/channels/${DM}/threads`, usualList],
  ['GET /api/wardroom/dms', dmChannels],
>>>>>>> REPLACE

<<<<<<< SEARCH
  private answer(input: string, init?: RequestInit): Promise<Response> {
=======
  /** How many requests are still held. */
  get holding(): number {
    return this.held.length;
  }

  /** The end of a case: rejects every request that is still held, so that no read of it ends in a later case. */
  async dispose(): Promise<void> {
    this.plans.clear(); // nothing that is asked from here on is held
    for (const entry of this.held.splice(0)) entry.settle('reject');
    await flush();
  }

  private answer(input: string, init?: RequestInit): Promise<Response> {
>>>>>>> REPLACE
```

**MA-1.** `ui/src/__tests__/WardRoomThreadList.multiAgent.test.tsx`, the new field of its store mock:

```
<<<<<<< SEARCH
    wardRoomActiveChannel: 'ch1',
=======
    wardRoomActiveChannel: 'ch1',
    wardRoomThreadsRead: { // BF-1151: how the read of the list stands
      identity: 'ch1', status: 'ready', data: [], refreshing: false, stale: false, observedAt: 0, lastSuccess: 'ready', retryable: false,
    },
>>>>>>> REPLACE
```

## 4. Tests

Two new files. Both mount the real components on the real store. Only `fetch` is doubled, the timers in L-3, W-9 and W-10, and in W-17 one action of the store and `console.warn`. Each double lists its routes, and a case fails when anything else was requested. A case of TB-1 ends, also after a failed assertion, with every held request rejected before the timers, `fetch` and the store go back.

| Case | What it asserts | On the tree before this change |
|---|---|---|
| L-1 (14) | Bridge and System view, each with a 500, a 503, no answer, a body that is not JSON, a body without the list, a null thread, a thread with an empty id: the line, not the empty words; Retry reads once more and brings the row, the line goes and the focus is not lost | fails: no line |
| L-2 (2, guard) | an empty list keeps the surface's own words, no line | passes |
| L-3 (2) | a vessel that never answers: "Loading.", then "Unavailable" at the time limit; Retry shows "Loading." without a Retry control | fails: no line |
| L-4 (guard) | the System view names an author without a callsign by the id | passes |
| D-1 (4) | Communications: a 500, no answer, an entry without a channel, a channel with an empty id: the line, no count, not the empty words; Retry brings the list | fails: no line |
| D-2 | a failed second read keeps the rows and marks them old; a good one takes the line down | fails: no line |
| D-3 (guard) | an empty DM list: "(0)" and the empty words, no line | passes |
| D-4 | a good read that he did not ask for takes the line and its Retry away while the focus is on the page's body: the focus stays there | fails: no line |
| D-5 | Communications and the Ward Room's DM log together, one failed list, the focus on the log's Retry: a good read takes both lines away and the focus is in the log's region | fails: no line |
| W-1 (3) | he chooses a channel whose read is an error, unanswered, or without the list: the line, no rows, not the empty words; Retry brings its list and the focus stays in the panel | fails: no line |
| W-2 | between the choice and the answer: no rows, "Loading.", not the empty words | fails: the old channel's rows |
| W-3 (2) | the list, or the failure, of a channel he left does not reach the one he chose after it | fails: the old channel's rows |
| W-4 (guard) | an older read fails after a newer good one: the rows stay, no line | passes |
| W-5 | an older list after a newer one: the newer stays | fails: the older rows |
| W-6 | an older list after a newer failure: it shows and the line goes | fails: no line |
| W-7 | an ordinary refresh shows nothing; when it fails the rows stay and are marked old; the next good one takes the line down | fails: no line |
| W-8 (guard) | an empty channel says "No threads yet", no line | passes |
| W-9 | DM log, a vessel that never answers, with an event's read in between: "Loading.", then "Unavailable" at 15 s, still there after the 15 s timer asked again | fails: the empty words |
| W-10 | DM log: a failed first read says so; the next timed read brings the conversations | fails: no line |
| W-11 | DM log with rows: a failure marks them old; a second press of Retry sends nothing; the good answer takes the line down and the focus stays in the panel | fails: no line |
| W-12 | a DM pressed in the log opens at once and says "Loading." | fails: the log is still there |
| W-13 | choosing the same channel keeps its line and sends nothing; back from a channel that failed, a fresh list shows without a line or a read | fails: no line |
| W-14 | an older DM list after a newer one stays away; a failed read after the empty list says that the last result was empty, without the empty words, and Retry stays while it runs | fails: the older rows |
| W-15 | a Retry that still runs in a channel he left does not hold this channel's line, and its end does not end the Retry here | fails: no line |
| W-16 | after a Retry in two channels, back in the first, whose Retry still runs: "Loading." without Retry; when that read ends, the failure and a Retry that works | fails: no line |
| W-17 | a Retry whose read throws lets go of the line, and the next press reads the list | fails: no line |

47 runs: 27 in TA-1, 20 in TB-1. On the base 41 fail and 6 pass (L-2 twice, L-4, D-3, W-4, W-8).

**TA-1.** New file `ui/src/components/bridge/__tests__/threadLists.readFailed.bf1151.test.tsx`:

```tsx
/** BF-1151 (#2034 F311, F321): the thread lists of the Bridge and of the System view, and the DM channels of the Communications
 * settings, say when they could not be read. The components and the store are real. `fetch` is doubled: READS and LISTS name
 * its routes, each read of a list takes the next answer lined up, and any other request fails the case. */
import type { ReactElement } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';

import { BridgeCommunications } from '../BridgeCommunications';
import { BridgeThreads } from '../BridgeSystem';
import { FullSystem } from '../FullSystem';
import { WardRoomPanel } from '../../wardroom/WardRoomPanel';
import { useStore } from '../../../store/useStore';
import type { WardRoomThread } from '../../../store/types';
import { RESOURCE_TIMEOUT_MS } from '../../../utils/resourceState';

interface Answer { ok: boolean; status: number; json: () => Promise<unknown> }
type Reply = () => Promise<Answer>;

const answer = (body: unknown, status = 200): Reply => () =>
  Promise.resolve({ ok: status >= 200 && status < 300, status, json: () => Promise.resolve(body) });
/** An answer whose body is not JSON, as an unhandled error of the vessel is. */
const plain = (status: number): Reply => () =>
  Promise.resolve({ ok: status >= 200 && status < 300, status, json: () => Promise.reject(new SyntaxError('not JSON')) });
const noAnswer: Reply = () => Promise.reject(new TypeError('Failed to fetch'));
const never: Reply = () => new Promise<Answer>(() => {});

const FAILED = 'Request failed. Retry the request.';
const UNAVAILABLE = 'Unavailable. Retry the request.';
const ACTIVITY = (limit: number): string => `/api/wardroom/activity?limit=${limit}&sort=recent`;
const DMS = '/api/wardroom/dms';

// Each route answers with the same object every time. The System view's DesktopConsole reads its status again whenever it gets a
// new object, a defect of its own that no case here is about.
const READS = new Map<string, unknown>([
  ['/api/system/services', { services: [] }],
  ['/api/system/communications/settings', { dm_min_rank: 'ensign', recreation_min_rank: 'ensign' }],
  ['/api/desktop/status', {
    enabled: false, active: false, tray: { active: false, autostart: false }, hotkey: { active: false, binding: '' },
    notifications: { active: false, timeout_sec: 0 }, quiet_hours: { start: '', end: '' }, autostart_enabled: false,
    lock: { name: '', present: false },
  }],
]);
const LISTS = new Set([ACTIVITY(10), ACTIVITY(25), DMS]);

const THREAD: WardRoomThread = {
  id: 't-hull', channel_id: 'c-eng', author_id: 'crew-0042', title: 'Hull review', body: '', created_at: 0, last_activity: 0,
  pinned: false, locked: false, thread_mode: 'discuss', max_responders: 0, reply_count: 2, net_score: 0, author_callsign: '',
  channel_name: 'engineering',
};
const DM_ENTRY = {
  channel: { id: 'dm-1', name: 'dm-captain-aria', description: 'Aria', created_at: 0 },
  latest_thread: null, thread_count: 1, target_agent_id: null,
};

let asked: string[] = [];
let replies: Reply[] = [];
let unexpected: string[] = [];

beforeEach(() => {
  asked = [];
  replies = [];
  unexpected = [];
  vi.stubGlobal('fetch', (input: RequestInfo | URL): Promise<Answer> => {
    const url = String(input);
    if (READS.has(url)) return answer(READS.get(url))();
    if (!LISTS.has(url)) {
      unexpected.push(url);
      return answer({ detail: 'Not Found' }, 404)();
    }
    asked.push(url);
    const reply = replies.shift();
    if (reply) return reply();
    unexpected.push(`${url}, with no answer lined up`);
    return noAnswer();
  });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  useStore.setState(useStore.getInitialState(), true);
  expect(unexpected).toEqual([]);
});

/** Lets every answer that is ready be handled. It uses no timer. */
async function flush(): Promise<void> {
  await act(async () => { for (let i = 0; i < 60; i += 1) await Promise.resolve(); });
}

async function show(ui: ReactElement): Promise<void> {
  render(ui);
  await flush();
}

const page = (): string => document.body.textContent ?? '';
const line = (list: string): string | null => screen.queryByRole('status', { name: `${list} status` })?.textContent ?? null;

async function pressRetry(list: string): Promise<void> {
  const retry = screen.getByRole('button', { name: `Retry ${list}` });
  act(() => { retry.focus(); });
  fireEvent.click(retry);
  await flush();
}

async function readDms(): Promise<void> {
  await act(async () => { await useStore.getState().refreshWardRoomDmChannels(); });
}

const THREADS = 'Ward Room threads';
const SURFACES = [
  { surface: 'Bridge', url: ACTIVITY(10), mount: () => <BridgeThreads />, empty: 'No threads' },
  { surface: 'System', url: ACTIVITY(25), mount: () => <FullSystem />, empty: 'WARD ROOM THREADS (0)' },
];
const THREAD_FAILURES: { what: string; reply: Reply; words: string }[] = [
  { what: 'an error (500)', reply: plain(500), words: FAILED },
  { what: 'an error (503)', reply: plain(503), words: UNAVAILABLE },
  { what: 'no answer', reply: noAnswer, words: UNAVAILABLE },
  { what: 'a body that is not JSON', reply: plain(200), words: FAILED },
  { what: 'a body without the list', reply: answer({}), words: FAILED },
  { what: 'a thread that is null', reply: answer({ threads: [null] }), words: FAILED },
  { what: 'a thread with an empty id', reply: answer({ threads: [{ ...THREAD, id: '' }] }), words: FAILED },
];

describe('BF-1151 the thread lists of the Bridge and of the System view', () => {
  it.each(SURFACES.flatMap((surface) => THREAD_FAILURES.map((failure) => ({ ...surface, ...failure }))))(
    'L-1 $surface, $what: the list says so, and Retry reads it',
    async ({ url, mount, empty, reply, words }) => {
      replies.push(reply, answer({ threads: [THREAD] }));
      await show(mount());
      expect(line(THREADS)).toBe(`${THREADS}: ${words}`);
      expect(page()).not.toContain(empty);

      await pressRetry(THREADS);
      expect(page()).toContain('Hull review');
      expect(line(THREADS)).toBeNull();
      expect(document.activeElement).not.toBe(document.body);
      expect(asked).toEqual([url, url]);
    },
  );

  it.each(SURFACES)('L-2 $surface: an empty list keeps its own words', async ({ mount, empty }) => {
    replies.push(answer({ threads: [] }));
    await show(mount());
    expect(page()).toContain(empty);
    expect(line(THREADS)).toBeNull();
  });

  it.each(SURFACES)('L-3 $surface: a vessel that never answers is reported at the time limit', async ({ url, mount, empty }) => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
    replies.push(never, never);
    await show(mount());
    expect(line(THREADS)).toBe(`${THREADS}: Loading.`);
    expect(page()).not.toContain(empty);

    await act(async () => { await vi.advanceTimersByTimeAsync(RESOURCE_TIMEOUT_MS); });
    expect(line(THREADS)).toBe(`${THREADS}: ${UNAVAILABLE}`);

    await pressRetry(THREADS);
    expect(line(THREADS)).toBe(`${THREADS}: Loading.`);
    expect(screen.queryByRole('button', { name: `Retry ${THREADS}` })).toBeNull();
    expect(asked).toEqual([url, url]);
  });

  it('L-4 the System view names an author without a callsign by the id', async () => {
    replies.push(answer({ threads: [THREAD] }));
    await show(<FullSystem />);
    expect(page()).toContain('crew-0042');
  });
});

describe('BF-1151 the DM channels of the Communications settings', () => {
  it.each<{ what: string; reply: Reply; words: string }>([
    { what: 'an error (500)', reply: plain(500), words: FAILED },
    { what: 'no answer', reply: noAnswer, words: UNAVAILABLE },
    { what: 'an entry without a channel', reply: answer([{ thread_count: 1 }]), words: FAILED },
    {
      what: 'a channel with an empty id', words: FAILED,
      reply: answer([{ ...DM_ENTRY, channel: { ...DM_ENTRY.channel, id: '' } }]),
    },
  ])('D-1 $what: the list says so, and Retry reads it', async ({ reply, words }) => {
    replies.push(reply, answer([DM_ENTRY]));
    await show(<BridgeCommunications />);
    expect(line('DM channels')).toBe(`DM channels: ${words}`);
    expect(page()).not.toContain('No DM activity yet.');
    expect(page()).not.toContain('DM Channels (');

    await pressRetry('DM channels');
    expect(page()).toContain('DM Channels (1)');
    expect(page()).toContain('Aria');
    expect(line('DM channels')).toBeNull();
    expect(asked).toEqual([DMS, DMS]);
  });

  it('D-2 a failed second read keeps the rows and marks them old', async () => {
    replies.push(answer([DM_ENTRY]), plain(500), answer([DM_ENTRY]));
    await show(<BridgeCommunications />);
    await readDms();
    expect(line('DM channels')).toContain(`DM channels: ${FAILED} Stale: showing last successful result.`);
    expect(page()).toContain('DM Channels (1)');
    expect(page()).toContain('Aria');

    await readDms();
    expect(line('DM channels')).toBeNull();
    expect(page()).toContain('Aria');
  });

  it('D-3 an empty list keeps its own words', async () => {
    replies.push(answer([]));
    await show(<BridgeCommunications />);
    expect(page()).toContain('DM Channels (0)');
    expect(page()).toContain('No DM activity yet.');
    expect(line('DM channels')).toBeNull();
  });

  it('D-4 a line that goes while its Retry does not have the focus does not take the focus', async () => {
    replies.push(plain(500), answer([DM_ENTRY]));
    await show(<BridgeCommunications />);
    expect(line('DM channels')).toBe(`DM channels: ${FAILED}`);
    expect(screen.getByRole('button', { name: 'Retry DM channels' })).toBeInTheDocument();
    expect(document.activeElement).toBe(document.body);

    await readDms();
    expect(line('DM channels')).toBeNull();
    expect(document.activeElement).toBe(document.body);
  });

  it('D-5 beside the DM log, the focus stays with the line whose Retry had it', async () => {
    useStore.setState({ wardRoomOpen: true, wardRoomView: 'dms' });
    replies.push(plain(500), plain(500), answer([DM_ENTRY])); // each surface reads the list when it mounts
    await show(<><BridgeCommunications /><WardRoomPanel /></>); // in the order of the page
    expect(line('DM channels')).toBe(`DM channels: ${FAILED}`);
    expect(line('DM log')).toBe(`DM log: ${FAILED}`);
    expect(screen.getByRole('button', { name: 'Retry DM channels' })).toBeInTheDocument();
    const retry = screen.getByRole('button', { name: 'Retry DM log' });
    const region = retry.closest('[tabindex="-1"]');
    act(() => { retry.focus(); });
    expect(document.activeElement).toBe(retry);

    await readDms();
    expect(line('DM channels')).toBeNull();
    expect(line('DM log')).toBeNull();
    expect(document.activeElement).toBe(region);
    expect(asked).toEqual([DMS, DMS, DMS]);
  });
});
```

**TB-1.** New file `ui/src/components/wardroom/__tests__/WardRoomLists.readFailed.bf1151.test.tsx`:

```tsx
/** BF-1151 (#2034 F321, F388): the Ward Room's thread list and its DM log say when they could not be read, and a channel never
 * shows another channel's list. The panel and the store are real; `WardRoomNetwork` doubles `fetch`. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';

import { WardRoomPanel } from '../WardRoomPanel';
import { useStore } from '../../../store/useStore';
import {
  DM, LAB, LOG_WORDS, SHIP, WardRoomNetwork, flush, resetWardRoom, seedWardRoom, threadOf, type Answer, type Plan,
} from './wardRoomNetwork';

const LIST = (channelId: string): string => `GET /api/wardroom/channels/${channelId}/threads`;
const DMS = 'GET /api/wardroom/dms';
const rows = (...ids: string[]): Answer => ({ status: 200, body: { threads: ids.map((id) => threadOf(id)) } });
const ERROR: Answer = { status: 500, body: { detail: 'Internal Server Error' } };
const FAILED = 'Request failed. Retry the request.';
const UNAVAILABLE = 'Unavailable. Retry the request.';
const STALE = ' Stale: showing last successful result.';
const POLL_MS = 15_000;

let net: WardRoomNetwork;

beforeEach(() => { net = new WardRoomNetwork(); });

afterEach(async () => {
  cleanup();
  await net.dispose(); // before the timers, `fetch` and the store go back: a held read has a time limit that would end it later
  const { unexpected, holding } = net;
  resetWardRoom();
  vi.restoreAllMocks();
  expect(unexpected).toEqual([]);
  expect(holding).toBe(0);
});

const line = (list: string): string | null => screen.queryByRole('status', { name: `${list} status` })?.textContent ?? null;
const shown = (): string[] => screen.queryAllByText(/^Thread wr-/).map((row) => row.textContent ?? '');
const focusInPanel = (): boolean => screen.getByTestId('wardroom-panel').contains(document.activeElement);

/** The three panes: the channels, and the ship channel's list with threads A and B. */
async function showChannels(): Promise<void> {
  seedWardRoom('channels', 'maximized');
  render(<WardRoomPanel />);
  await flush();
}

/** The DM log, before its first read ended. */
async function showLog(): Promise<void> {
  seedWardRoom('channels', 'maximized');
  useStore.setState({ wardRoomView: 'dms', wardRoomDmChannels: [] });
  render(<WardRoomPanel />);
  await flush();
}

async function choose(name: 'ship' | 'lab'): Promise<void> {
  fireEvent.click(within(screen.getByTestId('wardroom-pane-channels')).getByText(name));
  await flush();
}

async function pressRetry(list: string): Promise<void> {
  const retry = screen.getByRole('button', { name: `Retry ${list}` });
  act(() => { retry.focus(); });
  fireEvent.click(retry);
  await flush();
}

/** What a Ward Room event runs once its 300 ms are over. The read may still run when this returns. */
async function refreshThreads(): Promise<void> {
  act(() => { void useStore.getState().refreshWardRoomThreads(); });
  await flush();
}

async function refreshDms(): Promise<void> {
  act(() => { void useStore.getState().refreshWardRoomDmChannels(); });
  await flush();
}

const useTimers = (): void => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
};

async function wait(ms: number): Promise<void> {
  await act(async () => { await vi.advanceTimersByTimeAsync(ms); });
  await flush();
}

describe('BF-1151 the threads of a channel', () => {
  it.each<{ what: string; plan: Plan; words: string }>([
    { what: 'an error', plan: ERROR, words: FAILED },
    { what: 'no answer', plan: 'reject', words: UNAVAILABLE },
    { what: 'a body without the list', plan: { status: 200, body: {} }, words: FAILED },
  ])('W-1 $what: the chosen channel says so and shows no other list, and Retry reads it', async ({ plan, words }) => {
    await showChannels();
    net.plan(LIST(LAB), plan, rows('wr-lab-1'));
    await choose('lab');
    expect(line('Threads')).toBe(`Threads: ${words}`);
    expect(shown()).toEqual([]);
    expect(screen.queryByText('No threads yet')).toBeNull();

    await pressRetry('Threads');
    expect(shown()).toEqual(['Thread wr-lab-1']);
    expect(line('Threads')).toBeNull();
    expect(focusInPanel()).toBe(true);
    expect(net.of(LIST(LAB))).toHaveLength(2);
  });

  it('W-2 between the choice and the answer the list says that it is being read', async () => {
    await showChannels();
    net.plan(LIST(LAB), 'hold');
    await choose('lab');
    expect(shown()).toEqual([]);
    expect(line('Threads')).toBe('Threads: Loading.');
    expect(screen.queryByText('No threads yet')).toBeNull();

    await net.settle(LIST(LAB), rows('wr-lab-1'));
    expect(shown()).toEqual(['Thread wr-lab-1']);
    expect(line('Threads')).toBeNull();
  });

  it.each<{ what: string; outcome: Answer }>([
    { what: 'its list', outcome: rows('wr-lab-1') },
    { what: 'a failure', outcome: ERROR },
  ])('W-3 $what of a channel he left does not reach the next one', async ({ outcome }) => {
    await showChannels();
    net.plan(LIST(LAB), 'hold');
    net.plan(LIST(SHIP), 'hold');
    await choose('lab');
    await choose('ship');
    await net.settle(LIST(LAB), outcome);
    expect(shown()).toEqual([]);
    expect(line('Threads')).toBe('Threads: Loading.');

    await net.settle(LIST(SHIP), rows('wr-ship-1'));
    expect(shown()).toEqual(['Thread wr-ship-1']);
    expect(line('Threads')).toBeNull();
  });

  it('W-4 an older read that fails after a newer good one shows nothing', async () => {
    await showChannels();
    net.plan(LIST(SHIP), 'hold', rows('wr-ship-1'));
    await refreshThreads();
    await refreshThreads();
    await net.settle(LIST(SHIP), 'reject');
    expect(shown()).toEqual(['Thread wr-ship-1']);
    expect(line('Threads')).toBeNull();
  });

  it('W-5 an older list does not replace a newer one', async () => {
    await showChannels();
    net.plan(LIST(SHIP), 'hold', rows('wr-ship-2'));
    await refreshThreads();
    await refreshThreads();
    await net.settle(LIST(SHIP), rows('wr-ship-1'));
    expect(shown()).toEqual(['Thread wr-ship-2']);
  });

  it('W-6 an older list after a newer failure is shown, and the line goes', async () => {
    await showChannels();
    net.plan(LIST(SHIP), 'hold', ERROR);
    await refreshThreads();
    await refreshThreads();
    expect(line('Threads')).toBe(`Threads: ${FAILED}`);

    await net.settle(LIST(SHIP), rows('wr-ship-1'));
    expect(shown()).toEqual(['Thread wr-ship-1']);
    expect(line('Threads')).toBeNull();
  });

  it('W-7 a refresh shows nothing while it runs; when it fails the rows stay, marked as old', async () => {
    await showChannels();
    await refreshThreads();
    net.plan(LIST(SHIP), 'hold');
    await refreshThreads();
    expect(line('Threads')).toBeNull();

    await net.settle(LIST(SHIP), 'reject');
    expect(line('Threads')).toContain(`Threads: ${UNAVAILABLE}${STALE}`);
    expect(shown()).toEqual(['Thread wr-a', 'Thread wr-b']);

    await refreshThreads();
    expect(line('Threads')).toBeNull();
  });

  it('W-8 an empty channel keeps its own words', async () => {
    await showChannels();
    net.plan(LIST(LAB), rows());
    await choose('lab');
    expect(screen.getByText('No threads yet')).toBeInTheDocument();
    expect(line('Threads')).toBeNull();
  });

  it('W-13 the line stays when he chooses the same channel, and a fresh list comes back without it', async () => {
    await showChannels();
    await refreshThreads();
    net.plan(LIST(SHIP), ERROR);
    await refreshThreads();
    expect(line('Threads')).toContain(`Threads: ${FAILED}${STALE}`);
    await choose('ship');
    expect(line('Threads')).toContain(`Threads: ${FAILED}${STALE}`);
    expect(net.of(LIST(SHIP))).toHaveLength(2);

    net.plan(LIST(LAB), 'reject');
    await choose('lab');
    expect(line('Threads')).toBe(`Threads: ${UNAVAILABLE}`);
    await choose('ship');
    expect(shown()).toEqual(['Thread wr-a', 'Thread wr-b']);
    expect(line('Threads')).toBeNull();
    expect(net.of(LIST(SHIP))).toHaveLength(2);
  });

  it('W-15 a Retry that runs in a channel he left does not hold the line of this one', async () => {
    await showChannels();
    net.plan(LIST(LAB), ERROR, 'hold');
    net.plan(LIST(SHIP), ERROR, 'hold');
    await choose('lab');
    await pressRetry('Threads');
    expect(line('Threads')).toBe('Threads: Loading.');

    await choose('ship');
    expect(line('Threads')).toBe(`Threads: ${FAILED}`);
    await pressRetry('Threads');
    await net.settle(LIST(LAB), rows('wr-lab-1'));
    expect(line('Threads')).toBe('Threads: Loading.');
    expect(shown()).toEqual([]);

    await net.settle(LIST(SHIP), rows('wr-ship-1'));
    expect(shown()).toEqual(['Thread wr-ship-1']);
    expect(line('Threads')).toBeNull();
    expect(net.of(LIST(SHIP))).toHaveLength(2);
  });

  it('W-16 back in a channel whose Retry still runs, the line stays held until that read ends', async () => {
    await showChannels();
    net.plan(LIST(LAB), ERROR, 'hold', ERROR, rows('wr-lab-1'));
    net.plan(LIST(SHIP), ERROR, 'hold');
    await choose('lab');
    await pressRetry('Threads');
    await choose('ship');
    await pressRetry('Threads');

    await choose('lab');
    expect(line('Threads')).toBe('Threads: Loading.');
    expect(screen.queryByRole('button', { name: 'Retry Threads' })).toBeNull();
    expect(net.of(LIST(LAB))).toHaveLength(3);

    await net.settle(LIST(LAB), 'reject');
    expect(line('Threads')).toBe(`Threads: ${FAILED}`);
    await pressRetry('Threads');
    expect(shown()).toEqual(['Thread wr-lab-1']);
    expect(line('Threads')).toBeNull();
    expect(net.of(LIST(LAB))).toHaveLength(4);
  });

  it('W-17 a Retry whose read throws lets go of the line', async () => {
    const warned = vi.spyOn(console, 'warn').mockImplementation(() => {});
    await showChannels();
    net.plan(LIST(LAB), ERROR, rows('wr-lab-1'));
    await choose('lab');
    const { refreshWardRoomThreads } = useStore.getState();
    act(() => { useStore.setState({ refreshWardRoomThreads: () => Promise.reject(new Error('not a read')) }); });
    await pressRetry('Threads');
    expect(line('Threads')).toBe(`Threads: ${FAILED}`);
    expect(warned).toHaveBeenCalledTimes(1);

    act(() => { useStore.setState({ refreshWardRoomThreads }); });
    await pressRetry('Threads');
    expect(shown()).toEqual(['Thread wr-lab-1']);
    expect(line('Threads')).toBeNull();
  });
});

describe('BF-1151 the DM log', () => {
  it('W-9 a vessel that never answers is reported at the time limit, also while the log keeps asking', async () => {
    useTimers();
    net.plan(DMS, 'hold', 'hold', 'hold');
    await showLog();
    expect(line('DM log')).toBe('DM log: Loading.');
    expect(screen.queryByText(/No DM activity yet/)).toBeNull();

    await wait(10_000);
    await refreshDms();
    await wait(POLL_MS - 10_000);
    expect(line('DM log')).toBe(`DM log: ${UNAVAILABLE}`);
    expect(screen.queryByText(/No DM activity yet/)).toBeNull();
    expect(net.of(DMS)).toHaveLength(3);
  });

  it('W-10 a failed first read says so, and the next timed read brings the conversations', async () => {
    useTimers();
    net.plan(DMS, ERROR);
    await showLog();
    expect(line('DM log')).toBe(`DM log: ${FAILED}`);
    expect(screen.queryByText(/No DM activity yet/)).toBeNull();

    await wait(POLL_MS);
    expect(screen.getByText(LOG_WORDS)).toBeInTheDocument();
    expect(line('DM log')).toBeNull();
  });

  it('W-11 a failed read keeps the conversations, and a second press of Retry sends nothing', async () => {
    await showLog();
    net.plan(DMS, ERROR, 'hold');
    await refreshDms();
    expect(line('DM log')).toContain(`DM log: ${FAILED}${STALE}`);
    expect(screen.getByText(LOG_WORDS)).toBeInTheDocument();

    await pressRetry('DM log');
    expect(line('DM log')).toContain('Refreshing last successful result.');
    await pressRetry('DM log');
    expect(net.of(DMS)).toHaveLength(3);

    await net.settle(DMS);
    expect(line('DM log')).toBeNull();
    expect(screen.getByText(LOG_WORDS)).toBeInTheDocument();
    expect(focusInPanel()).toBe(true);
  });

  it('W-12 a DM opens at once, and its list says that it is being read', async () => {
    await showLog();
    net.plan(LIST(DM), 'hold');
    fireEvent.click(screen.getByText(LOG_WORDS));
    await flush();
    expect(screen.queryByText(LOG_WORDS)).toBeNull();
    expect(line('Threads')).toBe('Threads: Loading.');

    await net.settle(LIST(DM), rows('wr-dm-1'));
    expect(shown()).toEqual(['Thread wr-dm-1']);
    expect(line('Threads')).toBeNull();
  });

  it('W-14 an older list does not replace a newer one, and a failure after an empty list says so', async () => {
    net.plan(DMS, 'hold', { status: 200, body: [] });
    await showLog();
    await refreshDms();
    expect(screen.getByText(/No DM activity yet/)).toBeInTheDocument();

    await net.settle(DMS);
    expect(screen.queryByText(LOG_WORDS)).toBeNull();
    expect(screen.getByText(/No DM activity yet/)).toBeInTheDocument();

    net.plan(DMS, ERROR, 'hold');
    await refreshDms();
    expect(line('DM log')).toContain(`DM log: ${FAILED} Stale: last successful result was empty.`);
    expect(screen.queryByText(/No DM activity yet/)).toBeNull();
    await pressRetry('DM log');
    expect(line('DM log')).toContain('Refreshing last successful result.');
    expect(screen.getByRole('button', { name: 'Retry DM log' })).toBeInTheDocument();
  });
});
```

## 5. Enumeration

Searches over `ui/src` and `ui/e2e`, on the tree of the header.

**The reads.** `api/wardroom/(activity|dms|channels)` in files that are not tests finds the five reads of section 1, the channel list (ST:2646), the message search (BC:75) and the new-thread post (WL:33). The last three do not change.

**Who uses the two lists of the store:**

| Consumer | Reads | Shows the failure? |
|---|---|---|
| BC:60-61 | the DM list, for its rows and count | yes |
| WR:14-15 | the DM list, for the log | yes |
| WL:10 | the active channel's threads | yes |
| WR:116, 194 | the DM list, for a DM's title | no: without an entry it already says "DM Conversation" |
| `ui/src/components/BridgePanel.tsx:278-279` | a count for the Communications header; reads the list | no (section 9) |
| `ui/src/components/IntentSurface.tsx:164, 171` | a count for the command palette's stations. `paletteCommands.ts` does not name a count | no |
| `ui/src/components/profile/ProfileInfoTab.tsx:65-66` | the recent conversations of one member | no (section 9) |
| `ui/src/components/wardroom/WardRoomThreadDetail.tsx:65` | the reply target of a DM | no (section 9) |

`wardRoomThreads` has no other reader in a file that is not a test: WL:10 and ST.

**Changed signatures:**

| Changed | Consumers |
|---|---|
| `refreshWardRoomThreads` and `refreshWardRoomDmChannels` may return a promise in their type | ST:1164, 1166; WL:44; the four components above that take the second one. Thirteen test files (those of `ui/src` that name either) replace one of them with a function that returns nothing, a promise or a mock; the type `void \| Promise<void>` takes all three |
| the element type of `wardRoomDmChannels` | the same shape under a name. 33 test files name the list; none has to change, because `wardRoomDmRead` has a default |
| `selectDmChannel` changes the view before the read ends | WR:16; `ui/src/__tests__/WardRoomPanel.test.tsx:128`, which awaits it |
| `selectWardRoomChannel` | `WardRoomChannelList.tsx:28`; ST:2655, 2658; `ui/src/__tests__/WardRoomPanel.test.tsx:86` |
| `BridgeThreads`, `FullSystem`, `BridgeCommunications`, `WardRoomPanel`, `WardRoomThreadList` | their props do not change |

- **Mocks of the store.** MA is the only test that mocks `useStore` and mounts a changed component, so it needs the new field.
- **Texts.** No test and no e2e spec names "No DM activity", "WARD ROOM THREADS", "Loading threads" or "DM Channels". "No threads yet" in `ThreadSidebar.projects-section.test.tsx` belongs to the sidebar.
- **Source guards.** `convertedAreas.guard.test.ts` reads BS and BC and asks that they import a shared control; they still do. `singleEntry.guard.ad1308` reads every production source for navigation initialisers; the new files have none.
- **e2e.** No spec needs a change.
  - The specs that answer `/api/wardroom/dms` answer `[]`, those that answer a channel's threads answer `{ threads: [] }`, and `ad1202-bridge-stations.spec.ts:100` answers the activity read with a thread that has an `id`. These are good reads.
  - Others deny the DM read on purpose: `conversation-viewport.spec.ts:213-214` aborts it and `:397` pins it as denied, `ad1308s2c-canvas-miss.spec.ts:149-151` leaves it unlisted outside its S1, and `_helpers.ts:459` aborts it. What asks there is the Bridge panel in the background (`ui/src/components/BridgePanel.tsx:327`), which shows only a count.
  - By a search for `[Cc]ommunications|DM Log|wardroom|Ward Room|wardRoom` over `ui/e2e`, none of the specs that leave the read unanswered opens the Communications settings or the DM Log. `ad1308s2-host.spec.ts:327-328` opens the Ward Room and asserts only that it is visible.
- **Doubles that answer something else.** `WardRoomPanel.lifecycle`, `WardRoomPanel.windowmode`, `WardRoomDmSync` and `dockedPanels` answer `{}` or another object to every request, and `stations.test` answers `[]`. Their lists now say that the read failed, where they showed an empty list before. By reading, none of their cases looks there.

**The place of the lines.** `position:` in WR, FS and `BridgePanel.tsx` occurs only on the panel roots and on the Ward Room's resize handle (WR:455, a 14 px corner). None lies over a list.

## 6. Mutation table

40 rows. Each `old` is a part of one line and occurs once in its file on the final tree. "(none)" removes it. A case named without a bracket means every run of that case. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | RL | `if (read < (failed ? this.answered : this.taken)) return false;` | (none) | W-4, W-5, W-14 |
| 2 | RL | the same as row 1 | `if (read < this.answered) return false;` | W-6 |
| 3 | RL | the same as row 1 | `if (read < (failed ? this.asked : this.taken)) return false;` | W-9 |
| 4 | RL | `return { ...held, refreshing: held.data !== null };` | `return loadingResource(held, identity);` | W-7, W-9, W-11 |
| 5 | RL | `failedResource(held, outcome)` | `failedResource(loadingResource(held, ''), outcome)` | D-2, W-7, W-11 |
| 6 | RL | `&& body.threads.every((thread) => isObject(thread) && isId(thread.id))` | (none) | L-1 [Bridge, null thread], L-1 [System, null thread] |
| 7 | RL | `isObject(entry) && isObject(entry.channel) && isId(entry.channel.id) && typeof entry.channel.name === 'string'` | `isObject(entry)` | D-1 [an entry without a channel] |
| 8 | RL | `rows.length === 0 ? 'empty' : 'ready'` | `'ready'` | L-2 [Bridge], D-3, W-8 |
| 9 | LL | `useFocusReturnOnClose(shown.retryable, () => (focusHere ? region.current : null));` | (none) | L-1, W-1, W-11 |
| 10 | LL | `if (running) return;` | (none) | W-11 |
| 11 | LL | `{shown.status !== 'empty' && <ResourceStatus` | `{<ResourceStatus` | L-2, D-3, W-8 |
| 12 | LL | `running && read.retryable && read.data === null ? loadingResource(read, read.identity) : read` | `read` | L-3, W-15 |
| 13 | LL | `retried.includes(read.identity)` | `retried.length > 0` | W-15 |
| 14 | LL | `setRetried((now) => now.filter((identity) => identity !== read.identity));` | `setRetried([]);` | W-15 |
| 15 | LL | `read.retryable && read.data === null` | `read.retryable` | W-11 |
| 16 | TH | `setList((held) => readingList(held, 'activity'));` | (none) | L-3 |
| 17 | TH | `{ ...thread, locked }` | `{ ...thread, locked: !locked }` | the existing L-B2 (BridgeSystemComms) and L-S2 (FullSystem) |
| 18 | BS | `{list.status === 'empty' && ` | `{threads.length === 0 && ` | L-1 [Bridge], L-3 [Bridge] |
| 19 | FS | ``{list.data !== null && ` (${threads.length})`}`` | ``{` (${threads.length})`}`` | L-1 [System], L-3 [System] |
| 20 | FS | `t.author_id}</div>` | `''}</div>` | L-4 |
| 21 | BC | ``{dmRead.data !== null && ` (${dmChannels.length})`}`` | ``{` (${dmChannels.length})`}`` | D-1 |
| 22 | BC | `{dmRead.status === 'empty' && ` | `{dmChannels.length === 0 && ` | D-1 |
| 23 | WR | `{read.status === 'empty' && (` | `{dmChannels.length === 0 && (` | W-9, W-10 |
| 24 | WL | `{read.status === 'empty' && (` | `{threads.length === 0 && (` | W-1, W-2 |
| 25 | ST | `wardRoomThreads: fresh?.threads ?? [],` | (none) | W-1, W-2, W-3 |
| 26 | ST | `wardRoomThreadsRead: fresh ? takenList(channelId, fresh.threads, fresh.fetchedAt) : idleResource<WardRoomThread[]>(channelId),` | (none) | W-13 |
| 27 | ST | `...(moved ? {` | `...(true ? {` | W-13 |
| 28 | ST | `if (!fresh) await get().refreshWardRoomThreads();` | `await get().refreshWardRoomThreads();` | W-13 |
| 29 | ST | `if (get().wardRoomActiveChannel !== channelId) return;` | (none) | W-3 |
| 30 | ST | `if (!_threadListReads.counts(read, typeof outcome === 'string')) return;` | (none) | W-4, W-5 |
| 31 | ST | `set({ wardRoomThreadsRead: readingList(get().wardRoomThreadsRead, channelId) });` | (none) | W-2, W-3, W-12 |
| 32 | ST | `cache.set(channelId, { threads: outcome, fetchedAt: Date.now() });` | (none) | W-13 |
| 33 | ST | `const read = get().selectWardRoomChannel(channelId);` | `const read = await get().selectWardRoomChannel(channelId);` | W-12 |
| 34 | ST | `set({ wardRoomDmRead: readingList(get().wardRoomDmRead, 'dms') });` | (none) | W-9, W-11 |
| 35 | ST | `if (!_dmListReads.counts(read, typeof outcome === 'string')) return;` | (none) | W-14 |
| 36 | LL | `setRetried((now) => [...now, read.identity]);` | `setRetried([read.identity]);` | W-16 |
| 37 | LL | `console.warn('BF-1151: the read after Retry threw:', label, error);` | `return void error;` | W-17 |
| 38 | RL | `typeof value === 'string' && value !== ''` | `typeof value === 'string'` | L-1 [Bridge, empty id], L-1 [System, empty id], D-1 [a channel with an empty id] |
| 39 | LL | `(focusHere ? region.current : null)` | `region.current` | D-4, D-5 |
| 40 | LL | `region.current?.contains(document.activeElement) ?? false` | `document.activeElement !== document.body` | D-5 |

- Row 29 leaves the comment behind it in place.
- The time that a stale line shows, and that the System view hides its header row, have no row. The page of section 12 looks at the second.

The campaign runs once, on the reviewed tree. Its baseline is the two new files, 47 runs, and for row 17 also `BridgeSystemComms.ad1202` and `FullSystem.test` with their measured counts. Record the base tree and the sha256 of the nine production files.

## 7. Milestones

One Builder delegation, about 20 tool calls; stop and report at 50. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Step 1 below and applying the blocks may come at any time. Everything else before M1, in M1 and in M2 starts a browser, a compiler or tests. None of it starts until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** The base is `origin/main` after BF-1148, BF-1149 and BF-1150. Run `git diff --stat 9ad98d9eb origin/main --` over ST, BS, FS, BC, WR, WL, NW, MA, `ui/src/utils/resourceState.ts`, `ui/src/components/ui/ResourceStatus.tsx`, `ui/src/components/ui/overlay.ts`, `ui/src/components/bridge/useThreadLocks.ts`, `ui/src/store/types.ts`, `src/probos/routers/wardroom.py`, `src/probos/ward_room/threads.py` and the files of Runs B to E.
   - Expected: only ST, by BF-1149. Its six pairs are at `_wardRoomReadsShown`, `assignWorkItem`, `fetchWorkTypes`, the snapshot's work types and `changeWorkItem`. The nearest SEARCH of this change is the one line `function _scheduleWardRoomRefresh(store: any) {`, two lines below its first hunk.
   - Run the block checker on the base and repeat the searches of section 5 and of section 15's Absence Verified. If each SEARCH occurs once and no search has a new hit, build as written.
   - Another changed file, a SEARCH that does not occur once, or a new hit goes to the Architect with its hunks.
2. **Runs the page of section 12 on the base** (rows P-1, P-3 and P-4).
3. **Applies all blocks** in a scratch tree and runs `npx tsc -b` (tests included, `strict`), the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
4. **Measures the base counts** and the `not wrapped in act` lines of each file of Runs B to E.

| Run | Files |
|---|---|
| A (2) | the two new files |
| B (15) | in `ui/src/components/wardroom/__tests__/`: `WardRoomPosts.crewScope.f266`, `WardRoomThreadDetail.bf812`, `WardRoomReplies.safeText.ad1202`, `WardRoomPanel.lifecycle.ad1308s3a`, `WardRoomPanel.windowmode`, `WardRoomThread.onScreen.bf1142`, `WardRoomSends.bf1143`, `WardRoomPanel.leaveThread.bf1144`; in `ui/src/__tests__/`: `WardRoomDmSync`, `WardRoomThreadDetail.attach`, `WardRoomThreadDetail.shareScreen`, `WardRoomThreadList.multiAgent`, `WardRoomPanel`, `WardRoomPostItem`, `safeMarkdown.surfaces.bf1140` |
| C (5) | `ui/src/components/bridge/FullSystem`; in `ui/src/components/bridge/__tests__/`: `BridgeSystemComms.ad1202`, `BridgeCommunications.bf1123`, `stations`; `ui/src/components/ui/__tests__/convertedAreas.guard` |
| D (7) | `ui/src/components/ui/__tests__/closedSurfaces.ad1202`, `ui/src/components/__tests__/dockedPanels.ad1308s2b`, `ui/src/__tests__/useStore`, `ui/src/__tests__/useStore.chatThreads`, `ui/src/navigation/__tests__/singleEntry.guard.ad1308`, `ui/src/utils/__tests__/crewScopeFetch`, `ui/src/utils/__tests__/crewScopeFetch.refusal.f9` |
| E (4) | `ui/src/components/bridge/__tests__/BridgeShell.ad1202`, `ui/src/components/bridge/__tests__/BridgeEnvironmentFeed.ad1202`, `ui/src/__tests__/AgentProfilePanel.threadKeyed`, `ui/src/__tests__/layoutCrossing.ad1308s3c` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** They were read, not measured, for this prompt.

| Run | Base | After M2 |
|---|---|---|
| A | the files are new | 47: 27 and 20 |
| B | 156: 14, 10, 2, 6, 15, 17, 39, 4, then 11, 6, 6, 4, 12, 7, 3, in the order above | the measured base count |
| C | 151 without the guard file: 74, 41, 27, 9. The guard file was not counted | the measured base count |
| D | 89 in all | the measured base count |
| E | not counted | the measured base count |

Count the act lines by the `stderr | <file>` headers of `--reporter=verbose`. Recorded earlier: 0 in each file of Run B (BF-1142's Build notes), 1 in `dockedPanels`, and 5 for `FullSystem`, `BridgeSystemComms` and `ConnectPhoneCard` together (BF-1121). Each existing file must equal its measured base count, and the new files are expected to read 0. The files at risk are those whose double answers something that is not the list (section 5): a failure is now a state change where there was none. Where a count differs, run that file three times on each tree and report the counts. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TA-1, TB-1, NW-1 on the base; Run A | 47 run, 41 fail, 6 pass: L-2 twice, L-4, D-3, W-4, W-8. By file: 23 of 27 and 18 of 20 fail |
| M2 | RL-1, LL-1, TH-1, BS-1, FS-1, BC-1, WR-1, WL-1, ST-1, MA-1; Runs A to E | A 47, the others their base counts, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the page's rows on the candidate | exit 0; section 12's counts; 40 rows killed; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel, its routes and their answers. The addresses of the reads, and that they carry no token.
- When each list is read: on mount, on an event after 300 ms, every 15 s by the DM log, and on a choice whose list is older than 30 s. Retry is new.
- The open thread and its own read (BF-1142), the composers and their drafts (BF-1143), the thread locks (BF-1121).
- The rank settings and the message search of the Communications settings (BF-1123).
- The Ward Room's channel list and unread counts (section 9).
- `resourceState.ts`, `ResourceStatus.tsx` and their other users.

## 9. Follow-ups (not here)

All by reading. Search for duplicates before filing.

**Closed by this change,** after the merge: F311, F321 and F388 on #2034.

**For the main lane** (a vessel change):

- **The Ward Room's reads answer an empty list when it is not running** (P3, ordinary reach while it starts or is off). `/api/wardroom/dms`, `/channels/{id}/threads` and `/activity` answer 200 with nothing in them (`src/probos/routers/wardroom.py:148-149, 271-272, 435-436`), and `browse_threads` answers `[]` without a database (`src/probos/ward_room/threads.py:405-406`). The HXI then says "No threads yet". A 503 would show as "Unavailable" with this change.

**New rows for #2034:**

- **The Ward Room's channel list and unread counts hide a failed read** (P3, ordinary reach). ST:2644-2653 and ST:2730-2738 swallow it, so the channel list stays empty without a word. Injected-only: no id in that list is checked either (ST:2650, 3505). Choosing a channel with an empty id (`ui/src/components/wardroom/WardRoomChannelList.tsx:50`) leaves an idle thread list without a request, a line or Retry, because `refreshWardRoomThreads` returns when there is no id. A repair checks the ids where the channel list is read.
- **The Communications header counts a list that was not read as 0** (P4, ordinary reach). `ui/src/components/BridgePanel.tsx:577` and `ui/src/components/bridge/stations.tsx:95` use the length of the DM list.
- **The profile does not say that the DM list could not be read** (P4, ordinary reach). `ui/src/components/profile/ProfileInfoTab.tsx:340` shows "Recent Communications" only when the list holds an entry of that member. After a first failure the section is missing. After a later one the earlier entries stay, without a word that they are old.
- **A reply in a DM can lose its direct path when the DM list could not be read** (P3, narrow reach). When the thread itself names no target, `ui/src/components/wardroom/WardRoomThreadDetail.tsx:35-43, 102-105` looks it up in the DM list. Without it the reply is only posted (`:133-141`): the synchronous chat request is not sent, no thinking line shows, and staged files stay staged. The post can still wake the DM's other participant through the Ward Room's router, under its own checks (`src/probos/ward_room_router.py:1063-1072`).
- **A wrongly typed field of an entry can throw while a list is drawn** (P2, injected-only; not new). The checks of RL cover the ids and a DM channel's name. The lists also draw titles, descriptions and counts, and the DM log and `ProfileInfoTab.tsx:355` call `.slice()` on `latest_thread.body`. A repair checks or normalizes the fields that are drawn.
- **The System view can read `/api/desktop/status` without end** (P3, ordinary reach; not new, by reading, no rate measured). `ui/src/components/desktop/DesktopConsole.tsx:111-132` makes a new fallback `doFetch` on each render, its read depends on it, and each good answer installs a new object, which renders again. FS:304 mounts it without `fetchImpl`. The doubles of `FullSystem.test.tsx` and TA-1 answer with one shared object, which stops the loop. A repair gives the fallback a fixed identity and tests it with a new object per answer.
- **Retry reads twice when it is pressed again before the next render** (P3, injected-only; new with this change). The guard in `ui/src/components/ui/ListReadLine.tsx` reads the state of the last render, so both presses start a read, and the end of either one ends the hold of that list. A repair takes the guard of that list at once, before it calls `onRetry`.

**Rows to amend:** F167 (after a denied answer the store's two lists lose the stale mark, and the Bridge's and the System view's thread lists lose their rows; a later failure does not bring back what was held) and F324 (these reads still send no token).

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. Each of the four lists shows its empty words only after a read that answered with an empty list.
2. For every outcome in the table of rule 1, the line says no more than the page knows.
3. The rows on screen are never another channel's: after the choice, after a late answer, and after a return.
4. A failed read leaves the same list's earlier rows, marked as old (S1a-D4), except after a denied answer (Limits).
5. The reads never reject and always end: the time limit holds for a body that does not end, too (`requestResource` races the whole classification).
6. `ReadOrder.counts` does what rule 9 says, also when reads of two channels share it.
7. A dropped end of a read leaves no state that says a read runs when none does, and a list that waits has a read that will end.
8. From the next render on, a second press sends nothing while his Retry runs, also back in its channel (Limits). The end of a Retry in one channel does not touch the Retry of another, and a read that throws releases the line.
9. Each way that takes Retry off the page while it has the focus moves the focus to the region, except when the surface itself closes. A line whose Retry did not have the focus does not move it, also when another line loses its Retry in the same commit.
10. The lock control of the two thread lists behaves as after BF-1121.
11. The comments, section 2's Limits and the texts of sections 11 and 12 say what the code does.

## 11. Tracking

- **Number:** BF-1151, claimed on #2173 (`8146902485`). On 2026-12-28 no commit subject of any ref named BF-1151 or BF-1152. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1151 -- a Ward Room list that could not be read says so (<date>, #2034 F311, F321, F388)
- **The rule.** The thread lists of the Bridge and of the System view, the DM channels and a channel's threads use the shared resource model of AD-1312 (`readResource`, `ResourceStatus`). An error answer, a body that is not the list, and no answer within 15 s are failures, and the list says so in its own place, with Retry unless the answer denied access or said in an availability envelope that the shared model accepts that the resource is disabled. The words for an empty list appear only after a read that answered with an empty list. While the Ward Room is not running the vessel still answers with an empty list, and the page cannot tell the difference.
- **What stays on screen.** S1a-D4 holds: a failed read keeps the same list's earlier rows and marks them old. After a denied answer the shared model drops what it held (F167): the Ward Room's two lists then keep their rows without the mark, and the thread lists of the Bridge and of the System view lose theirs. A later failure does not bring back what was held. A good read does, or a return to a channel whose list is still fresh. Another channel's rows are not an earlier reading of this list, so they go when the Captain chooses a channel, before the read.
- **Which answer counts.** In the Ward Room's two lists, the end of a read for a channel he has left is dropped. A list counts unless a newer list was taken, and a failure counts unless a newer read has ended. A failure stays on screen until a read ends, because the DM log asks every 15 s, which is also the time limit; only his own Retry shows "Loading." in its place.
- **Rejected.** Clearing the rows only on failure, showing a failure only for the newest read, cancelling older reads, and a second form of the line beside `ResourceStatus`.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1151 (<date>), #2034 -- a Ward Room list that could not be read says so.**`
  - The ledger reads a status word in the first 120 characters of either heading (`scripts/gen_ad_ledger.py:137-150`), so neither may hold one of RETIRED, ABANDONED, WITHDRAWN, SUPERSEDED, DEFERRED, POSTPONED, CLOSED, SHIPPED, STAGED, LANDED or OPEN. Neither does.
  - Remaining: the main lane's row and the seven new rows of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: a Ward Room list that could not be read says so`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1151: a Ward Room list that could not be read says so (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1151 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - When the vessel answers with an error or with something that is not the list, or gives no answer within 15 seconds, the list says so with a Retry button. This holds for the threads on the Bridge and in the System view, the DM channels in the Communications settings and in the Ward Room's DM Log, and the threads of a Ward Room channel. An answer that denies access, or that says in a complete availability envelope that the resource is disabled, has its own text and no Retry.
  - Rows that the same list showed before stay and are marked as old. An answer that denied access is the exception: a channel's threads and the DM channels then stay without the mark, and the threads on the Bridge and in the System view go. This lasts, also when a later read fails, until the list holds a good result again. When he chooses another channel, the previous channel's threads go at once.
  - A direct message pressed in the DM Log opens at once. When it was not the chosen channel and its list has to be read, the list says that it is loading. A list that was read less than 30 seconds ago is shown as it is. When it was the chosen channel already, its rows and its line stay, also while the list is read again.
  - While the Ward Room is not running, the vessel still answers with an empty list, and the HXI shows it as empty.
- `npx tsc -b`, and the whole UI suite on the candidate. This change adds 2 files and 47 runs:

  | Base | Files | Passed | Skipped | With this change |
  |---|---|---|---|---|
  | `9ad98d9eb` | 601 | 7,363 | 1 | 603 / 7,410 / 1 |
  | with BF-1148 | 604 | 7,400 | 1 | 606 / 7,447 / 1 |
  | with BF-1148 and BF-1149 | 605 | 7,423 | 1 | 607 / 7,470 / 1 |
  | with all three | 606 | 7,451 | 1 | **608 / 7,498 / 1** |

  The first two base rows were measured. The figures with BF-1149 and BF-1150 rest on their contracts. Before M1 the orchestrator takes the base from their recorded runs, or measures it on the merged main: three shards of one worker each through the guarded wrapper, added up.

**The page.** A lab file outside the repository. It uses the full app from the Vite dev server at 1280 x 800, a real mouse, and the network rules of `bf1146-probe.spec.ts`: every request is listed, and an unlisted one is denied and reported. WebSockets are closed.

- **GETs to answer,** with the bodies of `ui/e2e/ad1202-bridge-stations.spec.ts:89-107` and `bf1146-probe.spec.ts`: `/api/capability-requests/actionable`, `/api/skill-requests?status=pending`, `/api/system/extensions`, `/api/perception/budget`, `/api/config/avatars-enabled`, `/api/hearing/state`, `/api/config`, `/api/recreation/active`, `/api/faults?limit=50&offset=0`, `/api/system/communications/settings`, `/api/system/services`, `/api/desktop/status`, `/api/wardroom/notifications?agent_id=captain` and `/api/wardroom/channels` (two channels).
- **GETs that a row answers, holds or aborts:** `/api/wardroom/activity?limit=10&sort=recent`, the same with `limit=25`, `/api/wardroom/dms`, and `/api/wardroom/channels/<id>/threads?limit=50&sort=recent`.
- **"In view"** means that the line's box lies inside the window and inside each scrolling box around it, and that `document.elementFromPoint` at the line's centre gives the line or a child of it. A row may scroll its surface to the line first.
- **Premises of every row, asserted before its verdict:** the surface is drawn, and the read of the row reached its stub.

| Row | Do | On the base | On the candidate |
|---|---|---|---|
| P-1 | the Bridge's Communications station, the activity read a 500; then a click on Retry, answered with a thread; then Escape | "No threads" | the line is in view; the click brings the thread; Escape closes the Bridge |
| P-2 | the Communications settings, the DM read aborted | not run | the line is in view, "DM Channels" has no count |
| P-3 | the System view, the activity read a 500. Record how many reads of `/api/desktop/status` the row saw (section 9); no verdict rests on it | "WARD ROOM THREADS (0)" | the line is in view, the table's header row is not |
| P-4 | the docked Ward Room, the first channel with threads; choose the second, whose read is a 500 | the first channel's threads under the second name | the line is in view, no thread; a click on Retry brings the list and Escape closes the Ward Room |
| P-5 | the DM Log, every DM read held; look at 17 s and at 28 s. Then a click on Retry: this read and each later one is answered with 40 conversations, each with a latest thread, until the feed was scrolled to its end. From then on every DM read is a 500; wait for the log's next read and do not scroll to the line. Its own premises: the feed is higher than its box, and its `scrollTop` is above 0 before the 500 | not run | "Unavailable" both times, and the first held read was cancelled. After the 500 the line is in view and not inside the feed's scrolling box, and the feed is still scrolled |
| P-6 | the Ward Room as a floating window of 720 x 640, a channel whose read is a 500 | not run | the line and its Retry are in view in the 320 px list |

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a premise fails, or an unlisted request was denied | the page is wrong. Repair it and run the row again |
| 2 | a row on the base differs from its column | stop. A premise of section 1 goes back to the Architect |
| 3 | a row on the candidate differs from its column | stop. The finding goes to the Architect |
| 4 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel:

1. Leave the HXI page showing and stop the vessel. In the Ward Room, choose a channel you have not looked at in the last half minute. The list says that it is unavailable, with a Retry button, and not "No threads yet" or the other channel's threads.
2. Start the vessel and wait until the Ward Room runs. If Retry is still there, press it. The line goes, and the channel's threads show, or "No threads yet" when it has none. An event of the Ward Room can read the list again before you press; that is also a pass.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 40 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. The page's rows end on "go on" in section 12's result table.
5. No file changes but those of sections 3, 4 and 11.
6. The ledger check exits 0.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.**
- AD-1312 S1a gave the HXI its one resource model and its one view, with S1a-D4 for a failed read. This change moves four lists onto it. Adopted whole.
- `fetchPresence` keeps the status of a held reading during a refresh. Adopted, and widened to a failure without rows.
- BF-1142 numbers the reads of the open thread and drops an older answer. Adopted for lists. For failures the rule differs: BF-1142 shows only the newest read's failure, which would hide a vessel that does not answer while events keep asking.
- BF-1121 and BF-1123 named F311 and F321 and left them. `failedReadNote` of BF-1123 was considered and not used (section 2, Rejected).

**External.** Not searched: this is ProbOS's own store and view, and the repository has the pattern.

**Blind spots that the rows do not name**

- A late answer of a channel he left overwrote the list on screen, also when nothing failed.
- The DM log's timer and the time limit are both 15 s. If a new read showed "Loading.", the failure of a silent vessel would be gone as soon as it was shown.
- A DM pressed in the log did nothing until its read ended.
- The vessel answers "nothing" when its Ward Room does not run (section 9).
- Considered, deferred: the same lines for the channel list and the unread counts (section 9), and dropping `wardRoomThreads` and `wardRoomDmChannels` in favour of the read's own data, which would change about 40 test files.

## 15. Verified Against Codebase (2026-12-28, tree `9ad98d9eb`)

| Claim | Line |
|---|---|
| `const res = await fetch('/api/wardroom/activity?limit=10&sort=recent');` | BS:182 |
| the same with `limit=25` | FS:86 |
| `const resp = await fetch('/api/wardroom/dms');` | ST:2771 |
| `` fetch(`/api/wardroom/channels/${channelId}/threads?limit=50&sort=recent`) `` | ST:2674, 2718 |
| `await get().selectWardRoomChannel(channelId);` before the view changes | ST:2766-2767 |
| the DM log reads every 15 s while the Ward Room is shown | WR:20-25 |
| an event reads the lists after 300 ms | ST:1152-1168 |
| `RESOURCE_TIMEOUT_MS = 15_000` | `ui/src/utils/resourceState.ts:14` |
| a time limit that also covers the body, and `unavailable` for no answer | `resourceState.ts:99-113` |
| after the statuses of the next row, and without an accepted availability envelope: 503 is `unavailable`, and another HTTP error or a body that does not fit is `failed` | `resourceState.ts:68-79` |
| 401, 403, 404 and 410 are decided first, then an accepted availability envelope, then the status and the list | `resourceState.ts:68-79`, the envelope at `:50-60` |
| an empty held result has its own stale words | `ui/src/components/ui/ResourceStatus.tsx:34` |
| the store does not read a channel without an id | ST:2716 |
| the visiting officer's guard of `/activity`, and its 403 | `src/probos/ward_room/service.py:416`; `src/probos/api.py:244-255` |
| `DesktopConsole` makes a new `doFetch` on each render and reads again when it changes | `ui/src/components/desktop/DesktopConsole.tsx:111-132`, mounted at FS:304 |
| a Captain's post in a DM channel targets the other participant | `src/probos/ward_room_router.py:1063-1072` |
| `failedResource` keeps the data and marks it stale, except for `unauthorized` | `resourceState.ts:39-48` |
| `readResource` returns the data or throws its kind | `resourceState.ts:141-153` |
| the line's words, its role and the name of Retry | `ui/src/components/ui/ResourceStatus.tsx:20-45` |
| from a window width of 800 px on, opening the Ward Room does not close the Bridge | `ui/src/navigation/host.ts:31, 107-119` |
| the Bridge stands before the Ward Room in the page | `ui/src/App.tsx:131, 138`; `ui/src/components/IntentSurface.tsx:1081` |
| the focus goes to the fallback only when it fell to the page's body | `ui/src/components/ui/overlay.ts:145-164` |
| `WardRoomThread` has every field that the two thread lists draw | `ui/src/store/types.ts:591-611` |
| S1a-D4 | `prompts/ad-1312-s1-find-a-collaborator-and-tell-unknown-from-none.md:70`, with F167 at `:659` |

**The rows' premises.** They hold, with these corrections: the DM read is ST:2769-2777, not `:2730-2738`; `WardRoomThreadDetail` reads the DM list at `:65`, not `:63`; and F388 is wider than filed, because a late or an older answer also replaces the list.

**The newer main.** `git diff --stat 9ad98d9eb origin/main -- ui src/probos/routers/wardroom.py src/probos/ward_room`, with `origin/main` at `f976379c0`, is empty.

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no other source file reads one of these lists from the vessel | `api/wardroom/(activity\|dms\|channels)` over `ui/src` without tests | BC:75, BS:182, FS:86, WL:33, ST:2646, 2674, 2718, 2771, and three lines of NW |
| the new names are free | `ListReadLine\|useThreadActivity\|wardRoomLists\|wardRoomThreadsRead\|wardRoomDmRead\|ReadOrder\|DmFeed` over `ui/src`, `ui/e2e` and `prompts` | 0 |
| nothing else sets the active channel | `wardRoomActiveChannel` in ST | the type (`:744`), the default (`:1891`), one read each at `:2657` and `:2715`, and one write, `:2665` |
| no test or e2e spec reads the changed texts | `No threads\b\|No DM activity\|WARD ROOM THREADS\|Loading threads\|DM Channels` over `ui/src` and `ui/e2e` | the components of section 1, the sidebar and the sidebar's test |
| no update of the app is marked as a transition | `startTransition\|useTransition\|useDeferredValue` over `ui/src` | 0 |
| the app does not run its effects twice | `StrictMode` over the `.tsx` files of `ui/src` | tests only |
| no answer of the Ward Room's router carries an availability envelope | `availability` in `src/probos/routers/wardroom.py` | 0 |
| the anchor of the DECISIONS block occurs once | `grep -c` for the heading | 1 |

Not run for this prompt: any test, build, type check, block checker or page. The base counts of section 7, the red and green tables and the mutation killers are by reading.

## Build notes

Built on 2026-12-28 (clock times below are UTC, written with `Z`), from the branch `fix/bf-1151-a-ward-room-list-that-could-not-be-read-says-so-20261228` in the work tree `D:\ProbOS-worktrees\speech-hxi-f163`, cut from `origin/main` `7505c63cd` (the merge of #2295, 2026-12-28 13:26:59Z; its `ui` tree is `3351c9b2f7406150465176fe3c70406a7df7af71`). One change for #2034 (F311, F321 and F388): **BF-1151**: a Ward Room list that could not be read says so. UI and documents only; no new AD number. The number BF-1151 was claimed on #2173 (`8146902485`). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record. The change is one of three that go to the same gate as a batch (BF-1149, BF-1150 and BF-1151, all slices of #2034): each keeps its own contract, Builder runs, code review, mutation campaign and commits; the batch's merge of `origin/main` and its whole-suite run are described in the paragraph on the suite.

### What was built

- **The contract** `prompts/bf-1151-a-ward-room-list-that-could-not-be-read-says-so.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-28 and revised three times (revision 1 after contract review round 1, revision 2 after round 2, revision 3 after code review round 1); the pull request holds revision 3. Revision 2 was committed first as `09ca575edf8bb2146350176fb8dc2850e664a428` (14:32Z), revision 3 as `2b568aae2b3771eecd1c4a5a2486294c1f46a3ba` (15:47Z, before the code). Its review is in Review. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1151: a Ward Room list that could not be read says so.** Four lists of the HXI showed a failed read as an empty list, or as another channel's rows (the thread lists of the Bridge's Communications station and of the System view, the DM channels of the Communications settings and of the Ward Room's DM Log, and a channel's threads). Now each says in its own place that it could not be read, keeps its own earlier rows marked as old (except after a denied answer: there the shared model drops what it held, so the Ward Room's two lists keep their rows without the mark and the thread lists of the Bridge and of the System view lose theirs), and offers Retry where a second read can help. **The modules:** `ui/src/store/wardRoomLists.ts` (RL, new) reads a list and holds its state rules (an error status, a 503, a rejected request, no answer within 15 seconds, a body that is not JSON, a body without the list, a malformed entry, an entry with an empty id and a denied answer, each as the contract's rule 1 says) and numbers the reads of the store's two lists (`ReadOrder`): a list counts unless a newer list was taken, and a failure counts unless a newer read has ended (`useThreadActivity` does not number its reads); `ui/src/components/ui/ListReadLine.tsx` (LL, new) draws the line (it wraps `ResourceStatus`) with Retry: from the next render on, a repeat press sends nothing while its Retry runs (two presses before that render can start two reads: recorded below), the hold is a list of the identities whose Retry runs, and a Retry that goes while it has the focus gives the focus to the line's region (revision 3: only the line whose own Retry had it, read in the render that takes the Retry away); `ui/src/components/bridge/useThreadActivity.ts` (TH, new) reads the thread lists of the Bridge and of the System view. **The store** (`useStore.ts`, ST) keeps `wardRoomThreadsRead` and `wardRoomDmRead` beside its two lists; choosing a channel drops the rows of the channel before it while its own are read, a list read less than 30 seconds ago is shown without a read, and a DM pressed in the log opens at once. `BridgeSystem.tsx`, `FullSystem.tsx`, `BridgeCommunications.tsx`, `WardRoomPanel.tsx` and `WardRoomThreadList.tsx` show the line.
- **The files.** Production (9): `wardRoomLists.ts` (new, 91 lines), `ListReadLine.tsx` (new, 44), `useThreadActivity.ts` (new, 33), `useStore.ts` (53 insertions and 43 deletions), `BridgeSystem.tsx` (6 and 39), `FullSystem.tsx` (8 and 47), `BridgeCommunications.tsx` (7 and 4), `WardRoomPanel.tsx` (20 and 9) and `WardRoomThreadList.tsx` (6 and 1). Tests: 2 new files, `ui/src/components/bridge/__tests__/threadLists.readFailed.bf1151.test.tsx` (TA-1, 246 lines, 27 runs) and `ui/src/components/wardroom/__tests__/WardRoomLists.readFailed.bf1151.test.tsx` (TB-1, 348 lines, 20 runs); 2 existing files changed, the network double `ui/src/components/wardroom/__tests__/wardRoomNetwork.ts` (NW-1, 13 insertions: a DM thread route, `dispose` and `holding`) and `ui/src/__tests__/WardRoomThreadList.multiAgent.test.tsx` (MA-1, 3 insertions: the new field of a store mock), none retired. Thirteen paths in all, 878 insertions and 143 deletions. UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/`, `ui/e2e/` or `ui/dist` changes.
- **Commits** on the branch: the contract at revision 2 `09ca575ed` (14:32Z); the contract at revision 3 `2b568aae2` (15:47Z, after code review round 1); commit 1, the code, `c8b9149d7dc20716e80e21a91ebad2fe3a7bf925` (15:47Z; the thirteen `ui/` paths; tree `83830b852996f8cf8f2a2ea1ac197845345513dc`, `ui` tree `3e6117f26e288055ae8243b5be7264535f3152b2`). The documents are committed later, on the batch's branch.
- **Tests.** **47 new test runs** in 2 new files (TA-1 27, TB-1 20); none retired. The mutation campaign has 40 rows over a baseline of 162 runs (the two new files and, for row 17, `BridgeSystemComms.ad1202` 41 and `FullSystem.test` 74).
- **The files equal the Architect's emitted files by sha256.** Each Builder was a fresh `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly: one for M1 and M2 (14:51Z to 14:59Z; 82 tool calls; a brief with no test run in it), one delta Builder for the repair of code review round 1 (15:26Z, 62 s, three edits), and three for the probe (one wrote the spec and two others made its two repairs; below). The facts record these equalities: after the first Builder the thirteen files equalled the block checker's `oracle-r2` (the orchestrator's check: 13 of 13); after the delta Builder all thirteen equal `oracle-r3` (the orchestrator's check, 13 of 13), and commit 1 is that tree.
- Not changed, as the contract's section 8 lists: the vessel, its routes and their answers; when each list is read (on mount, on an event after 300 ms, every 15 s by the DM log, and on a choice whose list is older than 30 s); the open thread and its own read (BF-1142), the composers (BF-1143), the thread locks (BF-1121); the rank settings and the message search of the Communications settings (BF-1123); `resourceState.ts` and `ResourceStatus.tsx`.

### Red first and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap). Run definitions: **A** = the two new files; **B1** = the 8 files of `ui/src/components/wardroom/__tests__/`; **B2** = 7 files of `ui/src/__tests__/` (`WardRoomDmSync`, `WardRoomThreadDetail.attach`, `WardRoomThreadDetail.shareScreen`, `WardRoomThreadList.multiAgent`, `WardRoomPanel`, `WardRoomPostItem`, `safeMarkdown.surfaces.bf1140`); **C** = `FullSystem.test`, `BridgeSystemComms.ad1202`, `BridgeCommunications.bf1123`, `stations.test` and `convertedAreas.guard`; **D** = `closedSurfaces.ad1202`, `dockedPanels.ad1308s2b`, `useStore.test`, `useStore.chatThreads`, `singleEntry.guard.ad1308`, `crewScopeFetch` and `crewScopeFetch.refusal.f9`; **E** = `BridgeShell.ad1202`, `BridgeEnvironmentFeed.ad1202`, `AgentProfilePanel.threadKeyed` and `layoutCrossing.ad1308s3c`. **The base** (the `ui` tree `3351c9b2f740`, measured on the branch's work tree before any Builder; the figures are in `basecounts.txt` with the orchestrator's records): B1 107, B2 49, C 215, D 89 and E 55 passed, with `not wrapped in act` lines 0 in B1 and B2, 5 in `stations` (C), 1 in `dockedPanels` (D), and in E 20 in `AgentProfilePanel.threadKeyed`, 1 in `layoutCrossing` and 2 in `BridgeEnvironmentFeed`.

| Step | Result |
|---|---|
| The oracle of revision 2 before the build (a scratch tree at `7505c63cd`, 14:44Z to 14:49Z) | `npx tsc -b` exit 0 (19.6 s, peak 1,380 MB); M1 (the three test-side files over the base's code): **45 run, 39 failed, 6 passed**; green A 45, B1 107, B2 49, C 215, D 89, E 55, each file's count equal to the base's, act lines as the base |
| The Builder (14:51Z to 14:59Z; no test run) | thirteen files, 13 of 13 hashes equal to the oracle |
| Code review round 1 (15:17Z) | NOT READY: one P2, the focus return of the Retry line (below); the repair is revision 3 |
| The delta Builder (15:26Z) | `ListReadLine.tsx` and the TA-1 file equal `oracle-r3`; the thirteen working files equal it (the orchestrator's check) |
| My check on commit 1 (the work tree at `c8b9149d7`, 16:06Z to 16:10Z) | `npx tsc -b` exit 0 (31.8 s, peak 1,428 MB); **A 47** (TA-1 27, TB-1 20), B1 107, B2 49, C 215, D 89, E 55 passed: each file's count equals the base's; act lines 5 in `stations`, 1 in `dockedPanels`, 20 + 1 + 2 in E, as on the base |
| M1 on the base once more, the tests of revision 3 (a scratch tree at `7505c63cd`, 16:10Z) | **47 run, 41 failed, 6 passed** (TA-1 27 run, 23 failed and 4 passed; TB-1 20 run, 18 failed and 2 passed): the six that pass are the guards L-2 [Bridge], L-2 [System], L-4, D-3, W-4 and W-8 |

### Campaign of record

The mutation campaign is the 40 rows of the contract's section 6 over a baseline of 162 runs. It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) on the branch's work tree at commit 1 (tree `83830b852996`), with its `ui/` files hash-checked against `oracle-r3`; each row is a one-line `old` to `new` change that the cases its cell names are to kill. Its cases file comes from the verbose logs of the orchestrator's own Runs A and C. A dry run, which executed nothing, read the 40 rows, found each `old` text once in its file, found each named case with runs (the labelled ones by their labels) and its title in its test file, and passed the hash checks. **16:17:25Z to 16:28:34Z (11 minutes 9 seconds), 2026-12-28: the baseline passed 162 of 162; every one of the 40 rows failed the cases its cell names and no named case passed; there were 0 restore failures.** Row 9 (the focus line of LL-1) is killed by L-1, W-1 and W-11; rows 39 (the closure always offers the region) and 40 (it offers the region whichever element had the focus) are the reverted-fix checks of revision 3: row 39 is killed by D-4 and D-5, row 40 by D-5 alone, as the contract says.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE (chunk 1, rows 1 to 40) | none (baseline: the four test files of the campaign) | none | 162 passed (162) | none |
| 1 | `ui/src/store/wardRoomLists.ts` | W-4, W-5, W-14 | 4 failed, 16 passed (20) | **W-14**, W-16, **W-4**, **W-5** |
| 2 | `ui/src/store/wardRoomLists.ts` | W-6 | 1 failed, 19 passed (20) | **W-6** |
| 3 | `ui/src/store/wardRoomLists.ts` | W-9 | 1 failed, 19 passed (20) | **W-9** |
| 4 | `ui/src/store/wardRoomLists.ts` | W-7, W-9, W-11 | 4 failed, 16 passed (20) | **W-11**, W-14, **W-7**, **W-9** |
| 5 | `ui/src/store/wardRoomLists.ts` | D-2, W-7, W-11 | 8 failed, 39 passed (47) | **D-2**, **W-11**, W-13, W-14, W-15, W-16, **W-7**, W-9 |
| 6 | `ui/src/store/wardRoomLists.ts` | L-1 [Bridge, null thread], L-1 [System, null thread] | 4 failed, 23 passed (27) | **L-1** |
| 7 | `ui/src/store/wardRoomLists.ts` | D-1 [an entry without a channel] | 2 failed, 25 passed (27) | **D-1** |
| 8 | `ui/src/store/wardRoomLists.ts` | L-2 [Bridge], D-3, W-8 | 4 failed, 43 passed (47) | **D-3**, **L-2**, W-14, **W-8** |
| 9 | `ui/src/components/ui/ListReadLine.tsx` | L-1, W-1, W-11 | 19 failed, 28 passed (47) | D-5, **L-1**, **W-1**, **W-11** |
| 10 | `ui/src/components/ui/ListReadLine.tsx` | W-11 | 1 failed, 19 passed (20) | **W-11** |
| 11 | `ui/src/components/ui/ListReadLine.tsx` | L-2, D-3, W-8 | 4 failed, 43 passed (47) | **D-3**, **L-2**, **W-8** |
| 12 | `ui/src/components/ui/ListReadLine.tsx` | L-3, W-15 | 4 failed, 43 passed (47) | **L-3**, **W-15**, W-16 |
| 13 | `ui/src/components/ui/ListReadLine.tsx` | W-15 | 2 failed, 18 passed (20) | **W-15**, W-16 |
| 14 | `ui/src/components/ui/ListReadLine.tsx` | W-15 | 1 failed, 19 passed (20) | **W-15** |
| 15 | `ui/src/components/ui/ListReadLine.tsx` | W-11 | 2 failed, 18 passed (20) | **W-11**, W-14 |
| 16 | `ui/src/components/bridge/useThreadActivity.ts` | L-3 | 2 failed, 25 passed (27) | **L-3** |
| 17 | `ui/src/components/bridge/useThreadActivity.ts` | the existing L-B2 (BridgeSystemComms) and L-S2 (FullSystem) | 7 failed, 108 passed (115) | **L-B2**, L-B3, **L-S2**, L-S3, Refresh |
| 18 | `ui/src/components/bridge/BridgeSystem.tsx` | L-1 [Bridge], L-3 [Bridge] | 8 failed, 19 passed (27) | **L-1**, **L-3** |
| 19 | `ui/src/components/bridge/FullSystem.tsx` | L-1 [System], L-3 [System] | 8 failed, 19 passed (27) | **L-1**, **L-3** |
| 20 | `ui/src/components/bridge/FullSystem.tsx` | L-4 | 1 failed, 26 passed (27) | **L-4** |
| 21 | `ui/src/components/bridge/BridgeCommunications.tsx` | D-1 | 4 failed, 23 passed (27) | **D-1** |
| 22 | `ui/src/components/bridge/BridgeCommunications.tsx` | D-1 | 4 failed, 23 passed (27) | **D-1** |
| 23 | `ui/src/components/wardroom/WardRoomPanel.tsx` | W-9, W-10 | 3 failed, 17 passed (20) | **W-10**, W-14, **W-9** |
| 24 | `ui/src/components/wardroom/WardRoomThreadList.tsx` | W-1, W-2 | 4 failed, 16 passed (20) | **W-1**, **W-2** |
| 25 | `ui/src/store/useStore.ts` | W-1, W-2, W-3 | 7 failed, 13 passed (20) | **W-1**, W-15, **W-2**, **W-3** |
| 26 | `ui/src/store/useStore.ts` | W-13 | 1 failed, 19 passed (20) | **W-13** |
| 27 | `ui/src/store/useStore.ts` | W-13 | 1 failed, 19 passed (20) | **W-13** |
| 28 | `ui/src/store/useStore.ts` | W-13 | 1 failed, 19 passed (20) | **W-13** |
| 29 | `ui/src/store/useStore.ts` | W-3 | 3 failed, 17 passed (20) | W-15, **W-3** |
| 30 | `ui/src/store/useStore.ts` | W-4, W-5 | 3 failed, 17 passed (20) | W-16, **W-4**, **W-5** |
| 31 | `ui/src/store/useStore.ts` | W-2, W-3, W-12 | 4 failed, 16 passed (20) | **W-12**, **W-2**, **W-3** |
| 32 | `ui/src/store/useStore.ts` | W-13 | 1 failed, 19 passed (20) | **W-13** |
| 33 | `ui/src/store/useStore.ts` | W-12 | 1 failed, 19 passed (20) | **W-12** |
| 34 | `ui/src/store/useStore.ts` | W-9, W-11 | 3 failed, 17 passed (20) | **W-11**, W-14, **W-9** |
| 35 | `ui/src/store/useStore.ts` | W-14 | 1 failed, 19 passed (20) | **W-14** |
| 36 | `ui/src/components/ui/ListReadLine.tsx` | W-16 | 1 failed, 19 passed (20) | **W-16** |
| 37 | `ui/src/components/ui/ListReadLine.tsx` | W-17 | 1 failed, 19 passed (20) | **W-17** |
| 38 | `ui/src/store/wardRoomLists.ts` | L-1 [Bridge, empty id], L-1 [System, empty id], D-1 [a channel with an empty id] | 3 failed, 24 passed (27) | **D-1**, **L-1** |
| 39 | `ui/src/components/ui/ListReadLine.tsx` | D-4, D-5 | 2 failed, 25 passed (27) | **D-4**, **D-5** |
| 40 | `ui/src/components/ui/ListReadLine.tsx` | D-5 | 1 failed, 26 passed (27) | **D-5** |

### Type check, the whole UI suite and the browser

`npx tsc -b` (through the guarded wrapper): on commit 1 exit 0 (31.8 s, 16:06Z); on the batch's tree, see the suite paragraph.

**The whole UI suite, on the batch's tree.** The three changes of the batch (BF-1149, BF-1150 and BF-1151) were merged onto `origin/main` `e231cd3c10492f86e1f047bb4ab5d1c525614e24` in the work tree `D:\ProbOS-worktrees\speech-hxi-f166` (merge commits `847cb503f`, `9bc1a0361` and `44b4aa3c4a94db8052c5a4bd486aedd2d8e2f2bd`; one conflict, in `ui/src/store/useStore.ts`, resolved by keeping both neighbouring blocks of module-level declarations; head tree `ff656274b89070c4d8f9203c941a079a0c347bb7`, `ui` tree `55125cd55687b7fbce3356ff1a9f2822918bd9c0`; the thirty files that no two of the changes share equal the Architect's emitted files by SHA-256). `npx tsc -b` there: exit 0 (23.6 s, peak 1,454 MB, 17:04Z). Six shards of one worker each through the orchestrator's runner, 2026-12-28 17:04Z to 17:29Z: **608 files, 7,498 passed and 1 skipped** (shard 1: 102 files and 1,197 tests; shard 2: 102 and 1,166; shard 3: 101 and 1,525; shard 4: 101 and 1,199; shard 5: 101 and 1,255; shard 6: 101 files, 1,156 passed and 1 skipped). The base is the `ui` tree `3351c9b2f740` of `origin/main` before the batch, on which the build notes of BF-1148 measured **604 files, 7,400 passed and 1 skipped**; the batch adds 4 files (1, 1 and 2) and 98 tests (BF-1149 23, that is 30 new runs less 7 retired; BF-1150 28; BF-1151 47), and 604 + 4 and 7,400 + 98 are the measured 608 and 7,498. This change's share: 2 test files and 47 tests. One test failed in the first run of shard 2: `MeetingView.framing.ad1364s1a.test.tsx`, F3 ("before the crown is measured the view fits a member of ordinary height": `expected -Infinity to be greater than 0.03`). No file of the batch has Meeting in its name or path; the file passed 7 of 7 when it was run alone, twice on the batch's tree and once on the base's (`origin/main`'s `ui` tree), and the whole of shard 2 passed (102 files, 1,166 tests, 17:31Z to 17:35Z) when it was run again, so it is counted as an intermittent failure of that file and not as a result of the batch.

**The browser probe.** The contract's section 12 names six page rows (P-1 to P-6), run in Chromium at 1280 x 800 from a lab file outside the repository (`bf1151-probe.spec.ts`, with its own Playwright and Vite configuration on port 5251: the full app from the Vite dev server, a real mouse, every request listed and an unlisted one denied and reported, and a label `base` or `cand` that the spec checks against the files of the tree it serves). A fresh `general-purpose` Builder (`claude-sonnet-5.5`) wrote the spec, and a read-only `Diff Reviewer` on `gpt-6.1-sol` reviewed it in three rounds. Round 1 was NOT READY with seven findings (a cancellation credited to a read by a first-in-first-out fallback, no focus assertion before Escape, "brought" judged by the presence of an element, a hard premise that duplicated a judged property, the 17 s and 28 s samples not checked against a window, cleanup errors not recorded, and unused holding functions); a second Builder applied repairs for all seven; round 2 was NOT READY with one P2 (the repair of the window finding was incomplete: the premises bounded the start of a look, so a late finish passed), repaired by a third Builder; round 3 was READY with no finding and `Size findings: 0`. The contract's result table says that the base rows run before M1; both sides ran after commit 1, because the probe's review ran after the build, which does not weaken the base rows (the base is a clean work tree at `7505c63cd`, whose `ui` tree `3351c9b2f740` is also the `ui` tree of `origin/main` before this change). The probe ran twice on 2026-12-28 through the orchestrator's runner (the lab's source made equal to the tree's by file count and SHA-1, a CPU sampler beside it, one worker, every row run). **On the base** (the `ui` tree `3351c9b2f740`, a clean work tree at `7505c63cd`; 19:01:41Z, 27 s, a peak of 2,218 MB) **6 passed**: P-1 ("No threads" is shown), P-3 ("WARD ROOM THREADS (0)" is shown) and P-4 (the first channel's threads under the second channel's name) read as the contract's base column says, and P-2, P-5 and P-6 were recorded as not run there, as the result table says. **On the batch's tree** (the `ui` tree `55125cd55687`, which holds BF-1151's files as committed; 19:02:33Z, 71 s, a peak of 2,237 MB) **6 passed with no failed verdict**: the line of the failed read is in view and says that the read failed or was not answered (P-1, P-2, P-3, P-4, P-6); in the Bridge's Communications station and in the docked Ward Room a click on Retry brings the thread or the list, the focus is in the line's region after Retry, and Escape closes the surface (P-1, P-4); in the System view the table's header cells are not in view (P-3); the Retry control and the line lie inside the 320 px list of the floating Ward Room (P-6); in the DM Log (P-5) the line says Unavailable at 17 s (the look began at 17,006 ms and finished at 17,035 ms after the log's first read) and at 28 s (28,002 and 28,022 ms), the first held read was cancelled by the page, and after the 500 the line is in view, not inside the feed's scrolling box, and the feed is still scrolled. The labels agree with the trees (the candidate holds `wardRoomLists.ts`, `ListReadLine.tsx` and `useThreadActivity.ts`; the base none of them), and no request was denied, no request escaped and no browser error was raised in any row on either tree. **The System view's read of `/api/desktop/status`** (row P-3 records it; no verdict rests on it): the stub counted 22 reads within about 1.3 seconds on the base and 6 within about 0.3 seconds on the batch's tree while the row was open, each answered after 50 ms; that supports the follow-up row of the contract's section 9 (that view reads the status without end).

### Review

The contract's review and the code reviews used a read-only `Diff Reviewer` on `gpt-6.1-sol` (passed explicitly for each agent); each round used a fresh agent. Their reports were saved as files with the orchestrator's records.

**The contract** (three rounds). Round 1: **NOT READY**, 15 findings (three P2, nine P3 and three P4; five of them injected-only), `Size findings: 0`. Its P2 findings: an older Retry could release a newer Retry for a revisited channel; an entry with an empty id was accepted as valid and opened an idle list; the validators did not establish the field types that the consumers render (injected-only; inherited). Revision 1 (the Architect's consult, read only) repaired the first two in the code of the contract: LL keeps every list whose Retry runs until that read ends (LL-1, W-16, W-17), an empty id is a malformed entry (RL-1, L-1, D-1); it also made the network double reject what is still held when a case ends. The third P2 was recorded and not repaired (it is the wrongly typed field of an entry, under Findings recorded). The new runs went from 40 to 45 and the mutation rows from 35 to 38. Round 2 (a delta): **NOT READY**, 7 findings (five P3 and two P4), `Size findings: 0`; revision 2 (26 patches) corrected texts and four comments and no code, and recorded two injected-only conditions (two presses of Retry before the next render; an empty id in the channel list). Round 3 (a delta): **READY**, no finding, `Size findings: 0`.

**The code** (two rounds). Code review round 1 (878 s, over the staged candidate of thirteen files, equal to the oracle): **NOT READY**, one P2 of ordinary reach and a regression, `Size findings: 0`; property 8 did not hold, property 11 did not hold in full, properties 7 and 12 were not checked in full, and the other nine held within the report's stated limits. The finding: `ListReadLine` called `useFocusReturnOnClose(shown.retryable, () => region.current)`, and the shared helper focuses its fallback whenever the Retry goes and the focus is on the page's body, without knowing whose Retry had it. The Communications settings and the Ward Room's DM Log read the same list and can be on screen together from 800 px; a good read takes both Retry controls away in one commit, the Bridge's line (first in the page) took the focus into its own region, and Escape reached the wrong surface; an automatic recovery with the focus on the body for another reason moved the focus into the region too. **The Architect's revision 3** (a read-only consult, 15:19Z to 15:23Z, 25 patches) repaired it by an adapted design: the line reads, in the render that takes its Retry away, whether its region holds the active element, and offers the region as the fallback only then; the shared helper is unchanged; the new cases D-4 and D-5 and the mutation rows 39 and 40 show it. Code review round 2 (693 s, the delta): **READY**, `Size findings: 0`; it traced the repair through the helper's two layout effects and React's commit order, found by source trace that D-4 and D-5 fail against round 1's code and pass with the repair, and that the 25 patches apply once and give revision 3 exactly. Its report says what it did not run: the tests, the compiler, the mutants and the browser; the orchestrator's own runs above did.

### Departures

None from the contract's blocks: the files of every Builder equal the Architect's emitted files by SHA-256 (the orchestrator's checks above). Two departures from the contract's procedure. **The base:** section 7 (step 1) names the base as `origin/main` after BF-1148, BF-1149 and BF-1150. This change was built on `origin/main` `7505c63cd` (BF-1148 merged), which holds neither BF-1149's nor BF-1150's code, because the three go to one gate as a batch; the combination of the three was first measured on the batch's tree (its `ui` tree `55125cd55687`: see the suite and the browser paragraphs). **The browser probe's base rows** ran after commit 1, not before M1 as the contract's result table says (the browser paragraph gives the reason).

### Findings recorded

To be filed on #2034 after the merge, one checklist item each (the contract's section 9): for the main lane, the Ward Room's reads answer an empty list when it is not running (P3, ordinary reach while it starts or is off); the Ward Room's channel list and unread counts hide a failed read (P3, ordinary reach); the Communications header counts a list that was not read as 0 (P4); the profile does not say that the DM list could not be read (P4); a reply in a DM can lose its direct path when the DM list could not be read (P3, narrow reach); a wrongly typed field of an entry can throw while a list is drawn (P2, injected-only; not new); the System view can read `/api/desktop/status` without end (P3, ordinary reach; not new); and Retry reads twice when it is pressed again before the next render (P3, injected-only; new with this change). Rows F167 and F324 are amended. F311, F321 and F388 are closed by this change.
