# BF-1155 -- a page that connects reads the vessel's build queue

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-28. After the first code review (the orchestrator, 2026-12-29): section 5's line on `?raw` guards and section 15's row on them now name the glob guard `singleEntry.guard.ad1308.test.ts`, which allowlists ST and scans BQ. No block, case, row or count changed.
**Revised by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-29. After the host checks: section 7 counted act lines by the `stderr` headers, which count every console line. It now counts the two apart and adds Run B3. Section 5 records the 167 new warnings, and section 9 says why they stay. Text only: no block, case or mutation row changed, and no emitted file.
**Revised by:** the orchestrator, 2026-12-29, after the delta audit of the documents (a count only): the enumeration of `fetch` over the eight suites, in the paragraph at the end of `Absence Verified`, finds one comment, not two (`ChatsPanel.test.tsx:107`). No block, case, row or count changed.

**Status:** revision 3, text only. Revision 1 came after contract review round 1 (two P2, five P3, three P4). Repaired: the e2e spec that the census missed (EF-1), the statements on recovery, warnings, restarts, lost events and reconnects, two counts, and the paths of Runs B1 and B2. Recorded, not repaired, both injected-only: what the check of an entry does not look at, and a late answer after a store reset.
**Issue:** #2034 (F315). It stays open.
**Depends on:** nothing. BF-1153 and BF-1154 may merge before it; no block touches a file of theirs.
**Tests:** 15 new runs in 1 new file. One count in an existing suite changes, three shared test helpers get a route, and six e2e specs list the new request. None is retired.
**Tree of every anchor:** `c4fd2a73d5ce6235bbed2bed684c5efc070d60a9`, `HEAD:ui` = `55125cd55687b7fbce3356ff1a9f2822918bd9c0`. Line numbers are those of this tree; they move in the built files.

## 0. Scope

A page that is loaded, reloaded or reconnected reads the build queue that the vessel holds and shows it once the read succeeds, without waiting for the next queue event. UI only.

**Short names:** **ST** `ui/src/store/useStore.ts`; **BQ** `ui/src/store/buildQueueRead.ts` (new); **RS** `ui/src/utils/resourceState.ts`; **IS** `ui/src/components/IntentSurface.tsx`; **TA** `ui/src/__tests__/buildQueueReload.bf1155.test.tsx` (new); **RC** `ui/src/__tests__/useStore.recreation.test.ts`; **AR** `ui/src/__tests__/helpers/ad1378Routes.ts`; **WN** `ui/src/__tests__/helpers/workItemNetwork.ts`; **WR** `ui/src/components/wardroom/__tests__/wardRoomNetwork.ts`; **EA** `ui/e2e/ad1312s4-administration.spec.ts`; **EB** `ui/e2e/bf1010s2-fault-close-focus.spec.ts`; **EC** `ui/e2e/bf1029-speech-model-status.spec.ts`; **ED** `ui/e2e/bf1064-pending-focus.spec.ts`; **EF** `ui/e2e/bf1027-one-call-speaker.spec.ts`; **EV** `ui/e2e/conversation-viewport.spec.ts`; **BR** `src/probos/routers/build.py`; **BD** `src/probos/build_dispatcher.py`; **WS** `src/probos/ws_event_stream.py`; **RT** `src/probos/runtime.py`.

| Part | Blocks | Runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|---|
| one part | BQ-1, ST-1 to ST-9, AR-1, WN-1, WN-2, WR-1, RC-1, EA-1, EB-1, EC-1, ED-1, EF-1, EV-1, EV-2, TA-1 | 15 | 15 fail | 1 to 14 | 609 files, 7,513 passed |

**Exit rule.** The change lands whole or not at all. Without the notes of the events, a read can put an old list over a newer event; without the fixtures, suites that count their requests fail.

The suite figure adds to 608 files and 7,498 passed on this tree. On a base that holds BF-1153 and BF-1154 (612 files and 7,545 by their own figures) it is 613 files and 7,560. The orchestrator measures the base first.

## 1. Problem

| Premise | Evidence |
|---|---|
| `buildQueue` starts as `null`. Only the events `build_queue_update` and `build_queue_item` set it | ST:1817, 3968-4001 |
| No production UI code reads `GET /api/build/queue` | the search in section 15 |
| The state snapshot of the event stream carries no queue | WS:290-298; RT:2512-2630 |
| The vessel holds the queue and answers it whole | BR:300-324 |
| It sends the whole list after an enqueue and after a reject, and one build when the build ends | BR:268, 292; RT:2239-2257; BD:369-375 |
| **So a build in review shows nowhere after a reload until an event with the whole list, or one for that build, comes** | the rows above |
| A `resync_required` says that events were lost, and queue events can be among them. The store then reads the active game again, but not the queue | WS:650-690; ST:3393-3402 |

**What stays empty after a reload:**

| Surface | What it shows |
|---|---|
| the main chat's Build Queue panel, with Approve and Reject | nothing (IS:1951-2066) |
| the KANBAN tab and its board, with Approve and Reject | the tab is hidden without a list (`ui/src/components/ViewSwitcher.tsx:27-36`) |
| the Operations station's build counts | 0 (`ui/src/components/bridge/BridgeKanban.tsx:42`) |

**Reach.** Ordinary: any page that is loaded or reloaded while the vessel holds a build.

## 2. Solution

### Rules

1. **When.** The store reads the queue once after each `state_snapshot` that it accepts (a page load, a reload, each reconnect) and once after each `resync_required`.
2. **Only the newest read counts.** An older read changes nothing, whichever answers first, and also when the newer one fails. The newer request was sent later, so its answer already holds what an event said before it.
3. **An event during a read wins over that read's answer.** After an event with the whole list the answer is dropped. After an event for one build, that build is taken from the event and the others from the answer. A build that the answer does not list is added after the others.
4. **A good answer** sets `buildQueue` and `missionControlTasks` as the whole-list event does. An empty list sets both to `null`; this also clears builds that the page held from before a vessel restart. The read writes no chat line.
5. **A failed read changes nothing.** A failed read that is still the newest logs one console warning; a read that a newer one replaced is silent. A read fails on an error status, a rejected request, a body that is not JSON, a body without a list, an entry whose id, title, status or error is not text or whose files are not a list, and no answer within 15 s (the limit of RS). Nothing asks again by itself. A successful read after a later snapshot or resync, or an event with the whole list, restores the list. An event for one build restores that build only.
6. The notes of the events live in the newest read. They are dropped when it ends, at most 15 s after it began.

### Why an event wins

The vessel sends queue events in the order of its changes. If the answer is newer than the event, the change that makes it newer has an event of its own, which follows if the vessel emits it and the stream delivers it. Two things break this. The moves to `dispatched` and `building` send no event (BD:143, 183). And the stream drops a queue event that is over its limits, without a resync (WS:104-132, 416-445). After such an overlap the page can show an older state of a build until a later event or read that holds the build, as a page that was connected all along does today.

### Why there is no line on screen

Without a list the panel and the KANBAN tab are not drawn, so they say nothing that a failed read would make untrue. The Operations counts do read 0 then, as today. Section 9 has a row for that.

### What stands where

| Fact | Owner |
|---|---|
| when the queue is read | ST, the snapshot and the resync |
| the request, its time limit and what counts as a failure | RS `readResource`, with BQ's check of the body |
| which answer counts, and the notes of the events | BQ |
| what the store holds for a list | ST `buildQueueShown`, used by both events and by the read |

### Limits

- The vessel's queue is in memory. A vessel restart forgets it (F-97 of #1523). The page then shows no builds once a read after the reconnect succeeds; a failed read keeps what the page showed.
- No build leaves the queue while the vessel runs. So a reloaded page, once its read succeeds, also shows the failed and rejected builds since the vessel started, as the whole-list event does. The KANBAN tab then shows as long as the list holds any build.
- When the vessel has no queue object it answers 200 with an empty list (BR:303-304). The page takes that for an empty queue.
- `dispatched` and `building` reach the page only with a read or a whole-list event.
- A queue event over the stream's limits (WS:32-38) is dropped, and the page keeps its prior state (WS:440-445). Section 9 has the row.
- The check of an entry does not look at `ad_number` or inside the files. An object among the files would stop the panel from drawing (IS:2058-2060), and so would an `ad_number` whose conversion to a number throws (IS:2010). The vessel sends a number and a list of texts (BR:306-322). The whole-list event is not checked at all (ST:3968-3977).
- A late good answer after a store reset would fill the reset store. The page never resets its store (section 5).
- Each connect of each shell, also Compact and Mobile, makes one more GET.
- The store fills `missionControlTasks` also from a snapshot's `tasks` and from `task_created` and `task_updated`. A read replaces that list, as the queue events do. The vessel sends none of them today (section 15).

### Rejected

- **A read when a surface mounts.** Three surfaces would each need one, and the KANBAN tab only shows when a list is already held.
- **A read at the socket's `onopen`.** Until the snapshot the page drops every event (ST:3386-3391), so one could fall between the answer and the snapshot.
- **A read in `useWebSocket`.** It cannot tell an accepted snapshot from a malformed one, and the store's other reads after a snapshot stand in `handleEvent`.
- **A periodic read.** The events keep the page current, except for the two moves without an event and a dropped event.
- **The queue in the vessel's snapshot.** A vessel change, and the route is already there.
- **A read state with Retry, as BF-1151 has.** No surface makes a statement about an unread queue except the counts of section 9.

## 3. The change

Blocks are applied in order. Each SEARCH occurs once at the time it is applied.

**BQ-1.** New file `ui/src/store/buildQueueRead.ts`:

```ts
/* BF-1155 (#2034 F315): the read of the vessel's build queue. The queue's events tell a page only what happens after it
 * connected, so the store asks for the whole list after each state snapshot and each resync. An event that comes while a
 * read is on its way wins over that read's answer: a later change has an event of its own, which follows if the vessel emits
 * it and the stream delivers it. (The moves to `dispatched` and `building` are not reported, and the stream drops a queue
 * event over its limits without a resync.) */
import { readResource } from '../utils/resourceState';
import type { BuildQueueItem } from './types';

const QUEUE_URL = '/api/build/queue';

/** What the queue's events said while one read was on its way. */
interface QueueRead {
  replaced: boolean;
  items: Map<string, BuildQueueItem>;
}

/** The newest read, until it ends. */
let newest: QueueRead | null = null;

const isObject = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null;

/** Checks the id, which matches a build to its events, and what a surface slices, draws or counts: the title, the error, the
 *  status and the files. It does not look at `ad_number` or inside the files, where only an answer that the vessel does not
 *  send could be wrong. */
function isItem(value: unknown): value is BuildQueueItem {
  return isObject(value) && typeof value.id === 'string' && typeof value.title === 'string'
    && typeof value.status === 'string' && typeof value.error === 'string' && Array.isArray(value.file_footprint);
}

function isQueue(body: unknown): body is { items: BuildQueueItem[] } {
  return isObject(body) && Array.isArray(body.items) && body.items.every(isItem);
}

/** An event held the whole list. */
export function noteQueueList(): void {
  if (newest !== null) newest.replaced = true;
}

/** An event held one build. */
export function noteQueueItem(item: BuildQueueItem): void {
  newest?.items.set(item.id, item);
}

/** Reads the queue once. Null when the page keeps what it shows: a newer read was asked for, a whole list came by event
 *  meanwhile, or the queue could not be read. It never rejects. */
export async function readBuildQueue(): Promise<BuildQueueItem[] | null> {
  const read: QueueRead = { replaced: false, items: new Map() };
  newest = read;
  const listed = await readResource(QUEUE_URL, isQueue).then((body) => body.items, () => null);
  if (newest !== read) return null;
  newest = null;
  if (listed === null) console.warn('The build queue could not be read; the page keeps what it shows.');
  if (listed === null || read.replaced) return null;
  const ids = new Set(listed.map((item) => item.id));
  const added = [...read.items.values()].filter((item) => !ids.has(item.id));
  return [...listed.map((item) => read.items.get(item.id) ?? item), ...added];
}
```

**ST-1.** `ui/src/store/useStore.ts`, the import:

```
<<<<<<< SEARCH
import type { ListRead, WardRoomDmChannel } from './wardRoomLists';
=======
import type { ListRead, WardRoomDmChannel } from './wardRoomLists';
import { noteQueueItem, noteQueueList, readBuildQueue } from './buildQueueRead';
>>>>>>> REPLACE
```

**ST-2.** The interface:

```
<<<<<<< SEARCH
  refreshActiveGame: () => Promise<void>;
  retryGame: () => Promise<void>;
=======
  refreshActiveGame: () => Promise<void>;
  /** BF-1155: asks the vessel for its build queue. It never rejects. */
  refreshBuildQueue: () => Promise<void>;
  retryGame: () => Promise<void>;
>>>>>>> REPLACE
```

**ST-3.** What the store holds for a list:

```
<<<<<<< SEARCH
    metadata: { file_footprint: b.file_footprint, commit_hash: b.commit_hash, worktree_path: b.worktree_path },
  }));
}
=======
    metadata: { file_footprint: b.file_footprint, commit_hash: b.commit_hash, worktree_path: b.worktree_path },
  }));
}

/** What the store holds for a build queue: null for an empty one. */
function buildQueueShown(items: BuildQueueItem[]): Pick<HXIState, 'buildQueue' | 'missionControlTasks'> {
  return {
    buildQueue: items.length > 0 ? items : null,
    missionControlTasks: items.length > 0 ? buildQueueToTasks(items) : null,
  };
}
>>>>>>> REPLACE
```

**ST-4.** The action:

```
<<<<<<< SEARCH
  closeGame: () => {
    if (get().activeGame?.status === 'in_progress') return;
=======
  refreshBuildQueue: async () => {
    const items = await readBuildQueue();
    if (items !== null) set(buildQueueShown(items));
  },

  closeGame: () => {
    if (get().activeGame?.status === 'in_progress') return;
>>>>>>> REPLACE
```

**ST-5.** The resync:

```
<<<<<<< SEARCH
        workItemReconciler.observeItemEpoch();
        void get().refreshActiveGame();
        return;
=======
        workItemReconciler.observeItemEpoch();
        void get().refreshActiveGame();
        void get().refreshBuildQueue(); // BF-1155: a queue event can be among the lost ones
        return;
>>>>>>> REPLACE
```

**ST-6.** The end of the snapshot:

```
<<<<<<< SEARCH
        void get().refreshActiveGame();
        break;
      }

      case 'crew_session_projection': {
=======
        void get().refreshActiveGame();
        void get().refreshBuildQueue(); // BF-1155: the snapshot carries no build queue
        break;
      }

      case 'crew_session_projection': {
>>>>>>> REPLACE
```

**ST-7.** The event with the whole list:

```
<<<<<<< SEARCH
        const items = (data.items || []) as BuildQueueItem[];
        set({
          buildQueue: items.length > 0 ? items : null,
          missionControlTasks: items.length > 0 ? buildQueueToTasks(items) : null,
        });
        break;
=======
        const items = (data.items || []) as BuildQueueItem[];
        noteQueueList();
        set(buildQueueShown(items));
        break;
>>>>>>> REPLACE
```

**ST-8.** The event for one build, the note:

```
<<<<<<< SEARCH
        if (!item) break;
        const current = get().buildQueue || [];
=======
        if (!item) break;
        noteQueueItem(item);
        const current = get().buildQueue || [];
>>>>>>> REPLACE
```

**ST-9.** The event for one build, the store:

```
<<<<<<< SEARCH
        set({ buildQueue: [...active, ...terminal].length > 0
          ? [...active, ...terminal] : null,
          missionControlTasks: [...active, ...terminal].length > 0
          ? buildQueueToTasks([...active, ...terminal]) : null,
        });
=======
        set(buildQueueShown([...active, ...terminal]));
>>>>>>> REPLACE
```

The queue is read after the active game on purpose. RC and `GamePanel.test.tsx` line up one-time answers for the game's read, and those must go to it.

### Fixtures

**AR-1.** `ui/src/__tests__/helpers/ad1378Routes.ts`:

```
<<<<<<< SEARCH
/** The one read a `state_snapshot` makes (useStore refreshes the active game): spread it into a route
 *  table whose test calls `installSnapshot`. */
export const SNAPSHOT_ROUTES: Record<string, RouteHandler> = {
  'GET /api/recreation/active': { body: { game: null } },
};
=======
/** The reads a `state_snapshot` makes (useStore refreshes the active game and the build queue): spread them into a route
 *  table whose test calls `installSnapshot`. */
export const SNAPSHOT_ROUTES: Record<string, RouteHandler> = {
  'GET /api/recreation/active': { body: { game: null } },
  'GET /api/build/queue': { body: { status: 'ok', items: [], active_count: 0 } },
};
>>>>>>> REPLACE
```

**WN-1.** `ui/src/__tests__/helpers/workItemNetwork.ts`, the header:

```
<<<<<<< SEARCH
 *   GET  /api/recreation/active
 *        no game; a state snapshot asks for it
=======
 *   GET  /api/recreation/active
 *        no game; a state snapshot asks for it
 *   GET  /api/build/queue
 *        no build; a state snapshot asks for it (BF-1155)
>>>>>>> REPLACE
```

**WN-2.** The route:

```
<<<<<<< SEARCH
    if (url === '/api/recreation/active') return Response.json({ game: null });
=======
    if (url === '/api/recreation/active') return Response.json({ game: null });
    if (url === '/api/build/queue') return Response.json({ status: 'ok', items: [], active_count: 0 });
>>>>>>> REPLACE
```

**WR-1.** `ui/src/components/wardroom/__tests__/wardRoomNetwork.ts`:

```
<<<<<<< SEARCH
  ['GET /api/recreation/active', () => ({ game: null })], // the store asks for it after a snapshot
=======
  ['GET /api/recreation/active', () => ({ game: null })], // the store asks for it after a snapshot
  ['GET /api/build/queue', () => ({ status: 'ok', items: [], active_count: 0 })], // and for this one (BF-1155)
>>>>>>> REPLACE
```

**RC-1.** `ui/src/__tests__/useStore.recreation.test.ts`, the case at line 592. After its second snapshot the store makes one more request, so both counts rise by one:

```
<<<<<<< SEARCH
    expect(recreationState()).toEqual(hydrated);
    expect(fetchMock).toHaveBeenCalledTimes(GAME_TOMBSTONE_LIMIT + 4);
    const confirmation = deferred();
    fetchMock.mockReturnValueOnce(confirmation.promise);
    for (let index = 0; index < 5; index += 1) {
      emit('game_update', snapshot({ game_id: 'confirmed-game', revision: 3 }), 'b'.repeat(32));
    }
    expect(fetchMock).toHaveBeenCalledTimes(GAME_TOMBSTONE_LIMIT + 5);
=======
    expect(recreationState()).toEqual(hydrated);
    expect(fetchMock).toHaveBeenCalledTimes(GAME_TOMBSTONE_LIMIT + 5); // one is the build queue after the snapshot (BF-1155)
    const confirmation = deferred();
    fetchMock.mockReturnValueOnce(confirmation.promise);
    for (let index = 0; index < 5; index += 1) {
      emit('game_update', snapshot({ game_id: 'confirmed-game', revision: 3 }), 'b'.repeat(32));
    }
    expect(fetchMock).toHaveBeenCalledTimes(GAME_TOMBSTONE_LIMIT + 6);
>>>>>>> REPLACE
```

**EA-1.** `ui/e2e/ad1312s4-administration.spec.ts`:

```
<<<<<<< SEARCH
    ['GET /api/recreation/active', answer({ game: null })],
=======
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/build/queue', answer({ status: 'ok', items: [], active_count: 0 })],
>>>>>>> REPLACE
```

**EB-1.** `ui/e2e/bf1010s2-fault-close-focus.spec.ts`:

```
<<<<<<< SEARCH
    ['GET /api/recreation/active', answer({ game: null })],
=======
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/build/queue', answer({ status: 'ok', items: [], active_count: 0 })],
>>>>>>> REPLACE
```

**EC-1.** `ui/e2e/bf1029-speech-model-status.spec.ts`:

```
<<<<<<< SEARCH
    ['GET /api/recreation/active', answer({ game: null })],
=======
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/build/queue', answer({ status: 'ok', items: [], active_count: 0 })],
>>>>>>> REPLACE
```

**ED-1.** `ui/e2e/bf1064-pending-focus.spec.ts`:

```
<<<<<<< SEARCH
    ['GET /api/recreation/active', answer({ game: null })],
=======
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/build/queue', answer({ status: 'ok', items: [], active_count: 0 })],
>>>>>>> REPLACE
```

**EF-1.** `ui/e2e/bf1027-one-call-speaker.spec.ts`:

```
<<<<<<< SEARCH
    ['GET /api/recreation/active', answer({ game: null })],
=======
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/build/queue', answer({ status: 'ok', items: [], active_count: 0 })],
>>>>>>> REPLACE
```

**EV-1.** `ui/e2e/conversation-viewport.spec.ts`, the comment:

```
<<<<<<< SEARCH
    // Denied: the Bridge's polls (approvals, faults, config, voice, extensions, recreation,
=======
    // Denied: the store's read of the build queue after a snapshot (BF-1155), which this test does not
    // exercise, the Bridge's polls (approvals, faults, config, voice, extensions, recreation,
>>>>>>> REPLACE
```

**EV-2.** The list:

```
<<<<<<< SEARCH
    expect([...new Set(deniedHttp)].sort()).toEqual([
      'GET /api/capability-requests/actionable',
=======
    expect([...new Set(deniedHttp)].sort()).toEqual([
      'GET /api/build/queue',
      'GET /api/capability-requests/actionable',
>>>>>>> REPLACE
```

## 4. Tests

One new file. The store, the socket hook and the surfaces are real. Only `fetch` and `WebSocket` are doubled. The file lists its routes, and a case fails when another request was made.

| Case | What it asserts | On the base |
|---|---|---|
| Q-1 | a fresh page with the chat open: no read when the socket opens, one after the snapshot; then the build, one Approve and one Reject show, and no chat line was added | fails: no read |
| Q-2 | the KANBAN tab, the board's "1 task", Approve and Reject show after the read | fails: no tab |
| Q-3 | after a drop and a reconnect the page reads again; the build stays until the answer, and an empty answer clears both fields | fails: no first list |
| Q-4 | a resync reads again and takes the answer | fails: no first list |
| Q-5 (5) | a second read that fails keeps the list and warns once: a 500 that holds an empty list, a rejected request, a body that is not JSON, a body without a list, an entry without its files | fails: no first list |
| Q-6 | no answer: nothing at 14 s, one warning at 15 s, no second read, and an event still shows its build; the answer is left to the teardown | fails at the premise: no read |
| Q-7 | a whole list by event during the read stands, and the older answer is dropped | fails at the premise: no read was held |
| Q-8 | builds by event during the read win over the answer's, a build that only the event had stays, and the answer's other builds are added | fails at the premise: no read was held |
| Q-9 (2) | a second connect during a read, the older answer last or first: only the newer counts | fails at the premise: no read was held |
| Q-10 | the newer read fails and then the older one answers: the page keeps what it showed, with one warning | fails: no first list |

15 runs. On the base all 15 fail, because the page never asks for the queue. What Q-7 to Q-10 say about the order of answers is shown by rows 3 to 9 of section 6.

**Held answers.** Each is `planned` until the page asks for it, then `held`, then `answered`. The teardown unmounts first. Then it settles every one, also after a failed assertion, with a 500, which changes nothing. Then it asserts that none is `held`. Q-6 leaves its answer to the teardown.

**TA-1.** New file `ui/src/__tests__/buildQueueReload.bf1155.test.tsx`:

```tsx
/** BF-1155 (#2034 F315): a page that connects reads the vessel's build queue. The store, the socket hook and the surfaces are
 * real. `fetch` answers the queue's planned replies and the routes in READS, and a request for anything else fails the case. */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, renderHook, screen } from '@testing-library/react';
import { FullKanban } from '../components/bridge/FullKanban';
import { IntentSurface } from '../components/IntentSurface';
import { ViewSwitcher } from '../components/ViewSwitcher';
import { useWebSocket } from '../hooks/useWebSocket';
import type { BuildQueueItem } from '../store/types';
import { useStore } from '../store/useStore';

type Reply = () => Response | Promise<Response>;

/** An answer that waits until `settle` is called. */
interface HeldReply {
  state: 'planned' | 'held' | 'answered';
  reply: Reply;
  settle: (response: Response) => void;
}

const QUEUE = '/api/build/queue';
const UNREAD = 'The build queue could not be read; the page keeps what it shows.';
const FIRST = 'a'.repeat(32);
const SECOND = 'b'.repeat(32);
/** What the store asks for after a snapshot, and what the main chat asks for when it mounts. */
const READS: Record<string, unknown> = {
  '/api/recreation/active': { game: null },
  '/api/wardroom/dms': [],
  '/api/capability-requests/actionable': { view: 'actionable', requests: [] },
  '/api/skill-requests?status=pending': { requests: [] },
  '/api/system/extensions': { commercial_loaded: false, providers: [], hooks: [], pre_intent_auth_hooks: [] },
};

class FakeSocket {
  static all: FakeSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor() {
    FakeSocket.all.push(this);
  }

  close(): void {}
}

/** The answers to the reads of the queue, in order. */
let replies: Reply[] = [];
let heldReplies: HeldReply[] = [];
let queueReads = 0;
let unexpected: string[] = [];
let sequence = 0;
let warnings: string[] = [];

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
});
const build = (id: string, status: BuildQueueItem['status']): BuildQueueItem => ({
  id, title: `Build ${id}`, ad_number: 0, status, priority: 5, worktree_path: '', builder_id: '',
  error: status === 'failed' ? 'rejected by Captain' : '', file_footprint: ['ui/src/a.ts'], commit_hash: '',
});
const answer = (...items: unknown[]): Response => json({ status: 'ok', items, active_count: items.length });
const good = (...items: unknown[]): Reply => () => answer(...items);
const failure = (): Response => json({ status: 'ok', items: [] }, 500);

function respond(url: string): Response | Promise<Response> {
  if (url in READS) return json(READS[url]);
  if (url === QUEUE) {
    queueReads += 1;
    const reply = replies.shift();
    if (reply) return reply();
  }
  unexpected.push(url);
  throw new TypeError(`no reply planned for ${url}`);
}

/** As the browser does, a request rejects when its signal aborts. */
async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const aborted = new Promise<never>((_resolve, reject) => {
    init?.signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')));
  });
  return Promise.race([respond(`${init?.method && init.method !== 'GET' ? `${init.method} ` : ''}${String(input)}`), aborted]);
}

function hold(): HeldReply {
  let settle: (response: Response) => void = () => {};
  const response = new Promise<Response>((resolve) => { settle = resolve; });
  const held: HeldReply = {
    state: 'planned',
    reply: async () => {
      held.state = 'held';
      const value = await response;
      held.state = 'answered';
      return value;
    },
    settle,
  };
  heldReplies.push(held);
  return held;
}

async function pass(ms = 0): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    for (let turn = 0; turn < 5; turn += 1) await vi.advanceTimersByTimeAsync(0);
  });
}

const socket = (): FakeSocket => FakeSocket.all[FakeSocket.all.length - 1];

async function send(type: string, data: Record<string, unknown>, generation = FIRST): Promise<void> {
  sequence += 1;
  const data_ = JSON.stringify({ type, data, timestamp: 1, stream: { generation, sequence } });
  act(() => { socket().onmessage?.({ data: data_ }); });
  await pass();
}

async function open(): Promise<void> {
  act(() => { socket().onopen?.(); });
  await pass();
}

async function connect(generation = FIRST): Promise<void> {
  await open();
  await send('state_snapshot', {
    agents: [], connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0,
  }, generation);
}

/** The socket drops, and the hook opens the next one after its first delay. */
async function drop(): Promise<void> {
  const before = FakeSocket.all.length;
  act(() => { socket().onclose?.(); });
  await pass(1000);
  expect(FakeSocket.all).toHaveLength(before + 1);
}

async function settle(held: HeldReply, response: Response): Promise<void> {
  held.settle(response);
  await pass();
}

const page = (): void => { renderHook(() => useWebSocket()); };
const shown = (): string[] => (useStore.getState().buildQueue ?? []).map((item) => `${item.id} ${item.status}`);
const tasks = (): string[] => (useStore.getState().missionControlTasks ?? []).map((task) => `${task.id} ${task.status}`);
const warned = (): number => warnings.filter((text) => text === UNREAD).length;

function ChatPage() {
  useWebSocket();
  return <IntentSurface />;
}

function StagePage() {
  useWebSocket();
  return <><ViewSwitcher /><FullKanban /></>;
}

beforeEach(() => {
  vi.useFakeTimers();
  FakeSocket.all = [];
  replies = [];
  heldReplies = [];
  queueReads = 0;
  unexpected = [];
  sequence = 0;
  warnings = [];
  localStorage.clear();
  useStore.setState(useStore.getInitialState(), true);
  useStore.setState({ chatHistory: [] });
  vi.spyOn(console, 'warn').mockImplementation((...parts: unknown[]) => { warnings.push(String(parts[0])); });
  vi.stubGlobal('fetch', vi.fn(network));
  vi.stubGlobal('WebSocket', FakeSocket);
});

afterEach(async () => {
  cleanup();
  // Also after a failed assertion: no held answer stays open. A failure changes nothing that the page holds.
  for (const held of heldReplies) held.settle(failure());
  await pass();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
  expect(unexpected).toEqual([]);
  expect(heldReplies.map((held) => held.state)).not.toContain('held');
});

describe('BF-1155: a page that connects shows the build queue', () => {
  it('Q-1 a fresh page shows a build in review in the main chat, with Approve and Reject', async () => {
    replies = [good(build('b-1', 'reviewing'))];
    render(<ChatPage />);
    fireEvent.click(screen.getByText(/Ask ProbOS/));
    await open();
    expect(queueReads).toBe(0);

    await connect();
    expect(queueReads).toBe(1);
    expect(screen.getAllByText('Build b-1')).toHaveLength(1);
    expect(screen.getAllByText('Approve')).toHaveLength(1);
    expect(screen.getAllByText('Reject')).toHaveLength(1);
    expect(useStore.getState().chatHistory).toEqual([]);
  });

  it('Q-2 a fresh page offers KANBAN, and the board has the build', async () => {
    replies = [good(build('b-1', 'reviewing'))];
    useStore.setState({ mainViewer: 'work' });
    render(<StagePage />);
    expect(screen.queryByText('KANBAN')).toBeNull();

    await connect();
    expect(screen.getAllByText('KANBAN')).toHaveLength(1);
    expect(screen.getAllByText('1 task')).toHaveLength(1);
    expect(screen.getAllByText('Approve')).toHaveLength(1);
    expect(screen.getAllByText('Reject')).toHaveLength(1);
  });

  it('Q-3 a reconnect reads again, and an empty queue clears the page', async () => {
    const second = hold();
    replies = [good(build('b-1', 'reviewing')), second.reply];
    page();
    await connect();
    expect(shown()).toEqual(['b-1 reviewing']);

    await drop();
    await connect(SECOND);
    expect(second.state).toBe('held');
    expect(shown()).toEqual(['b-1 reviewing']);

    await settle(second, answer());
    expect(useStore.getState().buildQueue).toBeNull();
    expect(useStore.getState().missionControlTasks).toBeNull();
    expect(queueReads).toBe(2);
    expect(warned()).toBe(0);
  });

  it('Q-4 a resync reads again', async () => {
    replies = [good(build('b-1', 'queued')), good(build('b-1', 'reviewing'))];
    page();
    await connect();
    expect(shown()).toEqual(['b-1 queued']);

    await send('resync_required', {});
    expect(queueReads).toBe(2);
    expect(shown()).toEqual(['b-1 reviewing']);
    expect(tasks()).toEqual(['b-1 review']);
  });

  it.each<{ name: string; reply: Reply }>([
    { name: 'a 500 that holds an empty list', reply: failure },
    { name: 'a rejected request', reply: () => Promise.reject(new TypeError('Failed to fetch')) },
    { name: 'not JSON', reply: () => new Response('<html></html>', { status: 200 }) },
    { name: 'no list', reply: () => json({ status: 'ok' }) },
    { name: 'an entry without its files', reply: good({ ...build('b-2', 'reviewing'), file_footprint: null }) },
  ])('Q-5 [$name] a failed read keeps what the page shows', async ({ reply }) => {
    replies = [good(build('b-1', 'reviewing')), reply];
    page();
    await connect();
    expect(shown()).toEqual(['b-1 reviewing']);
    expect(warned()).toBe(0);

    await send('resync_required', {});
    expect(queueReads).toBe(2);
    expect(shown()).toEqual(['b-1 reviewing']);
    expect(tasks()).toEqual(['b-1 review']);
    expect(warned()).toBe(1);
  });

  it('Q-6 a read without an answer ends after 15 s, and the events still count', async () => {
    const held = hold();
    replies = [held.reply];
    page();
    await connect();
    expect(held.state).toBe('held');

    await pass(14_000);
    expect(warned()).toBe(0);
    await pass(1_000);
    expect(warned()).toBe(1);
    expect(shown()).toEqual([]);

    await send('build_queue_item', { item: build('b-1', 'reviewing') });
    expect(shown()).toEqual(['b-1 reviewing']);
    expect(queueReads).toBe(1);
  });
});

describe('BF-1155: which answer counts', () => {
  it('Q-7 a whole list by event stands over the answer of a read that was on its way', async () => {
    const held = hold();
    replies = [held.reply];
    page();
    await connect();
    expect(held.state).toBe('held');

    await send('build_queue_update', { items: [build('b-2', 'reviewing')] });
    expect(shown()).toEqual(['b-2 reviewing']);

    await settle(held, answer(build('b-1', 'reviewing')));
    expect(shown()).toEqual(['b-2 reviewing']);
    expect(tasks()).toEqual(['b-2 review']);
    expect(warned()).toBe(0);
  });

  it('Q-8 builds by event stand over the same builds of the answer, and the other builds are added', async () => {
    const held = hold();
    replies = [held.reply];
    page();
    await connect();
    expect(held.state).toBe('held');

    await send('build_queue_item', { item: build('b-1', 'reviewing') });
    await send('build_queue_item', { item: build('b-3', 'failed') });
    expect(shown()).toEqual(['b-1 reviewing', 'b-3 failed']);

    await settle(held, answer(build('b-1', 'queued'), build('b-2', 'reviewing')));
    expect(shown()).toEqual(['b-1 reviewing', 'b-2 reviewing', 'b-3 failed']);
    expect(tasks()).toEqual(['b-1 review', 'b-2 review', 'b-3 failed']);
  });

  it.each(['last', 'first'])('Q-9 [the older answers %s] after a second connect only the newer read counts', async (order) => {
    const older = hold();
    const newer = hold();
    replies = [older.reply, newer.reply];
    page();
    await connect();
    expect(older.state).toBe('held');
    await drop();
    await connect(SECOND);
    expect(newer.state).toBe('held');

    if (order === 'first') {
      await settle(older, answer(build('b-1', 'reviewing')));
      expect(shown()).toEqual([]);
    }
    await settle(newer, answer(build('b-2', 'reviewing')));
    expect(shown()).toEqual(['b-2 reviewing']);
    if (order === 'last') await settle(older, answer(build('b-1', 'reviewing')));
    expect(shown()).toEqual(['b-2 reviewing']);
    expect(older.state).toBe('answered');
    expect(warned()).toBe(0);
  });

  it('Q-10 when the newer read fails, an older answer does not take its place', async () => {
    const older = hold();
    const newer = hold();
    replies = [good(build('b-0', 'reviewing')), older.reply, newer.reply];
    page();
    await connect();
    expect(shown()).toEqual(['b-0 reviewing']);
    await send('resync_required', {});
    await send('resync_required', {});
    expect([older.state, newer.state]).toEqual(['held', 'held']);

    await settle(newer, failure());
    expect(shown()).toEqual(['b-0 reviewing']);
    expect(warned()).toBe(1);

    await settle(older, answer(build('b-1', 'reviewing')));
    expect(older.state).toBe('answered');
    expect(shown()).toEqual(['b-0 reviewing']);
    expect(warned()).toBe(1);
  });
});
```

In Q-1 `connect()` opens the socket a second time; the hook's `onopen` only sets the first delay and the connection flag again.

## 5. Enumeration

**Readers of `buildQueue`** in production: IS:149 and 1951-2066 only.
**Readers of `missionControlTasks`:** `FullKanban.tsx:87`, `BridgeKanban.tsx:42`, `ViewSwitcher.tsx:9, 16, 27`, `ui/src/navigation/host.ts:86`. None changes.
**Where the snapshot reaches the store:** `useWebSocket()` in `ui/src/App.tsx:50`, `ui/src/CompactApp.tsx:57` and `ui/src/MobileShell.tsx:84`.
**Store resets:** no production code resets the store. In a test, a read that ends after a reset sets the queue only if its double answers with a good list.
**`?raw` guards:** `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts:9-15` loads every production source of `ui/src` as raw text (`import.meta.glob` with `?raw`, eager: the only such glob in `ui/src` and `ui/e2e`) and scans it for the three names `openAgentProfile`, `openGroupChatThread` and `openWardRoom`. ST is on its allowlist (`:15`: exempt from the scan; its presence is asserted at `:39-42`), and BQ enters the scanned population: it uses none of the three names. No other `?raw` import names `useStore`.

**Unit suites that send a snapshot or a resync, and so see one more GET:**

| Suites | What their double does with it | Edit |
|---|---|---|
| `CompactApp.hearing`, `HearingStatus` (`.test`, `.edges`, `.inset`, `.micLabel`), `CameraLiveIndicator.inset`, `AgentProfilePanel.lessonsNav`, `ProfileLessonsTab`, `useHearingStore`, `useLessonsStore` | fails the teardown on a request without a route | AR-1 |
| `workTabMoves.bf1149` (`workItemChanges.bf1146` and `WorkBoard.createForms.bf1147` share the helper and send none) | keeps it in `unexpected` | WN-1, WN-2 |
| `WardRoomThread.onScreen.bf1142` | fails on a request without a route | WR-1 |
| `useStore.recreation` | rejects it; one case counts all requests | RC-1 |
| `BuildQueueApprove.bf937`, `BuildReview.bf978`, `GamePanel`, `IntentSurface.wakeWordLoop.bf1103`, `WardRoomPanel`, `WorkStateReconciliation.issue1375`, `liveToolProgress.shells`, `useStore.test`, `BridgeNotifications`, `ChatsPanel`, `LiveToolProgress`, `ProfileChatTab` (`.bf720`, `.crewSession`, `.groupReplyIdentity`), `useWebSocket.test`, `useWebSocket.identity`, `navigationPaths.ad1308`, and in `ui/src/store/__tests__/`: `bf703LiveRefreshShells`, `bf720LiveDropInstrumentation`, `crewSessionLiveRefresh`, `liveToolProgress`, `workItemReconciliation` | rejects it, throws, or answers an error or another body; no assertion counts it | none |

In the last row the read mostly fails, which changes no state and, if it is still the newest read, prints one `console.warn` line. The same holds for `useStore.recreation`, and for the suites that have no double for `fetch`.

**Measured by the orchestrator, 2026-12-29:** Runs B1 and B2 print 49 `stderr` headers on the base and 216 on the candidate. All 167 new ones are this warning, in 12 suites: `useStore.recreation` 59, `GamePanel` 31, `liveToolProgress.shells` 18, `useStore.test` 18, `BuildReview.bf978` 8, `workItemReconciliation` 8, `useWebSocket.test` 7, `WorkStateReconciliation.issue1375` 7, `IntentSurface.wakeWordLoop.bf1103` 4, `useWebSocket.identity` 4, `BuildQueueApprove.bf937` 2, `BridgeNotifications` 1. The act lines are 192 on both sides, and no count of passed cases moved. The suites get no route: section 9 says why.

**E2e census.** No spec names `/api/build`. CI does not run Playwright. Method: Grep over the 38 specs of `ui/e2e` for `installIssue1369Isolation`, `routeWebSocket`, `state_snapshot`, `mockChatApi` and `api/recreation/active`, then for each list of denied, aborted, blocked or unexpected requests and the assertions over it. Each spec stands in one row.

| Specs | What their handler does | Edit |
|---|---|---|
| EA, EB, EC, ED | record a request without a route and assert that none was | one route each |
| EF | denies and records it, and asserts that nothing but the audio of a synthesis was denied (`:302-319`) | EF-1 |
| EV | its own double aborts it and asserts the exact list of denied reads; its other tests use `installIssue1369Isolation` and look in the denied list only for writes and `/owned-steps` | EV-1, EV-2 |
| the other 16 users of `installIssue1369Isolation`: `ad1202-bridge-shell`, `ad1202-bridge-stations`, `ad1308-crew-room`, `ad1308s2-host`, `ad1308s2b-band`, `ad1308s2c-canvas-miss`, `ad1308s3a-lifecycle`, `ad1308s3b-shells`, `ad1308s3c-layout`, `ad1308s3d-rooms`, `ad1308s3e-closing`, `ad1312s1a-crew`, `ad1312s1b-records`, `ad1312s2-knowledge`, `ad1312s3-settings`, `ad738f-voice-picker` | abort it and record it; they attach the list or look in it only for writes, threads, search or a request that they name | none |
| `agent-telemetry`, `fault-visibility` | abort it and record it in a list that nothing asserts to be empty | none |
| `live-tool-progress` | answers it with a 404 and records it in a list that no assertion reads | none |
| `consulted-evidence` | sends it to the test's own backend; its list of requests is looked in only for threads and traces | none |
| `ad1192-owned-steps` | lets it through to the test's own servers; its list of violations holds only foreign origins and live surfaces | none |
| `crew-session-live-refresh`, `group-reply-identity`, `room-attachments`, `capability-fulfilment-retry` | abort it; no assertion looks at it | none |
| `approval-ui` and the remaining users of `mockChatApi`: `add-people`, `audio-output-control`, `draggable-chats`, `group-chat-open`, `meeting-avatars`, `mobile-shell` | send no snapshot | none |

## 6. Mutation table

14 rows. Each `old` is one line or a part of one. It occurs once in its file on the final tree, also without its leading and trailing spaces. "(none)" removes it. A case named without a bracket means every run of that case. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | ST | `void get().refreshBuildQueue(); // BF-1155: the snapshot carries no build queue` | (none) | Q-1, Q-2, Q-3 |
| 2 | ST | `void get().refreshBuildQueue(); // BF-1155: a queue event can be among the lost ones` | (none) | Q-4, Q-5, Q-10 |
| 3 | BQ | `if (newest !== read) return null;` | (none) | Q-9, Q-10 |
| 4 | BQ | `if (listed === null \|\| read.replaced) return null;` | `if (listed === null) return null;` | Q-7 |
| 5 | ST | `noteQueueList();` | (none) | Q-7 |
| 6 | ST | `noteQueueItem(item);` | (none) | Q-8 |
| 7 | BQ | `return [...listed.map((item) => read.items.get(item.id) ?? item), ...added];` | `return [...listed, ...added];` | Q-8 |
| 8 | BQ | `return [...listed.map((item) => read.items.get(item.id) ?? item), ...added];` | `return listed.map((item) => read.items.get(item.id) ?? item);` | Q-8 |
| 9 | BQ | `const added = [...read.items.values()].filter((item) => !ids.has(item.id));` | `const added = [...read.items.values()];` | Q-8 |
| 10 | BQ | `&& typeof value.status === 'string' && typeof value.error === 'string' && Array.isArray(value.file_footprint);` | `&& typeof value.status === 'string' && typeof value.error === 'string';` | Q-5 [an entry without its files] |
| 11 | ST | `missionControlTasks: items.length > 0 ? buildQueueToTasks(items) : null,` | `missionControlTasks: null,` | Q-2, Q-4, Q-8 |
| 12 | ST | `buildQueue: items.length > 0 ? items : null,` | `buildQueue: items,` | Q-3 |
| 13 | ST | `if (items !== null) set(buildQueueShown(items));` | `set(buildQueueShown(items ?? []));` | Q-5, Q-7, Q-10 |
| 14 | BQ | `if (listed === null) console.warn('The build queue could not be read; the page keeps what it shows.');` | (none) | Q-5, Q-6, Q-10 |

- In row 4 the two characters `\|\|` stand for the operator "or"; the backslashes belong to this table.
- `newest = null;` has no row. Without it the notes of later events stay until the next read, which changes nothing on the page.
- `Array.isArray(body.items)` has no row. Without it the check throws inside `requestResource`, which takes that for a failed read.
- The 15 s limit belongs to RS and has no row; Q-6 shows it.

The campaign runs once, on the reviewed tree. Its baseline is TA, 15 runs. Record the base tree and the sha256 of BQ and ST.

## 7. Milestones

One Builder delegation, about 15 tool calls; stop and report at 40. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a browser, a compiler or tests waits until the host is free: no gate of either lane runs, and the other lane has not asked for a quiet host.

**Before M1,** the orchestrator:

1. **Re-anchors.** Run `git diff --stat c4fd2a73d origin/main --` over every file of the short names. Empty: go on. Any hunk goes to the Architect. Repeat the searches of section 5 and of Absence Verified, also over the test files that BF-1153 and BF-1154 add; a new hit goes to the Architect.
2. **Records** the sha256 of each file that the blocks produce.
3. **Runs the page of section 12 on the base,** and the six e2e specs (EA, EB, EC, ED, EF, EV) on the base, each with its own configuration. A spec that fails there counts as not run, and its result says so.
4. **Applies all blocks** in a scratch tree and runs `npx tsc -b` (tests included, `strict`), the red table (M1) and the green table (M2). On the green tree it also runs Q-6 once without the teardown's `for` line: it must fail. A type message, a count that differs or a background GET that `READS` misses goes to the Architect before the Builder starts.
5. **Measures the base counts** and the `not wrapped in act` lines of each file of Runs B1 and B2, and the whole suite's base.

| Run | Files |
|---|---|
| A (1) | TA |
| B1 (15) | in `ui/src/__tests__/`: `useStore.recreation`, `workTabMoves.bf1149`, `CompactApp.hearing`; `workItemChanges.bf1146`, `WorkBoard.createForms.bf1147`; in `ui/src/components/wardroom/__tests__/`: `WardRoomThread.onScreen.bf1142`; in `ui/src/components/perception/__tests__/`: `HearingStatus` (`.test`, `.edges.ad1308s3c`, `.inset.ad1308s2b`, `.micLabel.ad1435`), `CameraLiveIndicator.inset.ad1308s3c`; in `ui/src/components/profile/__tests__/`: `AgentProfilePanel.lessonsNav.ad1308`, `ProfileLessonsTab`; in `ui/src/store/__tests__/`: `useHearingStore`, `useLessonsStore` |
| B2 (12) | in `ui/src/__tests__/`: `BuildQueueApprove.bf937`, `BuildReview.bf978`; in `ui/src/components/bridge/__tests__/`: `BuildReview.bf1122`; in `ui/src/__tests__/`: `GamePanel`, `useStore.test`; in `ui/src/hooks/`: `useWebSocket.test`, `useWebSocket.identity.ad1308s3e`; in `ui/src/__tests__/`: `WorkStateReconciliation.issue1375`; in `ui/src/store/__tests__/`: `workItemReconciliation`; in `ui/src/components/bridge/__tests__/`: `BridgeNotifications.test`; in `ui/src/__tests__/`: `liveToolProgress.shells`, `IntentSurface.wakeWordLoop.bf1103` |

Each run is guarded: one worker, the lane's memory cap and time limit.

**Counts, to be measured.** I counted only the lines that begin a case in each file, with Grep for ``^\s*(it|test)(\.each)?[(<`]``. A table case counts once there, so these are lower bounds, in the order of the table above. The orchestrator measures the real counts:

| Run | On the base | After M2 |
|---|---|---|
| A | new file | 15 |
| B1 | 36, 10, 8; 13, 9, 13, 64, 4, 4, 8, 5, 2, 78, 56, 29 | as measured on the base |
| B2 | 7, 2, 5, 20, 52, 8, 4, 30, 91, 20, 9, 4 | as measured on the base |

**Run B3 (11),** once on the base and once on the candidate, for the console lines of the other suites that send a snapshot or a resync: in `ui/src/__tests__/`: `WardRoomPanel.test`; in `ui/src/components/chats/__tests__/`: `ChatsPanel.test`; in `ui/src/components/profile/__tests__/`: `LiveToolProgress.test`, `ProfileChatTab.bf720`, `ProfileChatTab.crewSession`, `ProfileChatTab.groupReplyIdentity`; in `ui/src/store/__tests__/`: `bf703LiveRefreshShells`, `bf720LiveDropInstrumentation`, `crewSessionLiveRefresh`, `liveToolProgress`; in `ui/src/navigation/__tests__/`: `navigationPaths.ad1308`. Its passed counts must equal the base.

**Console lines.** Read them from the stderr log of `--reporter=verbose`, for each file, and count two things apart: the lines `not wrapped in act`, and the `stderr | <file>` headers, which count every console line.

- TA is expected to read 0 of both.
- In B1, B2 and B3 the act lines must equal the base.
- In B1, B2 and B3 the headers may rise only by the warning of BQ-1: the rise in a file must equal the number of those warnings in it. Record the number.
- Any other new line, a rise of the act lines, or an `Unhandled Errors` section goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | AR-1, WN-1, WN-2, WR-1, RC-1 and TA-1 on the base; Runs A and B1 | A 15 run, 15 fail; in B1 one case of `useStore.recreation` fails (the one at line 592, on its first changed count), everything else as on the base |
| M2 | BQ-1, ST-1 to ST-9 and the e2e blocks; Runs A, B1 and B2 | A 15, B1 and B2 as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign, the six e2e specs, the page's rows on the candidate | exit 0; section 12's counts; 14 rows killed; each spec as on the base; section 12's result table |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The vessel: the queue, its routes, its events and its snapshot.
- What the two events do to the store, their chat lines and the order of the builds after an event.
- Approve and Reject (BF-1122), the chat's other approvals (BF-1150) and their answers.
- The layouts of the panel, KANBAN, the view switcher and the Bridge.
- The read of the active game, the socket hook and its reconnects.
- The files of BF-1153 and BF-1154.

## 9. Follow-ups (not here)

All by reading. Search for duplicates before filing.

**Closed by this change,** after the merge: F315 on #2034.

**New rows for #2034:**

- **The Operations station counts 0 builds while the queue is unread or could not be read** (P4, ordinary reach). `BridgeKanban.tsx:42` takes `null` for an empty list. The repair needs a read state beside the list.
- **A comment promises an auto-clear that the code does not do** (P4). ST:3990 says that merged and failed builds older than 30 s are removed; the lines below it only sort them last.

**Recorded from the host checks of 2026-12-29, not to be filed:** the warning of a failed read shows in the console output of suites that do not answer the queue's route (section 5). It is rule 5's behaviour, and no assertion looks at it. A route in each suite was rejected. The doubles differ from suite to suite, eight of the 23 suites have none, and an answered read would write both fields into suites that are about something else, where a failed one writes nothing. A guard that fails a run on unexpected console output would need those routes.

**Recorded from contract review round 1, not to be filed** (P2, injected-only): the check of an entry does not look at `ad_number` or inside the files. Only an answer that the vessel does not send could get those wrong (section 2, Limits).

**For the main lane (vessel):**

- **`dispatched` and `building` send no queue event** (P3, ordinary reach; BD:143, 183). The page shows "queued" until the build ends, and the chat line "Builder started" never comes.
- **A queue event that is too large for the stream is dropped without a resync** (P4, needs a very long queue or text; WS:32-38, 104-132, 416-445). The page then stays old until a read succeeds or a whole-list event gets through; an event for one build mends that build only.
- The queue that lives only in memory is F-97 of #1523 already.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. Each accepted `state_snapshot` and each `resync_required` starts exactly one read of the queue. A rejected frame starts none.
2. An answer never replaces what an event said while that read was on its way. The comments, section 2 and the DECISIONS entry name the two moves that have no event and the queue event that the stream drops.
3. Of several reads only the newest can change the store, also when it fails.
4. `readBuildQueue` never rejects, ends within RS's limit and leaves no note behind. An event outside a read stores nothing.
5. A failed read changes no state. One that is still the newest warns once; one that a newer read replaced is silent.
6. `buildQueue` and `missionControlTasks` are set together, by one function, from the read and from both events. The two events give the same store as on the base.
7. The read writes no chat line and changes no viewer by itself. When the list becomes empty while KANBAN shows, the existing fallback to WORK runs, as after an event.
8. The fixtures' new routes and RC's counts change no other assertion.
9. The Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1155, claimed on #2173 (`8174547952`). The Architect found no other use in the commit subjects of all refs or in the tree on 2026-12-28. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1155 -- a page that connects reads the vessel's build queue (<date>, #2034 F315)
- **The rule.** The queue's events tell a page only what happens after it connected. So the store reads `GET /api/build/queue` after each accepted state snapshot and after each resync, next to the read of the active game. The read stands after the snapshot because until then the page drops every event.
- **Which answer counts.** An event that comes during a read wins over that read's answer, and only the newest read counts. A later change has an event of its own, which follows if the vessel emits it and the stream delivers it. The moves to `dispatched` and `building` have none, and the stream drops a queue event over its limits without a resync. So the page can show an older state of a build until a later event or read that holds it, as before.
- **A failed read** changes nothing on screen. One that is still the newest logs one warning; one that a newer read replaced is silent. A later read that succeeds, or an event with the whole list, restores the list; an event for one build restores that build only. The surfaces that show builds say nothing without a list; the Operations counts read 0, as before.
- **What it means.** Once its read succeeds, a reloaded page also shows the failed and rejected builds since the vessel started, because no build leaves the queue. A vessel restart forgets the queue (F-97 of #1523). The page then shows none once a read after the reconnect succeeds; a failed read keeps what it showed.
- **Rejected.** A read when a surface mounts, because the KANBAN tab only shows when a list is held; a read when the socket opens; a periodic read; and the queue in the vessel's snapshot.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers.
  - Heading: `**BF-1155 (<date>), #2034 -- a page that connects reads the vessel's build queue.**`
  - The ledger reads a status word in the first 120 characters of a heading (`scripts/gen_ad_ledger.py:142-150`). Neither heading holds one, by reading; the orchestrator runs the word search on both before the commit.
  - Remaining: the rows of section 9.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request, one gate, anchored on #2034. Title: `HXI: a page that is reloaded shows the vessel's build queue again`. It holds no `AD-`, `BF-` or `#` number and no closing word. The body ends with `Refs #2034` and has no closing line. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1155: a page that connects reads the vessel's build queue (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1155 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - A page that is loaded, reloaded or reconnected now reads the vessel's queue. Once the read succeeds it shows the builds that the vessel holds, with Approve and Reject for one in review. Until now a page learned of builds only from the queue's events.
  - The list also holds the failed and rejected builds since the vessel started. So the KANBAN tab can show after a reload where it did not before.
  - The vessel keeps the queue in memory. After a vessel restart it is empty, and the page shows none once it has read that. If the read fails, the page keeps what it showed.
  - When a read of the queue fails, the page keeps what it shows. If no newer read has replaced it, it also writes a warning to the browser's console.
- `npx tsc -b`, and the whole UI suite on the candidate:

  | Base | Files | Passed | Skipped |
  |---|---|---|---|
  | this tree | **609** | **7,513** | 1 |
  | with BF-1153 and BF-1154 (calculated) | 613 | 7,560 | 1 |

  If the measured base differs, add 1 file and 15 passed to it.

**The page.** A lab file outside the repository, on the harness of the BF-1153 probe: the app from the Vite dev server, a real mouse, every request listed, an unlisted one denied and reported, and a stubbed event socket that sends the snapshot.

- **GETs to answer, every row:** `/api/build/queue` from a list of answers, one for each request; `/api/recreation/active`; `/api/wardroom/dms`; `/api/capability-requests/actionable`; `/api/skill-requests?status=pending`; `/api/system/extensions`; `/api/perception/budget`; `/api/config`; `/api/config/avatars-enabled`; `/api/hearing/state`. The first run on the base names any request that is still missing.
- **Premises of every row, asserted before its verdict:** the snapshot was sent and the page is connected; the main chat was opened by a click; the stub sent no queue event before the row's own.

| Row | Do | On the base | On the candidate |
|---|---|---|---|
| P-1 | 1280 x 800, load the page, reload it, open the chat. Each answer holds one build in review | no request for the queue, no Build Queue panel | one request for each load; the panel shows the build, with Approve and Reject in view |
| P-2 | the read gets a 500; then the stub sends a `build_queue_item` for a build in review | no request; no panel, then the panel | one request; no panel, then the panel |
| P-3 | the first answer holds one build in review; the stub closes the socket, and the answer after the reconnect is empty | no request, no panel at any time | two requests; the panel, then no panel |

"In view" means, after scrolling the element into view, that its box lies inside the window and that `document.elementFromPoint` at its centre gives the element or a child of it.

**The result table.** The first line that fits a run decides it. The base rows run before M1, the candidate's after commit 1.

| | Result | Then |
|---|---|---|
| 1 | a premise fails, or an unlisted request was denied | the page is wrong. Repair it and run the row again |
| 2 | a row on the base differs from its column | stop. The premise goes back to the Architect |
| 3 | a row on the candidate differs from its column | stop. The finding goes to the Architect |
| 4 | the row reads as its column says | go on |

**The Captain,** optional, after rebuilding `ui/dist`; not measured against the real vessel: with a build in the queue or in review, and the vessel not restarted since, reload the page and open the main chat. The Build Queue panel shows the build once the page's read of the queue has succeeded. If the read fails, there is no panel until a queue event or a later read brings a build.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 14 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. Each of the six e2e specs that passed on the base passes on the candidate.
5. The page's rows end on "go on" in section 12's result table.
6. No file changes but those of sections 3, 4 and 11.
7. The ledger check exits 0.
8. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.**
- AD-373 and AD-375 built the panel, the two events and the route. The state was filled by the events only, and nothing called the route.
- AD-526b reads the active game after each snapshot and resync. This change stands beside it.
- BF-1122 (section 9, row 1) found this row.
- BF-1151 has a numbered read order and a read state with Retry. Here one marker for the newest read is enough, because no surface makes a statement that needs a state, except the Operations counts, which section 9 defers.
- `readResource` (RS) already has the time limit, the abort and the classes of failure.

**External.** Not searched: the change is ProbOS's own wiring between its event stream and its route.

**Blind spots that the row does not name**

- A resync loses queue events in the same way. ST-5 covers it.
- A page that stays open across a vessel restart held builds that no longer exist. The read after the reconnect clears them if it succeeds; a failed read keeps them.
- A reload now also brings back rejected and failed builds, once its read succeeds. The pull request says so.
- Two status moves have no event, and the stream drops a queue event over its limits, so "the events keep the page current" is not fully true. Section 9 has the rows.
- Considered, deferred: a read state for the Operations counts.

## 15. Verified Against Codebase (2026-12-28, tree `c4fd2a73d`)

| Claim | Line |
|---|---|
| both fields start as `null`; the viewer starts on `canvas` | ST:1817-1818, 1826 |
| the interface is `HXIState`, and the store is not persisted | ST:608, 1793 |
| a snapshot takes authority; an event before it is dropped | ST:3374-3392 |
| the resync branch reads the game and returns | ST:3393-3402 |
| the end of the snapshot's case | ST:3547-3553 |
| the two queue events, and the chat lines of the second only | ST:3968-4021 |
| the hook's `onopen` only sets the delay to 1 s and the connection; a close of the current socket clears the authority and reconnects after the delay, which is 1 s if that socket had opened; each close doubles the next delay, up to 30 s, until a socket opens | `ui/src/hooks/useWebSocket.ts:31-35, 48-63` |
| `RESOURCE_TIMEOUT_MS = 15_000`; the request aborts and fails at the limit; an error status fails also with a good body | RS:14, 78, 87-118 |
| the route: 200 with an empty list without a queue object, otherwise every build; no crew scope | BR:300-324 |
| the whole-list event has the same fields as the route | BR:329-350 |
| a reject sets `failed` first, and the whole-list event follows | BD:423-435; BR:266-269 |
| Approve changes no build | BR:231-255 |
| the build's title, status, error and files are never null by their types | `src/probos/build_queue.py:39-53` |
| the queue is created at the start and cleared at the shutdown | `src/probos/startup/structural_services.py:124`; `src/probos/startup/shutdown.py:1992` |
| the snapshot frame is queued when the client is registered, so later events follow it | WS:698-730 |
| a queue event that is over the stream's limits is dropped without a resync, and the clients keep their prior state | WS:32-38, 104-132, 416-445, 605-635 |
| the shape of the answer has a vessel test | `tests/test_dispatch_wiring.py:88-116` |
| `strict`, tests included; unused names are not an error | `ui/tsconfig.json` |

**The row's premises.** F315 holds. Three details differ on this tree: the event stream sends a bounded snapshot and not `build_state_snapshot` (neither has a queue), the route answers 200 and not an error without a queue object, and the line numbers moved.

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| no UI code reads the queue's route | `/api/build` over `ui/src` without tests | the build approval call in IS, the resolve call in `store/chatCardRequests.ts`, and the approve and reject posts in `store/buildQueueApprove.ts:9-10` |
| nothing but the two events sets `buildQueue` | `buildQueue` over `ui/src` without tests | ST, IS |
| the vessel sends no `task_created` or `task_updated` | `TASK_CREATED`, `TASK_UPDATED` over `src/probos` | the registry and a persistence entry; no emitter |
| no build leaves the queue | `.cancel(` on the build queue over `src/probos` | 0 callers |
| no e2e spec names the route | `/api/build` over `ui/e2e` | 0 |
| the one glob guard that loads sources as `?raw` allowlists ST and scans BQ; no other `?raw` import names `useStore` | `import.meta.glob` and `useStore[^'"]*\?raw` over `ui/src` and `ui/e2e` | `singleEntry.guard.ad1308.test.ts:9-15, 39-42`; no other hit |
| the new names are free | `BF-1155`, `bf1155`, `buildQueueRead`, `readBuildQueue`, `refreshBuildQueue` over the tree | 0 |
| the anchor of the DECISIONS block occurs once | `grep -c` for the heading | 1 |

Not run for this prompt: any test, build, type check, block checker, e2e spec or page. The counts of Runs B1 and B2, the red and green tables, the act lines, the background GETs of the page and the mutation killers are by reading.

Added 2026-12-29, on the batch tree `519733702`: the console figures of section 5 are the orchestrator's measurements. The Architect counted the warnings (59 in B1, 108 in B2) and the act lines of B2 (192 on both sides) again in the retained logs. No Vitest setting fails a run on a console line: `ui/vitest.config.ts` and `ui/src/test/setup.ts`, both read whole, hold no console hook, and `onConsoleLog` over `ui/src` has 0 hits. Eight suites of section 5 have no double for `fetch`: `fetch` as a word over `useStore.test`, `useWebSocket.test`, `WardRoomPanel.test`, `ChatsPanel.test`, `bf703LiveRefreshShells`, `bf720LiveDropInstrumentation`, `crewSessionLiveRefresh` and `store/__tests__/liveToolProgress` finds one comment and no code.

## Build notes

Built on 2026-12-29 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f171` on the branch `fix/bf-1155-a-page-that-connects-reads-the-vessels-build-queue-20261229`, cut from `be999534d`: the head of BF-1153 as merged by #2304 (merge commit `e22afdef1`: merged 2026-12-29 08:13:05Z by GitHub's record, committed 08:13:04Z; its `ui` tree `2ba22b04ccdc695fe53fb34c51858d3b36f9ba0d` is the tree of `origin/main`) plus the contracts of this batch, BF-1154, BF-1155 and BF-1156. One change for #2034 (F315): **BF-1155**: a page that connects reads the vessel's build queue. UI and documents only; no new AD number. The number BF-1155 was claimed on #2173 (`8174547952`). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1155-a-page-that-connects-reads-the-vessels-build-queue.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-28 and revised by him after contract review round 1 (10 findings: 2 P2, 5 P3 and 3 P4; `Size findings` 0); contract review round 2 read READY with no finding. It was committed before the code, as `e4154d191` (07:51Z). After the host checks it changed twice, in text only (no emitted file, test case or mutation row changed): the first code review found the census of `?raw` guards wrong, and the orchestrator applied the reviewer's wording (`81bc8e219`, 10:31Z); the console lines of the existing suites (below) were ruled on by the Architect, and his six text patches are `50f23b752` (11:01Z, revision 3). The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date. There is no architecture page for this change, and the roadmap gets no row.
- **BF-1155: a page that connects reads the vessel's build queue.** The build queue reached the page only by events (`build_queue_update`, `build_queue_item`), so a page that was loaded, reloaded or reconnected while the vessel held a build showed nothing of it (no Build Queue panel with Approve and Reject, no KANBAN tab, 0 builds on the Operations station) until an event with the whole list, or one for that build, came. The store now reads `GET /api/build/queue` once after each state snapshot that it accepts and once after each `resync_required`. Only the newest read counts; an event during a read wins over that read's answer (a whole list by event drops the answer; a build by event is taken from the event and the other builds from the answer); a good answer sets `buildQueue` and `missionControlTasks` as the whole-list event does (an empty list sets both to `null`) and writes no chat line; a failed read changes nothing, logs one console warning while it is the newest read, and a read without an answer ends after 15 s. The read and the notes of the events live in the new `buildQueueRead.ts`. Which frames or events the vessel sends did not change.
- **The files.** Production (2): `ui/src/store/useStore.ts` (22 insertions and 9 deletions) and the new `ui/src/store/buildQueueRead.ts` (57 lines). Tests: 1 new file, `ui/src/__tests__/buildQueueReload.bf1155.test.tsx` (TA-1, 365 lines, 15 runs); one count changed in `useStore.recreation.test.ts` (2 and 2); three shared test helpers get a route (`ui/src/__tests__/helpers/ad1378Routes.ts` 2 and 1, `workItemNetwork.ts` 3 and 0, and `ui/src/components/wardroom/__tests__/wardRoomNetwork.ts` 1 and 0); six e2e specs list the new request (`ad1312s4-administration`, `bf1010s2-fault-close-focus`, `bf1027-one-call-speaker`, `bf1029-speech-model-status` and `bf1064-pending-focus`, 1 line each, and `conversation-viewport`, 3 and 1); none retired. Thirteen paths in all, 460 insertions and 13 deletions (the commit `eec4dac0a`). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/`, `desktop/` or `ui/dist` changes.
- **Commits.** The contract `e4154d191` (07:51Z, on the batch branch); commit 1, the code, `eec4dac0a6d12658994e9de42c2ceed8a2fcefd3` (10:29Z; the 13 `ui/` paths; tree `ff1cd743dec9004bfad912eb3725421bcc55fe50`, `ui` tree `ee0c1ecf45c57ab9a9aea36256586abcd0e79b3c`); the two text commits of the contract above; merged into the batch branch as `132a53d09` (10:32Z) and `85af92876` (11:02Z). The documents are committed later, on the batch branch.
- **The files equal the Architect's emitted files by sha256.** The Builder was a fresh `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly (08:20Z to 08:36Z, file edits only, no test run in its brief; the Builders of BF-1154 and BF-1156 ran beside it). The orchestrator checked the 13 files against the block checker's `oracle-r1` (13 of 13 SHA-256 equal; +460 and -13 staged; tree `ff1cd743dec9004bfad912eb3725421bcc55fe50`), and the commit is that tree. The two text revisions of the contract change no emitted file (the checker on revision 3 emits the same 13 files).
- **Not changed,** as the contract's section 8 lists: the vessel (the queue, its routes, its events and its snapshot); what the two events do to the store, their chat lines and the order of the builds after an event; Approve and Reject (BF-1122), the chat's other approvals (BF-1150) and their answers; the layouts of the panel, KANBAN, the view switcher and the Bridge; the read of the active game, the socket hook and its reconnects; the files of BF-1153 and BF-1154.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap, a start at a commit charge of 78% or less). Run definitions: **A** = the new file `buildQueueReload.bf1155.test.tsx`; **B1** = the 15 files and **B2** = the 12 files that the contract's section 7 names (B1 ran in two runs of 12 and 3 files). **The base** is the batch tree at `be999534d` (`ui` tree `2ba22b04ccdc`; 09:53Z to 09:55Z): B1 444 passed (238 and 206) and B2 420 passed.

| Step | Result |
|---|---|
| The red table (a scratch tree at `be999534d` with the stage-1 blocks and the new test file, over the base's code; 09:57Z to 09:59Z) | **A: 15 run, 15 failed**; in B1 exactly one case failed, in `useStore.recreation.test.ts` ("rejects evicted-game callbacks across reconnect and accepts a fresh game only after current confirmation"), 237 and 206 passed |
| `npx tsc -b` in the work tree (the staged candidate, 09:43Z) | exit 0 (28.4 s, peak 1,275 MB) |
| Green on the candidate (the work tree, 09:47Z to 09:50Z) | **A 15 passed** (5.2 s, peak 466 MB; no `stderr` header), B1 444 and B2 420 passed: each file's passed, failed and skipped counts equal the base's |

**Console lines (2026-12-29).** The contract's section 7 asked for the act lines to be counted by the `stderr |` headers of the verbose reporter. Read from both logs of both sides (`tools\compare_runs.py`), Runs B1 and B2 print 49 `stderr |` headers on the base and 216 on the candidate. All 167 new ones are the warning of BQ-1 ("The build queue could not be read; the page keeps what it shows."), in 12 suites whose `fetch` does not answer `/api/build/queue`: `useStore.recreation` 59, `GamePanel` 31, `liveToolProgress.shells` 18, `useStore.test` 18, `BuildReview.bf978` 8, `workItemReconciliation` 8, `useWebSocket.test` 7, `WorkStateReconciliation.issue1375` 7, `IntentSurface.wakeWordLoop.bf1103` 4, `useWebSocket.identity.ad1308s3e` 4, `BuildQueueApprove.bf937` 2 and `BridgeNotifications` 1. The `not wrapped in act` lines are 192 on both sides, and no passed, failed or skipped count moved. The contract's rule sent a rise to the Architect, who ruled (a read-only consult, 10:55Z to 10:59Z): accept and record, with no route added to those suites (eight of the 23 suites that send a snapshot have no double for `fetch`; two more meet the real `fetch` at their first snapshot; an answered read would write the queue into suites that are about something else, where a failed read writes nothing; and nothing in `ui/vitest.config.ts` or `ui/src/test/setup.ts` fails a run on a console line); section 7 now counts the act lines and the other console lines apart and adds **Run B3**, the 11 other test files that name `state_snapshot` or `resync_required`. Run B3 was made on 2026-12-29 (12:09Z to 12:11Z, the guarded wrapper, one worker), once on the base (`e22afdef1`, `ui` tree `2ba22b04ccdc`) and once on the candidate (the batch tree, `ui` tree `752656cc3526`): 11 files, 195 passed on each side, each file's passed, failed and skipped counts equal, no `Unhandled Errors` section. Read from both logs: the `not wrapped in act` lines are 32 on both sides and the act headers 14 on both sides, file by file; the other console headers are 4 on both sides, all in `navigationPaths.ad1308` (the double import of Three.js, a failed read of the approval queue and a repeated key), the same text on both; the headers of the warning of BQ-1 are 0 on the base and 129 on the candidate: `liveToolProgress` 51, `ProfileChatTab.groupReplyIdentity` 25, `LiveToolProgress.test` 17, `bf720LiveDropInstrumentation` 11, `crewSessionLiveRefresh` 8, `bf703LiveRefreshShells` 6, `ProfileChatTab.bf720` 5, `WardRoomPanel.test` 2, `navigationPaths.ad1308` 2, `ChatsPanel.test` 1 and `ProfileChatTab.crewSession` 1. In every file the rise equals the number of those warnings, so the rise of the headers is that warning and nothing else, as the Architect ruled.

### Campaign of record

The mutation campaign is the 14 rows of the contract's section 6 over a baseline of 15 runs (the new file). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap, a start at a commit charge of 78% or less) in the work tree whose 13 files equal `oracle-r1` (hash-checked first, and restored by hash after every row), each row a one-line `old` to `new` change that the cases its cell names are to kill. Its cases file comes from the verbose log of the orchestrator's own Run A on that tree (15 cases, equal to the cases derived from the source by reading). A dry run, which executed nothing, read the 14 rows, found each `old` text once in its file, found each named case with runs and its title in its test file, and passed the hash checks. **10:06:26Z to 10:09:42Z (3 minutes), 2026-12-29: the baseline passed 15 of 15; every one of the 14 rows failed the cases its cell names and no named case passed; there were 0 restore failures.** The record is `campaign-bf1155.json` in the lane's files; the base tree is `be999534d`.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| BASE | none (baseline) | none | 15 passed (15) | none |
| 1 | `ui/src/store/useStore.ts` | Q-1, Q-2, Q-3 | 15 failed, 0 passed (15) | **Q-1**, **Q-2**, **Q-3**, Q-4, Q-5, Q-6, Q-7, Q-8, Q-9, Q-10 |
| 2 | `ui/src/store/useStore.ts` | Q-4, Q-5, Q-10 | 7 failed, 8 passed (15) | **Q-4**, **Q-5**, **Q-10** |
| 3 | `ui/src/store/buildQueueRead.ts` | Q-9, Q-10 | 3 failed, 12 passed (15) | **Q-9**, **Q-10** |
| 4 | `ui/src/store/buildQueueRead.ts` | Q-7 | 1 failed, 14 passed (15) | **Q-7** |
| 5 | `ui/src/store/useStore.ts` | Q-7 | 1 failed, 14 passed (15) | **Q-7** |
| 6 | `ui/src/store/useStore.ts` | Q-8 | 1 failed, 14 passed (15) | **Q-8** |
| 7 | `ui/src/store/buildQueueRead.ts` | Q-8 | 1 failed, 14 passed (15) | **Q-8** |
| 8 | `ui/src/store/buildQueueRead.ts` | Q-8 | 1 failed, 14 passed (15) | **Q-8** |
| 9 | `ui/src/store/buildQueueRead.ts` | Q-8 | 1 failed, 14 passed (15) | **Q-8** |
| 10 | `ui/src/store/buildQueueRead.ts` | Q-5 [an entry without its files] | 1 failed, 14 passed (15) | **Q-5** |
| 11 | `ui/src/store/useStore.ts` | Q-2, Q-4, Q-8 | 9 failed, 6 passed (15) | **Q-2**, **Q-4**, Q-5, Q-7, **Q-8** |
| 12 | `ui/src/store/useStore.ts` | Q-3 | 1 failed, 14 passed (15) | **Q-3** |
| 13 | `ui/src/store/useStore.ts` | Q-5, Q-7, Q-10 | 8 failed, 7 passed (15) | **Q-5**, **Q-7**, Q-9, **Q-10** |
| 14 | `ui/src/store/buildQueueRead.ts` | Q-5, Q-6, Q-10 | 7 failed, 8 passed (15) | **Q-5**, **Q-6**, **Q-10** |

The contract's extra run (section 7, step 4), through the same wrapper on the green tree and restoring the file by hash (10:15Z): Q-6 without the teardown's `for` line fails (1 failed, 14 passed of 15: Q-6).

### Type check, the whole UI suite and the browser

`npx tsc -b`: exit 0 on the candidate (above). **The whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1154-bf-1155-bf-1156-the-hxi-batch-20261229` at `5b20a46f9` (its `ui` subtree `752656cc3526e19e2a997d749846a3fd0e60062a`; the merge of `origin/main` `ada62df18` changed nothing under `ui/`). A later merge of `origin/main` `789285da3` into the batch branch (commit `f6f5f1e83`) changed nothing under `ui/` either. Three shards of one worker each through the orchestrator's runner, 2026-12-29 15:21:42Z to about 15:46:01Z (each shard started at a commit charge of 78% or less, after a read of the main lane's coordination issue): **614 files, 7,579 passed and 1 skipped** (shard 1: 205 files and 2,374 passed, 483 s, peak 1,417 MB; shard 2: 205 files and 2,751 passed, 494 s, peak 549 MB; shard 3: 204 files and 2,454 passed and 1 skipped, 446 s, peak 1,442 MB). The base is the tree of `origin/main` `e22afdef1` (`ui` tree `2ba22b04ccdc`), on which BF-1153's build notes measured **611 files, 7,523 passed and 1 skipped**; the batch adds 3 files and 56 runs (BF-1154 22, BF-1155 15, BF-1156 19), and 611 + 3 and 7,523 + 56 are the measured 614 and 7,579. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The seven existing browser specs** (EA, EB, EC, ED, EF and EV of the contract's section 4, plus `ad1308s3b-shells`, each with its own configuration). They ran in Chromium from the Playwright lab, a plain directory outside the repository: the lab's `src` made equal to the tree's (1,021 files for the base, 1,026 for the candidate, proved by file count and SHA-1), the tree's `ui/e2e` files copied over the lab's and proved equal (the lab keeps its own `_helpers.ts`, which is the repository's file with one guarded `localStorage` line, and the repository's file is the same in both trees), the specs' configurations copied from the tree; one worker, one spec at a time through the capped runner, each start at a commit charge of 78% or less. 2026-12-29: the base (the tree of `origin/main` `e22afdef1`) 12:32:16Z to 12:44:55Z, the candidate (the batch tree) 12:47:32Z to 13:00:07Z. **Test by test the two sides give the same result** (125 tests listed on each side, compared by title with the line numbers ignored; 0 differences):

| Spec (configuration) | Base | Candidate | Seconds (base, candidate) |
|---|---|---|---|
| `ad1312s4-administration` | 9 passed | 9 passed | 36.8, 34.2 |
| `bf1010s2-fault-close-focus` | 2 passed | 2 passed | 12.5, 12.4 |
| `bf1029-speech-model-status` | 2 passed | 2 passed | 18.3, 18.4 |
| `bf1064-pending-focus` | 7 passed | 7 passed | 22.7, 23.5 |
| `bf1027-one-call-speaker` | 4 passed | 4 passed | 84.7, 83.9 |
| `conversation-viewport` (`issue1369`) | 70 passed, 1 failed | 70 passed, 1 failed | 517.5, 519.9 |
| `ad1308s3b-shells` | 19 passed, 11 skipped | 19 passed, 11 skipped | 46.9, 44.1 |

The one failing test is the same on both sides and predates this batch: the first test of `conversation-viewport.spec.ts` ("baseline: fresh desktop Alpha conversation preserves usable chat and Send", line 72) pins the list of denied requests at line 387, and the page now also asks `GET /api/hearing/state` and `GET /api/lessons/status`, so on the base the received list holds those two entries more than the pin, and on the candidate exactly the same two. The page on the candidate also asks `GET /api/build/queue`: the five specs EA to EF answer it with an empty queue (EA-1 to EF-1), and `conversation-viewport.spec.ts` pins it among its expected denied requests (EV-1 and EV-2), so on the candidate that test's received list is the base's plus that one entry, which the pin holds. By the contract's rule a spec that fails on the base counts as not run and its result says so: that one test counts as not run, and the other 70 tests of the spec (17 of them Compact tests) gave equal results on both sides. A first run on the base at 12:10Z was made without syncing the lab to the tree and was discarded.

**The browser probe.** The contract's section 12 names three page rows in the full app at 1280 x 800: P-1 a page that loads, reloads and opens the main chat (each answer holds one build in review), P-2 a failed read and then an event (the read of the queue gets a 500, then the stub sends a `build_queue_item` for a build in review) and P-3 a reconnect (the first answer holds one build in review, the stub closes the socket, the answer after the reconnect is empty). They ran in Chromium 148.0.7778.96 from lab files outside the repository: `bf1155-probe.spec.ts` (a copy of the BF-1153 probe's harness with the stubs of this change; 86,621 bytes, sha256 `c84aa479e3b0f741...`), its own Playwright and Vite configuration on port 5255 with one project (`d1280`), and the lab's isolation helper: the app comes from the Vite dev server, every request is listed and an unlisted one is denied and reported, the event socket is a routed stub that the row sends frames on and closes, and a label `base` or `cand` that the spec checks against the files of the tree it serves. A fresh `general-purpose` Builder (`claude-sonnet-5.5`) wrote the spec, a second one repaired it in three turns, and a read-only `Diff Reviewer` on `gpt-6.1-sol` reviewed it in three rounds (see Review). The probe ran on 2026-12-29 through the orchestrator's runner (the lab's source made equal to the tree's by file count and SHA-1, a CPU sampler beside it, one worker, every row run): first on the base (the tree of `origin/main` `e22afdef1`, 1,021 files; 13:04:22Z to 13:04:54Z, a tree peak of 2,477 MB) and then on the candidate (the batch tree, 1,026 files; 13:05:11Z to 13:05:40Z, a peak of 2,308 MB). **3 passed on each side with no failed verdict.** On the base: P-1 sends no request for the queue in either load and draws no Build Queue panel, and the read writes no chat line; P-2 sends none, draws no panel before the event and the panel after it (the event's build is in it, with Approve and Reject in view); P-3 sends none and no reading of the row ever finds a panel, and the store holds no queue. On the candidate: P-1 one request after the first load and two in all (one for each load), the panel shows the second answer's build and not the first's, with one Approve and one Reject, both in view, and the read writes no chat line; P-2 the read is answered with a 500 (delivered once), no panel before the event or at any reading before it, one console warning ("The build queue could not be read; the page keeps what it shows."), then the event brings the panel with the event's build; P-3 two requests (the load and the reconnect), the panel with the first build before the drop and none after the reconnect, and the store's `buildQueue` is `null`. The labels agree with the trees (`hasBuildQueueRead` false and true). In no row was a request denied or escaped, no request failed (so neither of the two explained cases of the hygiene rule was needed) and no browser error was raised; the one console error, in P-2, is the echo of the 500 that the row declared. The machine's CPU load, sampled about every 3 to 4 seconds, read in the samples taken while Chromium ran a mean of 1.7% (max 5) on the base's run and 6.7% (max 19) on the candidate's, with no pytest process beside them. Two findings of the probe's review are injected-only and are recorded here, not repaired: P-3's second request is judged by the cumulative count, so a read on the old connection could count as the reconnect's read, and "the panel is drawn" in P-2 after the event and in P-3 before the drop is the presence of the heading in the DOM, not its rendered visibility (P-1 judges "in view"). Both were the first runs of a spec that had never run, and nothing was repaired or run again.

### Review

- **Contract.** Round 1 (10 findings: 2 P2, 5 P3 and 3 P4, `Size findings` 0): eight repaired in the Architect's revision 1 (among them the e2e spec that the census had missed, EF-1), and two injected-only limitations recorded, not repaired (what the check of an entry does not look at; a late answer after a store reset). Round 2: READY, no finding, `Size findings` 0.
- **Code, round 1** (a read-only `Diff Reviewer` on `gpt-6.1-sol`, 934 s; nothing was run): NOT READY with one P4 text finding: the contract's census of `?raw` guards named none that reads `useStore.ts`, while `singleEntry.guard.ad1308.test.ts` loads every production source of `ui/src` as raw text (`import.meta.glob` with `?raw`, eager; the only such glob in `ui/src` and `ui/e2e`), allowlists `useStore.ts` and scans the new `buildQueueRead.ts`, which uses none of the three names it looks for. Verified by enumeration; the contract's header, section 5 and section 15 were corrected in the reviewer's words (`81bc8e219`), with no further round. `Size findings` 0.
- **The Architect's ruling on the console lines** (above): accept and record; no code, helper or emitted file changes.
- **Browser probe** (a lab file outside the repository; a read-only `Diff Reviewer` on `gpt-6.1-sol`, one reviewer at a time, each round a fresh agent). Round 1 (1,157 s): NOT READY, six findings, `Size findings: 0`. Three of ordinary reach at P2: a valid reconnect could fail the probe's sampling premise, P-2 did not enforce that the deliberate 500 was delivered before the event was sent, and an unexpected request failure could leave the hygiene green; one P3 regression (the viewport test newly permitted a box outside the window, against the contract's exact test); and two injected-only P2 (P-3's second request is judged by the cumulative count; "the panel is drawn" is the presence of its heading in the DOM). A second Builder (`claude-sonnet-5.5`) repaired the first four (the reconnect watch starts before the close; a hard premise that the 500 was delivered, with its evidence written first; a hygiene rule that fails a request that failed unexplained, except a GET that a reload of the row cancelled; the exact window test). Round 2 (the delta, 648 s): NOT READY, two P2 of ordinary reach: the new hygiene rule would fail a correct row, because the store cancels its own superseded read of `GET /api/capability-requests/actionable` after every accepted snapshot (`approvalPolling.ts`, `useStore.ts`; verified in both trees), and the premise of three readings in each window could still fail on a slow host. They were repaired (the exact read, with its error `ERR_ABORTED`, is explained when the page started a later request for the same key, correlated by a request id and a one-second bound, and the explained failures are written to the row's JSON apart from the judged field; an explicit `MIN_READINGS`, a minimum for the settle windows and a premise before the close; a guard on the watch that is awaited later) by the same Builder in its second and third turns. Round 3 (the delta, 990 s): READY, no finding, `Size findings: 0`. The two injected-only findings of round 1 are recorded in the browser paragraph and not repaired (the probe is a lab file outside the repository, and neither has product reach).
- **Follow-ups** (recorded, to be filed on #2034 after the merge): the two new rows of the contract's section 9 (the Operations counts read 0 while the queue is unread, and a comment in `useStore.ts` that promises an auto-clear the code does not do). The console lines of the 12 suites are recorded and not filed (the Architect: a console guard for the UI suite would need the routes).
