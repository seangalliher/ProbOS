# BF-1195 -- a wrongly typed field of a Ward Room entry does not take the page down

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2026-12-31

**Revised by:** the HXI orchestrator and `claude-architect`, 2026-12-31: after round 1 of the contract review (one P2, three P3, one P4 and one size finding, all verified by the orchestrator: the titles of the new runs print their labels in quotes, so the labels of the mutation table did not match them; two sentences about the vessel were stronger than the reading that backs them, and the schema's columns are SQLite affinities and not enforced types; the second proposed row repeated part of F392; the descriptions of what throws did not qualify a body of `0` or `false`, a list of objects in the DM log or the text that a bad time prints; the census of test doubles left out the channel list's fixtures; and the voices fixture held a property that nothing reads) the orchestrator repaired the text and deleted that property, and the Architect rewrote the titles of the new runs. After round 2 of the review (two P3 and one P4 text findings: the sentences about a text used as a time were not qualified for a text of digits, the message search's follow-up named every title or body that is not text as a throw, and the F392 amendment gave F349 a reason that is not its own) the orchestrator repaired the text of those places; no block changed. The other blocks, the other cases and the mutation rows are as the Architect first wrote them.

**Status:** draft, before the contract review
**Issue:** #2034 (F429). It stays open.
**Depends on:** BF-1151 and BF-1177 (the reads and their lines; merged). It shares no production or test file with BF-1190, BF-1191, BF-1192, BF-1193 or BF-1194. All of them also add entries to `DECISIONS.md` and `PROGRESS.md`.
**Tests:** 27 new runs in 2 existing files. No existing case changes and none is retired.
**Tree of every anchor:** `HEAD:ui` = `10c045679675a34894b19ac6559e9741ec91dc69` (read at `5fa024acae6bbabbbb28048057e362db60621e2b`). The orchestrator re-anchors on the tree the batch is built on.

## 0. Scope

The Ward Room's thread lists, DM channels and channel list, when the vessel's answer holds a field of the wrong type. UI only.

**Short names:** **WL** `ui/src/store/wardRoomLists.ts`; **CH** `ui/src/components/wardroom/WardRoomChannelList.tsx`; **TB** `ui/src/components/bridge/__tests__/threadLists.readFailed.bf1151.test.tsx`; **TC** `ui/src/components/wardroom/__tests__/WardRoomChannels.readFailed.bf1177.test.tsx`.

**The drawers:** **WP** `WardRoomPanel.tsx` (the DM log) and **TL** `WardRoomThreadList.tsx`, both in `ui/src/components/wardroom/`; **BC** `BridgeCommunications.tsx`, **BS** `BridgeSystem.tsx` and **FS** `FullSystem.tsx`, all in `ui/src/components/bridge/`; **PI** `ui/src/components/profile/ProfileInfoTab.tsx`.

| Blocks | New runs | On the base | Mutation rows | Whole suite, one test skipped |
|---|---|---|---|---|
| WL-1, WL-2, CH-1, TB-1 to TB-6, TC-1 | 27 | 23 fail, 4 pass | 1 to 23 | 628 files, 7,775 passed |

## 1. Problem

The reads check an entry's id, and for a DM channel its name (WL:25-34). The lists use more fields than that:

| Field | Where it is used | What throws |
|---|---|---|
| `latest_thread.body` | WP:67; PI:355-356 | a truthy number, `true` or an object (`.slice`); a list of plain objects only in PI, and a list that holds an object that cannot be turned into text also in WP |
| `channel.description`, `thread_count` | WP:88 (the description only); BC:177-179; PI:351, 360 | an object, also inside a list (React) |
| `latest_thread.created_at`, `last_activity`, `id` | WP:54-56, 66, 73 | an object that hides `toString` |
| a thread's `title`, `reply_count` | TL:95, 102; BS:182-183; FS:137, 149 | an object (React) |
| `author_callsign`, `author_id`, `thread_mode`, `net_score` | TL:98, 101; FS:131, 141 | an object (React) |
| a thread's `created_at`, `last_activity`, `channel_name` | TL:98; FS:145; BS:181 | an object that hides `toString` |
| a channel's `department` | CH:16, a lookup | an object that hides `toString` |

"Hides `toString`" means a value such as `{"toString": 1}`: JavaScript cannot turn it into text, a number or a key.

`ui/src` has no error boundary, so by reading one such field takes the whole page down.

**What does not throw:** a number where a text is drawn, a text in a sum (`NaN` or "Invalid Date" when the text is not a number), and `null` or a missing field. `pinned`, `locked` and `archived` are only tested for truth. `max_responders` and `target_agent_id` are not drawn by these lists.

**Reach: injected-only.** The vessel builds these answers from the columns of its schema and from counts, and no supported path producing a field of the wrong type was found (by reading, section 15; not measured).

## 2. Solution

**Rule.** A thread list or a DM list that holds a value its drawers cannot use counts as not read. That is BF-1151's rule for an entry without an id. Its line shows, and the rows read before stay.

- **Two small checks in WL, used by the two guards.** No field that a list draws, reckons with or uses as a key is an object. The body of a DM channel's latest thread is text or is not there.
- **At the read.** Every row of these lists enters the page there, so no drawer changes.
- **The channel list keeps the channel.** A `department` that is not text gets the grey of an unknown department.

**What the Captain sees** (by reading; no browser was measured)

| Where | Today | Now |
|---|---|---|
| the DM log, the Communications settings, a channel's threads, the Bridge, the System view | the page goes blank | the list's line says "Request failed. Retry the request." Rows read before stay and are marked as old |
| the profile's Recent Communications | the page goes blank | the rows read before, or no section, as after any failed read |
| the channel list | the page goes blank | the channel, with a grey `#` |

### Limits

- **One bad entry holds back its whole list.** Retry helps only when the vessel's answer changes. The DM log asks again every 15 s while it is open.
- **The line does not say what was wrong.**
- **The profile has no line for a failed read.** That is unchanged.
- **A value that draws today still draws,** also when its type is wrong: a number as a title, a text as a time (a text that does not convert to a number can make the drawers print "Invalid Date", `NaNd ago` or `NaNd`, and the order can be unreliable; a text of digits still gives a time). There are two exceptions. An object or a list in one of the fields above fails the read, also where today it draws as text or as nothing. So does any `body` of a latest thread that is there and is not text.
- **Other answers are not covered:** the open thread and the message search (section 9).

### Rejected

- **Leaving the entry out,** as the channel list does for an entry without an id. If every entry is left out, the log says "No DM activity yet", which is false.
- **Normalizing the field.** A count would show as 0, which nobody measured.
- **A check at each `.slice()`.** It would leave the objects that React throws on, in six drawers.
- **Requiring the exact type of every field.** It would fail lists that draw today.
- **An error boundary.** It is larger than this row.

## 3. The change

Each SEARCH occurs once in its file.

### `ui/src/store/wardRoomLists.ts`

**WL-1.**

```
<<<<<<< SEARCH
function isThreadList(body: unknown): body is { threads: WardRoomThread[] } {
  return isObject(body) && Array.isArray(body.threads)
    && body.threads.every((thread) => isObject(thread) && isId(thread.id));
}

function isDmChannelList(body: unknown): body is WardRoomDmChannel[] {
  return Array.isArray(body) && body.every((entry) => (
    isObject(entry) && isObject(entry.channel) && isId(entry.channel.id) && typeof entry.channel.name === 'string'
  ));
}
=======
/** BF-1195 (#2034 F429): React throws on an object that it has to draw as text, and an object that hides `toString` throws in a
 *  sum, a key or a lookup. No error boundary catches that, so a list with such a field counts as not read. */
const holdsNoObject = (row: Fields, ...fields: string[]): boolean => fields.every((field) => !isObject(row[field]));

/** The DM log and the profile cut the words of a channel's latest thread with `slice`, so a body is text or is not there. */
const isPreview = (thread: unknown): boolean => (isObject(thread)
  ? holdsNoObject(thread, 'id', 'created_at', 'last_activity') && typeof (thread.body ?? '') === 'string'
  : true);

/** The fields are those that the Ward Room's list, the Bridge and the System view draw or reckon with. */
function isThreadList(body: unknown): body is { threads: WardRoomThread[] } {
  return isObject(body) && Array.isArray(body.threads)
    && body.threads.every((thread) => isObject(thread) && isId(thread.id) && holdsNoObject(
      thread, 'title', 'author_id', 'author_callsign', 'thread_mode', 'net_score', 'reply_count',
      'channel_name', 'created_at', 'last_activity',
    ));
}

function isDmChannelList(body: unknown): body is WardRoomDmChannel[] {
  return Array.isArray(body) && body.every((entry) => (
    isObject(entry) && isObject(entry.channel) && isId(entry.channel.id) && typeof entry.channel.name === 'string'
    && holdsNoObject(entry.channel, 'description') && holdsNoObject(entry, 'thread_count') && isPreview(entry.latest_thread)
  ));
}
>>>>>>> REPLACE
```

**WL-2.**

```
<<<<<<< SEARCH
 *  and the list on screen is sorted by name. The others are left out, so one bad entry does not hide the rest. The other fields
 *  are not checked (F429). */
=======
 *  and the list on screen is sorted by name. The others are left out, so one bad entry does not hide the rest. The other fields
 *  are not checked: the list draws none of them, and a `department` that is not text gets the colour of an unknown one. */
>>>>>>> REPLACE
```

### `ui/src/components/wardroom/WardRoomChannelList.tsx`

**CH-1.**

```
<<<<<<< SEARCH
  if (ch.channel_type === 'department') return DEPT_COLORS[ch.department] || '#8888a0';
  return '#8888a0';
=======
  // BF-1195 (#2034 F429): an object that hides `toString` throws in the lookup.
  if (ch.channel_type === 'department' && typeof ch.department === 'string') return DEPT_COLORS[ch.department] || '#8888a0';
  return '#8888a0';
>>>>>>> REPLACE
```

No exported type changes. WL's three importers (`useStore.ts`, `useThreadActivity.ts`, `WardRoomPanel.tsx`) stay as they are.

## 4. Tests

The thread and DM cases are in TB: it mounts the real drawers on the real store, lists the requests it expects, and fails on any other. The channel case is in TC, which has the double of the channel read.

### TB

**TB-1.**

```
<<<<<<< SEARCH
 * its routes, each read of a list takes the next answer lined up, and any other request fails the case. */
import type { ReactElement } from 'react';
=======
 * its routes, each read of a list takes the next answer lined up, and any other request fails the case. BF-1195 (the last
 * describe): a list with a field that its drawers cannot use counts as not read. */
import type { ReactElement } from 'react';
>>>>>>> REPLACE
```

**TB-2.**

```
<<<<<<< SEARCH
import { WardRoomPanel } from '../../wardroom/WardRoomPanel';
import { useStore } from '../../../store/useStore';
import type { WardRoomThread } from '../../../store/types';
=======
import { ProfileInfoTab } from '../../profile/ProfileInfoTab';
import { WardRoomPanel } from '../../wardroom/WardRoomPanel';
import { WardRoomThreadList } from '../../wardroom/WardRoomThreadList';
import { useStore } from '../../../store/useStore';
import type { Agent, AgentProfileData, WardRoomThread } from '../../../store/types';
>>>>>>> REPLACE
```

**TB-3.**

```
<<<<<<< SEARCH
const DMS = '/api/wardroom/dms';
=======
const DMS = '/api/wardroom/dms';
const CHANNEL = '/api/wardroom/channels/c-eng/threads?limit=50&sort=recent';
>>>>>>> REPLACE
```

**TB-4.**

```
<<<<<<< SEARCH
  ['/api/system/services', { services: [] }],
=======
  ['/api/system/services', { services: [] }],
  ['/api/avatars/tts/voices', { backend: 'browser', voices: [] }], // the profile asks for it when it opens
>>>>>>> REPLACE
```

**TB-5.**

```
<<<<<<< SEARCH
const LISTS = new Set([ACTIVITY(10), ACTIVITY(25), DMS]);
=======
const LISTS = new Set([ACTIVITY(10), ACTIVITY(25), DMS, CHANNEL]);
>>>>>>> REPLACE
```

**TB-6.**

```
<<<<<<< SEARCH
    expect(document.activeElement).toBe(region);
    expect(asked).toEqual([DMS, DMS, DMS]);
  });
});
=======
    expect(document.activeElement).toBe(region);
    expect(asked).toEqual([DMS, DMS, DMS]);
  });
});

describe('BF-1195 a list with a field that its drawers cannot use counts as not read', () => {
  /** JSON can carry it, and it can be neither drawn nor turned into text, a number or a key. */
  const ODD = { toString: 1 };
  const NONE: [string, null | undefined][] = [['null', null], ['absent', undefined]];
  /** The error of a draw that threw, or null. */
  const problemOf = (shown: Promise<void>): Promise<string | null> => shown.then(() => null, String);

  // The profile lists the DM channels whose name holds the first eight characters of the crew member's id.
  const CREW: Agent = {
    id: 'aria', agentType: 'navigator', callsign: 'Navigator', displayName: 'Navigator', pool: 'crew', state: 'active',
    confidence: 0.5, trust: 0.5, tier: 'domain', isCrew: true, position: [0, 0, 0],
  };
  const PROFILE: AgentProfileData = {
    id: 'aria', agentType: 'navigator', callsign: 'Navigator', displayName: 'Navigator', rank: 'ensign', agencyLevel: 'reactive',
    department: 'bridge', personality: {}, specialization: [], trust: 0.5, trustHistory: [], confidence: 0.5, state: 'active',
    tier: 'domain', pool: 'crew', hebbianConnections: [], memoryCount: 0, uptime: 0, proactiveCooldown: null, isCrew: true,
  };

  const GOOD_DM = { ...DM_ENTRY, latest_thread: { ...THREAD, body: 'Hull is sound.' } };
  const OTHER = { ...DM_ENTRY.channel, id: 'dm-2' };
  const withThread = (over: object): unknown => (
    { ...GOOD_DM, channel: OTHER, latest_thread: { ...GOOD_DM.latest_thread, id: 't-2', ...over } }
  );

  /** `says`: what the surface shows after the bad answer. `draws`: the good entry. */
  interface DmSurface { surface: string; says: string; draws: string; mount: () => ReactElement }
  const COMMS: DmSurface = {
    surface: 'Communications settings', says: `DM channels: ${FAILED}`, draws: 'Aria1 msg', mount: () => <BridgeCommunications />,
  };
  const LOG: DmSurface = {
    surface: 'DM log', says: `DM log: ${FAILED}`, draws: 'AriaCPTHull is sound.', mount: () => <WardRoomPanel />,
  };
  const INFO: DmSurface = {
    surface: 'profile', says: 'Identity', draws: 'AriaHull is sound.1 message',
    mount: () => <ProfileInfoTab profileData={PROFILE} agent={CREW} />,
  };
  const DM_CASES: { what: string; bad: unknown; on: DmSurface[] }[] = [
    { what: 'body number', bad: withThread({ body: 42 }), on: [LOG, INFO] },
    { what: 'body object', bad: withThread({ body: { text: 'Noted.' } }), on: [LOG, INFO] },
    { what: 'body list', bad: withThread({ body: [{ text: 'Noted.' }] }), on: [INFO] },
    { what: 'description object', bad: { ...GOOD_DM, channel: { ...OTHER, description: ODD } }, on: [COMMS, LOG, INFO] },
    { what: 'count list', bad: { ...GOOD_DM, channel: OTHER, thread_count: [ODD] }, on: [COMMS, INFO] },
    { what: 'thread id', bad: withThread({ id: ODD }), on: [LOG] },
    { what: 'created time', bad: withThread({ created_at: ODD }), on: [LOG] },
    { what: 'last time', bad: withThread({ last_activity: ODD }), on: [LOG] },
  ];

  it.each(DM_CASES.flatMap(
    ({ what, bad, on }) => on.map((at): [string, string, unknown, DmSurface] => [what, at.surface, bad, at]),
  ))(
    'N-1 [%s] %s: the page still draws without the list, and the next good answer brings the DM',
    async (_what, _surface, bad, { says, draws, mount }) => {
      useStore.setState({ wardRoomOpen: true, wardRoomView: 'dms' });
      replies.push(answer([GOOD_DM, bad]), answer([GOOD_DM]));
      const problem = await problemOf(show(mount()));
      expect(asked, 'premise: the list was read once').toEqual([DMS]);
      expect(problem, 'the page still draws').toBeNull();
      expect(page()).toContain(says);
      expect(page()).not.toContain('Aria');

      await readDms();
      expect(page()).toContain(draws);
      expect(page()).not.toContain(FAILED);
    },
  );

  interface ThreadSurface { surface: string; list: string; url: string; mount: () => ReactElement }
  const BRIDGE: ThreadSurface = { surface: 'Bridge', list: THREADS, url: ACTIVITY(10), mount: () => <BridgeThreads /> };
  const SYSTEM: ThreadSurface = { surface: 'System', list: THREADS, url: ACTIVITY(25), mount: () => <FullSystem /> };
  const ROOM: ThreadSurface = {
    surface: 'Ward Room', list: 'Threads', url: CHANNEL,
    mount: () => {
      void useStore.getState().selectWardRoomChannel('c-eng'); // the choice of a channel reads its threads
      return <WardRoomThreadList />;
    },
  };
  const THREAD_CASES: { field: string; at: ThreadSurface }[] = [
    { field: 'title', at: ROOM },
    { field: 'net_score', at: ROOM },
    { field: 'last_activity', at: ROOM },
    { field: 'reply_count', at: BRIDGE },
    { field: 'channel_name', at: BRIDGE },
    { field: 'author_id', at: SYSTEM },
    { field: 'author_callsign', at: SYSTEM },
    { field: 'thread_mode', at: SYSTEM },
    { field: 'created_at', at: SYSTEM },
  ];

  it.each(THREAD_CASES.map(({ field, at }): [string, string, ThreadSurface] => [field, at.surface, at]))(
    'N-2 [%s] %s: the page still draws without the list, and Retry reads it',
    async (field, _surface, { list, url, mount }) => {
      replies.push(answer({ threads: [THREAD, { ...THREAD, id: 't-2', [field]: ODD }] }), answer({ threads: [THREAD] }));
      const problem = await problemOf(show(mount()));
      expect(asked, 'premise: the list was read once').toEqual([url]);
      expect(problem, 'the page still draws').toBeNull();
      expect(line(list)).toBe(`${list}: ${FAILED}`);
      expect(page()).not.toContain('Hull review');

      await pressRetry(list);
      expect(page()).toContain('Hull review');
      expect(line(list)).toBeNull();
    },
  );

  it.each(NONE)('N-3 [%s] a DM whose fields have no value still draws', async (_what, value) => {
    useStore.setState({ wardRoomOpen: true, wardRoomView: 'dms' });
    replies.push(answer([{
      channel: { ...DM_ENTRY.channel, description: value },
      latest_thread: { ...THREAD, id: value, body: value, created_at: value, last_activity: value },
      thread_count: value, target_agent_id: null,
    }]));
    await show(<WardRoomPanel />);
    expect(asked, 'premise: the list was read once').toEqual([DMS]);
    expect(page()).toContain('dm-captain-ariaCPT');
    expect(line('DM log')).toBeNull();
  });

  it.each(NONE)('N-4 [%s] a thread whose fields have no value still draws', async (_what, value) => {
    const bare = Object.fromEntries(THREAD_CASES.map(({ field }) => [field, value]));
    replies.push(answer({ threads: [{ ...THREAD, ...bare }] }));
    await show(<BridgeThreads />);
    expect(asked, 'premise: the list was read once').toEqual([ACTIVITY(10)]);
    expect(page()).toContain('()'); // the row's reply count, without a number
    expect(line(THREADS)).toBeNull();
  });
});
>>>>>>> REPLACE
```

### TC

**TC-1.**

```
<<<<<<< SEARCH
    expect(badge()).toBe('3');
    expect(line('Unread counts')).toBeNull();
  });
});
=======
    expect(badge()).toBe('3');
    expect(line('Unread counts')).toBeNull();
  });
});

describe('BF-1195 a department that is not text', () => {
  it('C-13 the channel stays in the list, and the page still draws', async () => {
    const odd = { ...channelOf(LAB, 'lab', 'department'), department: { toString: 1 } }; // it throws as the key of a lookup
    net.plan(CHANNELS, listed(channelOf(SHIP, 'ship', 'ship'), odd));
    await show();
    const problem = await openWardRoom().then(() => null, String);
    expect(net.of(CHANNELS), 'premise: the channels were read once').toHaveLength(1);
    expect(problem, 'the page still draws').toBeNull();
    expect(shown()).toEqual(['ship', 'lab']);
  });
});
>>>>>>> REPLACE
```

| Case | On the base: the first failing assertion |
|---|---|
| N-1, 13 runs | `the page still draws`: the text of the error that the draw threw, not `null` |
| N-2, 9 runs | the same |
| C-13 | the same |
| N-3 and N-4, 4 runs | none: they pass on the base and guard what draws today |

- **No hang.** Every answer is ready when it is asked for, and both files' `flush` is bounded. After a throw on the base React has unmounted the page, and the files' `afterEach` resets the store and the network.
- **Two entries in N-1 and N-2.** A good entry stands beside the bad one, because the DM log compares times only when it has two.
- **Timers of the code under test.** The time limit of a read (15 s, `resourceState.ts:102`) is cleared when the read ends. The DM log's interval (15 s, WP:26) and the services' next read (10 s or later, `useServiceStatus.ts:112`) are cleared when the drawer unmounts, which `cleanup` does. No new case presses Shutdown (FS:222) or the phone card (`ConnectPhoneCard.tsx:62`).
- **Already covered:** entries without an id or a channel (L-1, D-1), a DM without a latest thread (D-1), and the DM log's failed and later good read (W-10 in `WardRoomLists.readFailed.bf1151.test.tsx`).

**No browser row.** No supported path of the vessel was found in which these fields have the wrong type (by reading, section 15; not measured in a browser). The rule depends on no layout, focus or real network, and the cases draw the real drawers with the real React.

## 5. Enumeration

**The readers of these lists.** `wardRoomDmChannels`, `wardRoomThreads`, `wardRoomChannels` and `useThreadActivity` over `ui/src` without tests:

- **Drawers:** WP, BC, PI, TL, BS, FS and CH.
- **Readers of other fields:** `BridgePanel.tsx:577` and `IntentSurface.tsx:173` take the length. `WardRoomThreadDetail.tsx:41` takes a channel's id and target.

**The writers.** `useStore.ts:2714, 2764` (threads), `:2814` (DMs), `:2687, 3558` (channels), and `useThreadActivity.ts:19`. The rows of the thread and DM lists all come from `readThreads` or `readDmChannels`; those of the channels all pass `usableChannels`.

**The tests whose double answers one of these lists with rows** send text, numbers, booleans or nothing in the checked fields: `FullSystem.test.tsx:426`, `BridgeEnvironmentFeed.ad1202.test.tsx:43`, `BridgeSystemComms.ad1202.test.tsx:14`, `wardRoomNetwork.ts:30-56`, TB:44-52 and `ui/e2e/ad1202-bridge-stations.spec.ts:62`. None becomes a failed read. The channel list's doubles are also in ten more e2e specs (`ad1202-bridge-shell`, `ad1308s2b-band`, `ad1308s3a-lifecycle`, `ad1308s3c-layout`, `ad1312s1a-crew`, `ad1312s1b-records`, `ad1312s2-knowledge`, `ad1312s3-settings`, `ad1312s4-administration` and `bf1064-pending-focus`, each `ui/e2e/<name>.spec.ts`); by reading, none gives a `department` that is not text (the search `rg -n 'wardroom/(dms|activity|channels)' ui` over the tests and specs finds 69 lines in 36 files, and a search of `ui/e2e` for a `department:` that is not quoted text finds only typed references to a string).

## 6. Mutation table

23 rows: 1 to 22 in WL, 23 in CH. Each `old` occurs once in its final file. Killers are by reading: a named case fails with its row applied, and others may fail too. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | `old` | `new` | Killed by |
|---|---|---|---|
| 1 | `thread, 'title',` | `thread,` | N-2 [title] |
| 2 | `'title', 'author_id',` | `'title',` | N-2 [author_id] |
| 3 | `'author_id', 'author_callsign',` | `'author_id',` | N-2 [author_callsign] |
| 4 | `'author_callsign', 'thread_mode',` | `'author_callsign',` | N-2 [thread_mode] |
| 5 | `'thread_mode', 'net_score',` | `'thread_mode',` | N-2 [net_score] |
| 6 | `'net_score', 'reply_count',` | `'net_score',` | N-2 [reply_count] |
| 7 | `'channel_name', 'created_at',` | `'created_at',` | N-2 [channel_name] |
| 8 | `'channel_name', 'created_at',` | `'channel_name',` | N-2 [created_at] |
| 9 | `'created_at', 'last_activity',` | `'created_at',` | N-2 [last_activity] |
| 10 | `holdsNoObject(entry.channel, 'description')` | `true` | N-1 [description object] |
| 11 | `holdsNoObject(entry, 'thread_count')` | `true` | N-1 [count list] |
| 12 | `isPreview(entry.latest_thread)` | `true` | N-1 [body number], N-1 [body object], N-1 [body list] |
| 13 | `thread, 'id', 'created_at', 'last_activity')` | `thread, 'created_at', 'last_activity')` | N-1 [thread id] |
| 14 | `thread, 'id', 'created_at', 'last_activity')` | `thread, 'id', 'last_activity')` | N-1 [created time] |
| 15 | `thread, 'id', 'created_at', 'last_activity')` | `thread, 'id', 'created_at')` | N-1 [last time] |
| 16 | `typeof (thread.body ?? '') === 'string'` | `typeof (thread.body ?? '') !== 'object'` | N-1 [body number] |
| 17 | `typeof (thread.body ?? '') === 'string'` | `typeof (thread.body ?? '') !== 'number'` | N-1 [body object], N-1 [body list] |
| 18 | `typeof (thread.body ?? '') === 'string'` | `['string', Array.isArray(thread.body) ? 'object' : 'string'].includes(typeof (thread.body ?? ''))` | N-1 [body list] |
| 19 | `typeof (thread.body ?? '') === 'string'` | `typeof thread.body === 'string'` | N-3 [null], N-3 [absent] |
| 20 | `!isObject(row[field])` | `(Array.isArray(row[field]) ? true : !isObject(row[field]))` | N-1 [count list] |
| 21 | `!isObject(row[field])` | `typeof (row[field] ?? {}) !== 'object'` | N-3 [null], N-3 [absent], N-4 [null], N-4 [absent] |
| 22 | `fields.every(` | `fields.some(` | N-2 |
| 23 | `typeof ch.department === 'string'` | `ch.department !== ''` | C-13 |

- **Rows 1 to 12** each take one check away, which is the base's behaviour for that field.
- **Row 18** lets a list through as a body. It is written without a bar for the tool.
- **There is no row for a check that comes after the drawer's call:** the check is at the read, before any drawer.

The campaign runs once, on the reviewed tree. Its baseline is TB (53 runs) and TC (24), and every row runs both. Record the base tree and the sha256 of WL, CH, TB and TC.

## 7. Milestones

One Builder delegation, about 14 tool calls; stop and report at 25. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**The host.** Applying the blocks may come at any time. Everything that starts a compiler or tests waits until the host is free.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in WL, CH, TB, TC or one of the six drawers since the tree in the header goes to the Architect. Repeat the searches of Absence Verified; a new hit goes to the Architect.
2. **Applies all blocks** in a scratch tree, records the sha256 of WL, CH, TB and TC, and runs `npx tsc -b`, the red table (M1) and the green table (M2). A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of Run A and Run B, and the whole suite's base after batch 9.

| Run | Files |
|---|---|
| A (2) | TB, TC |
| B (11) | the Ward Room's `WardRoomLists.readFailed.bf1151`, `WardRoomSends.bf1143`, `WardRoomThread.onScreen.bf1142` and `WardRoomPanel.leaveThread.bf1144`; the Bridge's `BridgeSystemComms.ad1202`, `BridgeEnvironmentFeed.ad1202`, `BridgeCommunications.bf1123` and `FullSystem.test`; `DesktopConsole.reads.bf1176`; and two guards, `singleEntry.guard.ad1308` and `convertedAreas.guard` |

Each run is guarded: one worker, the lane's memory cap and time limit. The counts of Run B are the orchestrator's measurement on the base.

**Act lines.** Count `not wrapped in act` in **both** streams of every run, for each file, on the base and on the candidate. The new cases are expected to add none. A rise in TB, in TC or in a file of Run B goes to the Architect. Silence nothing. The red run also prints React's own error reports; those are expected on the base only.

| Step | Do | Oracle |
|---|---|---|
| M1 | TB-1 to TB-6 and TC-1 on the base; Run A | 77 run, 23 fail and 54 pass, each fail at the assertion of section 4, no hang |
| M2 | WL-1, WL-2 and CH-1; Runs A and B | A 77 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 23 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The reads, their URLs, the time limit, the failure kinds and their words (BF-1151, BF-1177).
- The checks of the ids, of a DM channel's name and of the unread counts.
- Which channels are left out, and the console warning for them.
- The sorts, the drawers other than CH, and every exported type.
- How an answer in the vessel's types is shown.
- The vessel, and the files of BF-1190 to BF-1194.

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: F429 on #2034, with the channel list's lookup that BF-1177 added to it.

**One new row and one amendment for #2034,** after a duplicate search of the issue's body and comments (`dms/archive`, `searchOutcome`, `rereadWardRoomThread`, `WardRoomPostItem`): the row and the amendment are pre-existing, injected-only and by reading:

1. **The message search draws an answer whose rows are not checked** (P2; size: small). `searchOutcome` checks only that `results` is a list (BC:50-55). For example, a row that is `null`, a truthy number, `true` or a plain object in `thread.title` or `thread.body`, or a `channel` that is a plain object, throws while the results are drawn (BC:151-156; `0`, `false` and `null` in a title or a body draw as nothing, because the drawer reads `(value || '').slice(...)`).
2. **Amendment to F392** (the open thread's answer is not checked; the row stays open; evidence only). F392 (comment `8116870600`, P3) names the answer that is not checked against the thread that was asked for, and its `posts` that are not a list (`rereadWardRoomThread` stores `data?.thread` and `data?.posts ?? []` as they are). Add: the fields that the open thread draws are not checked either (`useStore.ts:2725-2746`): a title, callsign or body that is an object throws in `WardRoomThreadDetail.tsx:334, 337, 345, 375` or `WardRoomPostItem.tsx:127, 131`, which takes the page down by reading.

**For the main lane (vessel):** nothing that this change needs.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. No value that passes the two guards makes one of the six drawers throw.
2. No list that draws today becomes a failed read, except for the values that the Limits name.
3. `null` and missing fields pass as before.
4. A failed read keeps the rows read before and shows the existing line, with the existing words.
5. A channel whose `department` is not text stays in the list.
6. N-1, N-2 and C-13 fail on the base at the assertion of section 4, N-3 and N-4 pass there, and no case leaves a request or a timer behind.
7. The files compile under `strict`, and each `old` of section 6 occurs once in its final file.
8. The comments, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1195, claimed on #2173 (`8253697093`). The Architect found no use in the commit messages of all refs or in this tree on 2026-12-31. The orchestrator enumerates again before the commit.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1195 -- a wrongly typed field of a Ward Room entry does not take the page down (<date>, #2034 F429)
- **The rule.** A thread list or a DM list counts as not read when an entry holds an object in a field that a list draws, reckons with or uses as a key, or when the body of a DM channel's latest thread is there and is not text. The list's line shows and the rows read before stay, as for an entry without an id (BF-1151).
- **Where.** In the two guards of `wardRoomLists.ts`, before any drawer: the Ward Room's list, the DM log, the Bridge, its Communications settings, the System view and the profile.
- **The channel list** keeps a channel whose `department` is not text, in the grey of an unknown department.
- **Not left out and not normalized.** A list whose every entry is left out would say that there is no DM activity, and a normalized count would say 0.
- **Reach.** Injected-only: by reading, the vessel builds these answers from the columns of its schema, and no supported path producing a field of the wrong type was found.
- **What it does not cover.** One bad entry holds back its whole list, and Retry helps only when the vessel's answer changes. The line does not say what was wrong, and the profile has no line for a failed read (as before). A number as a title or a text as a time still draws (as before): a text that does not convert to a number can print as "Invalid Date", `NaNd ago` or `NaNd`, according to the drawer, and the order can be unreliable (a text of digits still gives a time). The message search and the open thread are not checked.
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1195 (<date>), #2034 -- a wrongly typed field of a Ward Room entry does not take the page down.**`
  - It keeps the last two bullets of the DECISIONS entry whole. Remaining: the new row and the amendment of section 9.
  - The orchestrator runs the ledger's status-word search on both headings before the commit.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: a wrongly typed field in a Ward Room list does not take the page down`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1195: a wrongly typed field of a Ward Room entry does not take the page down (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1195 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - If the vessel ever sent a Ward Room thread or DM with a field of the wrong type, for example a message body that is a number, drawing the list could take the whole page down.
  - Now such a list counts as not read. Its line says that the request failed and offers Retry, and the rows read before stay. The profile shows the rows read before or no DM section, because it has no such line. A channel whose department is not text stays in the list.
  - One bad entry holds back its whole list, and Retry helps only when the vessel's answer changes.
  - The message search and an open thread do not have this check yet.
  - The vessel is not known to send such a field, so nothing looks different. No request changes.
  - The change was tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite on the candidate: **628** files, **7,775** passed, 1 skipped with this change alone. If the measured base differs from 628 files and 7,748 passed, add 27 passed and no file to it.

**The Captain:** no live check. No supported path producing these values was found, by reading; not measured in a browser.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 23 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: BF-1151's rule that one malformed entry fails the read of these lists (`DECISIONS.md:96`). Not adopted here: BF-1177's rule for the channel list, which leaves such an entry out because that list is the way to every thread.

**External.** None searched: this is a type check on answers of our own vessel.

**Blind spots that the row does not name**

- React throws on an object it has to draw, so counts, titles and descriptions fail without any method call.
- The Communications settings draw the DM list too.
- An object that hides `toString` throws in a sum, a key and a lookup, where a plain object does not.

## 15. Verified Against Codebase (2026-12-31, tree `5fa024aca`)

| Claim | Line |
|---|---|
| the guards; the reads; `usableChannels` | WL:25-34; 36-53; 55-66 |
| the DM log: the entries, the sort, the time, the preview, the key, the description | WP:46-57, 66-68, 73, 88 |
| the profile's DM rows and their filter; the settings' rows | PI:224-227, 345-363; BC:172-182 |
| the thread rows | TL:67-105 with `timeAgo.ts:1-7`; BS:175-203; FS:82-89, 114-149 |
| the colour lookup | CH:14-18 |
| a failed read keeps the rows; its words | `ui/src/utils/resourceState.ts:41-50, 171`; `ui/src/components/ui/ResourceStatus.tsx:32-46` |
| the choice of a channel reads its threads | `ui/src/store/useStore.ts:2704-2719, 2748-2765` |
| the voices request of the profile and the vessel's answer to it | `ui/src/audio/voice.ts:1349-1365`; `src/probos/routers/avatars.py:181-185` |
| the vessel's DM list, thread lists and channels | `src/probos/routers/wardroom.py:145-172, 247-252, 269-274, 424-456` |
| their rows come from columns declared with SQLite's TEXT, REAL and INTEGER affinities, `NOT NULL` for the data columns (the tables are not `STRICT`, the `id` columns declare only `PRIMARY KEY`, and the dataclasses do not enforce their annotations); the count is a `COUNT(*)` | `src/probos/ward_room/models.py:97-125`; `threads.py:331-353, 505-516` |
| the channels of the snapshot are the same rows | `src/probos/runtime.py:6855`; `src/probos/ward_room/channels.py:293-297` |
| React throws on an object as a child, and makes a key with `"" +` | `react-dom` `cjs/react-dom-client.development.js:6093-6106`; `react` `cjs/react-jsx-dev-runtime.development.js:72-81, 243-245` |
| an error of a render that nothing caught is kept for `act` | `react-dom` `cjs/react-dom-client.development.js:9427-9428` |
| `strict`; the tests are type-checked | `ui/tsconfig.json:14, 21` |

### Absence Verified

- **No error boundary.** `componentDidCatch`, `getDerivedStateFromError` and `ErrorBoundary` over `ui/src`: 0.
- **No other importer of WL.** `from '.*wardRoomLists'` over `ui/src`: 4 lines in 3 files (`useThreadActivity.ts:5`, `WardRoomPanel.tsx:10`, `useStore.ts:63-64`).
- **No other reader of a DM entry's latest thread.** `latest_thread` over `ui/src` without test files: WL:13, WP:49-50, PI:353-356 and the double `wardRoomNetwork.ts:54`.
- **The anchors occur once.** In TB: the header line `:3`, `const DMS =` `:30`, the services route `:34`, `const LISTS =` `:42`, `[DMS, DMS, DMS]` `:243`. In TC: of the five lines with `toBe('3')`, only `:328` is followed by the counts line and the end of the file.
- **The number is free.** `BF-1195`, `bf1195` and `bf-1195` over this tree: 0. `git log --all --grep=BF-1195`: 0.
- **The tracker anchors occur once.** `^## Era V ` in `DECISIONS.md`: line 11. `# ProbOS Progress` is line 1 of `PROGRESS.md`.

Not run for this prompt: any test, build, type check, block checker or browser. The React lines were read in the main checkout's installed packages, because this tree has none. The base runs of TB (27) and TC (23), the red and green tables, the act lines and the mutation killers are by reading.

## Build notes

Built on 2026-12-31 (clock times below are UTC, written with `Z`), in the work tree `D:\ProbOS-worktrees\speech-hxi-f209` on the branch `fix/bf-1195-a-wrongly-typed-field-of-a-ward-room-entry-does-not-take-the-page-down-20261231`, cut from `origin/main` `d18492278a50` (the merge of the main lane's pull request #2357, merged on 2026-12-31 at 15:51:46Z; its `ui` tree is `10c045679675a34894b19ac6559e9741ec91dc69`), and merged, with the other items of batch 10 (BF-1193, BF-1194 and BF-1195), into the batch branch `fix/bf-1193-bf-1194-bf-1195-the-hxi-batch-10-20261231`, cut from `origin/main` `4c1af4ebbda4d418c475a8ada103c2c70ff9e4a9` (the merge of batch 9's pull request #2360, merged 2026-12-31 at 19:30:49Z; its `ui` tree is `144746219251bb40846f191eca704db3da3194d1`) by three merge commits (`a89c83bce` for BF-1193, `141749baf` for BF-1194 and `b281345ed` for BF-1195; the batch's `ui` tree is `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`, which differs from `144746219251` only by the 8 `ui/` paths of the three items; no merge conflict arose), and then the gated head `e5c511c4e8b916926fbbc06e7ca55d382f36ea54` of the main lane's pull request #2361 (the must-know list, a reply's named source and ages in the review prompt: 37 paths, none of them under `ui/`; opened 2026-12-31 at 21:06:49Z and still open when this merge was made) by a fourth merge commit, `901af5a70` (made at 21:07Z, after the documents were committed), so that this branch's own broad gate runs on a head that already holds that move; the two trackers (`PROGRESS.md` and `DECISIONS.md`) and the ledger pair conflicted at the top, where both lanes add their entries, and were merged with the main lane's entries first (a script proved that each tracker is exactly the union of the two sides, and the ledger pair was regenerated by `scripts/gen_ad_ledger.py`, which reads current); no other path conflicted, and the batch's `ui` tree stays `ccd6c480ce87`. One change for #2034 (F429): **BF-1195**: a wrongly typed field of a Ward Room entry does not take the page down. UI and documents only; no new AD number. The number BF-1195 was claimed on #2173 (`8253697093`, which names the range BF-1190 to BF-1195), and the main lane confirmed the range (`8254208895` at 12:39Z and `8256798610` at 14:32Z); the orchestrator enumerated the BF numbers on 2026-12-31 at 18:05Z, before this contract was committed (`enum_bf_numbers.py --floor 1184`; the record is `bf-enum-b10-bf1195.txt` in the lane's files): BF-1195 stood in no git subject and in no prompt file (the highest in each is BF-1194), in no issue title (the highest in a title is BF-1158) and in no row of the roadmap's Bug Tracker (the highest there is BF-927), and no note of #2173 names it except through that range; the notes of #2173 name BF-1187 to BF-1189 and BF-1196 and higher as the main lane's. Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's record.

### What was built

- **The contract** `prompts/bf-1195-a-wrongly-typed-field-of-a-ward-room-entry-does-not-take-the-page-down.md`: drafted by `claude-architect` (Opus 5.6) on 2026-12-31 and revised twice by the orchestrator and the Architect: revision 1 after contract review round 1 (one P2, three P3, one P4 and one size finding, all verified and adopted: the titles of the new runs print their labels in quotes, so the labels of the mutation table did not match them; two sentences about the vessel were stronger than the reading that backs them, and the schema's columns are SQLite affinities and not enforced types; the second proposed row repeated part of F392; the descriptions of what throws did not qualify a body of `0` or `false`, a list of objects in the DM log or the text that a bad time prints; the census of test doubles left out the channel list's fixtures; and the voices fixture held a property that nothing reads: the orchestrator repaired the text and deleted that property, and the Architect rewrote the titles of the new runs) and revision 2 after round 2, a review of the delta (two P3 and one P4 text findings, adopted: the sentences about a text used as a time were not qualified for a text of digits, the message search's follow-up named every title or body that is not text as a throw, and the F392 amendment gave F349 a reason that is not its own: the orchestrator repaired the text of those places and the wording of the DECISIONS block that followed it; no production or test block changed). The contract was committed before the code, as `d1c1e7898` (revision 2) at 18:06:10Z. The DECISIONS entry (DC-1) is the contract's own; the orchestrator pastes it with the build's date and one phrase made exact (see Review). There is no architecture page for this change, and the roadmap gets no row.
- **BF-1195: a wrongly typed field of a Ward Room entry does not take the page down.** The Ward Room's reads checked an entry's id and, for a DM channel, its name (`wardRoomLists.ts`, WL:25-34 on the base), but the lists draw more fields than that: a thread's title, author, mode, score, reply count, channel and times, a DM channel's description and thread count, and the id, times and body of its latest thread. An object in a field that a drawer draws (React throws on it), reckons with or uses as a key (an object that hides `toString` throws in a sum, a key or a lookup), or a latest thread's body that is there and is not text (the DM log and the profile cut it with `slice`), took the whole page down by reading, because `ui/src` has no error boundary. Now two small checks in WL (`holdsNoObject` and `isPreview`) are used by the two guards of the reads (`isThreadList` and `isDmChannelList`): a list that holds such a value counts as not read, which is BF-1151's rule for an entry without an id, so the list's line shows ("Request failed. Retry the request.") and the rows read before stay, marked as old, and no drawer changes: the Ward Room's list, the DM log, the Bridge, its Communications settings, the System view and the profile all take their rows from those reads. The channel list's colour lookup (`WardRoomChannelList.tsx`, CH-1) takes a `department` that is not text as an unknown department: a department channel stays in the list with the grey `#`, and a ship channel keeps its amber, because its colour does not read `department`. `null`, a missing field, a number where a text is drawn and a text where a time is drawn pass as before. Reach: injected-only: by reading, the vessel builds these answers from the columns of its schema and from counts, and no supported path producing a field of the wrong type was found. Limits, as the contract states them: one bad entry holds back its whole list, and Retry helps only when the vessel's answer changes (the DM log asks again every 15 s while it is open); the line does not say what was wrong; the profile has no line for a failed read (unchanged); a value that draws today still draws, also when its type is wrong, with the two exceptions above; the message search and the open thread are not checked (the follow-ups below); and only jsdom was measured, no browser.
- **The files.** Production (2): `ui/src/store/wardRoomLists.ts` (122 to 136 lines, +16 and -2; WL-1 and WL-2) and `ui/src/components/wardroom/WardRoomChannelList.tsx` (86 to 87 lines, +2 and -1; CH-1). Tests: 2 existing files changed: `ui/src/components/bridge/__tests__/threadLists.readFailed.bf1151.test.tsx` (TB, 245 to 377 lines, +135 and -3; TB-1 to TB-6) and `ui/src/components/wardroom/__tests__/WardRoomChannels.readFailed.bf1177.test.tsx` (TC, 331 to 343 lines, +12 and -0; TC-1): 27 new runs (N-1 13, N-2 9, N-3 2, N-4 2 and C-13 1), 77 runs in the two files (TB 53, TC 24); no existing case changes and none is retired. Four paths in all, 165 insertions and 6 deletions (the commit `360c7760b` at 19:35:40Z). UI and documents only: nothing under `src/`, `tests/`, `config/`, `scripts/` or `desktop/` changes.
- **The files equal the Architect's emitted files by sha256.** The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test run in its brief; it applied the seven test blocks and then the three production blocks, checked by hash (25 tool calls, 10 of them edits: 7 for M1 and 3 for M2). The orchestrator compared the hashes itself, on the work tree and again on the clean tree of the commit (and later on the batch tree): `wardRoomLists.ts` `B45BF042CAB8D078791A4C32F982DBD4004F9B84F4A046BAC749F152837046C8` (the base's is `07C943700A9D3062A64653936F5CB2EB0E7B902A8013FFAE5E1D2D5896160901`), `WardRoomChannelList.tsx` `9BD8AB0A647D588D923D180A72E199CD25B081419325744354F752663713A891` (the base's is `3078C9D494F4A56277B20AE31254D849C6299CAD4B6F82746D60EE9E7EA808E6`), TB `703FE38A618E1F841D6DA6F022AEEC3158B8A0492A3193BA938C00B5BDDBAB33` (the base's is `0EC369CF77D2F6C5E53F1C1E3B78EA6D6E51285E49D701133664A9CF12766AFB`) and TC `03F30DB5F43BC11A6649A9414464A15D794515835B15D748E5F2FB7FCB737353` (the base's is `067773D0BA2776B4866FFA5DA0AA196540F233430A4F4DF6295AB1DDD4CA01BF`); the hashes are those of the files as they stand in the work tree (CRLF, as the repository's setting checks them out). The block checker read revision 2 CLEAN (3 production blocks, 7 test blocks, 1 tracker block, 0 new files, 11 SEARCH/REPLACE pairs, 23 mutation rows).
- **Not changed,** as the contract's section 8 lists: the reads, their URLs, the time limit, the failure kinds and their words (BF-1151 and BF-1177); the checks of the ids, of a DM channel's name and of the unread counts; which channels are left out, and the console warning for them; the sorts, the drawers other than the channel list, and every exported type; how an answer in the vessel's types is shown; the vessel.

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time, the coordination issue read before each step). Run definitions: **A** = TB and TC (77 runs, 27 of them new); **B** = eleven neighbouring files that read or draw these lists, run as one group (`BridgeCommunications.bf1123` 27 runs, `BridgeEnvironmentFeed.ad1202` 9, `BridgeSystemComms.ad1202` 41, `FullSystem` 74, `DesktopConsole.reads.bf1176` 4, `convertedAreas.guard` 64, `WardRoomLists.readFailed.bf1151` 20, `WardRoomPanel.leaveThread.bf1144` 4, `WardRoomSends.bf1143` 39, `WardRoomThread.onScreen.bf1142` 17 and `singleEntry.guard.ad1308` 4). **The base** is the tree of `6bd4c238e` (a clean scratch tree, `D:\ProbOS-worktrees\speech-hxi-scratch9`, whose `ui` tree `10c045679675` equals that of `origin/main` `d18492278a50`; the candidate's TB and TC were copied over the base's tracked files for the red table, and the files were restored from the index afterwards: 0 entries left). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record; Vitest's own `Start at` line in each retained log is a few seconds later), and for `npx tsc -b` the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1195` of the lane's files; the raw logs are in `C:\Users\seang\AppData\Local\Temp\hxi-capped\`, copied to `capped-b10` of the lane's files). Each run was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (19:25:35Z) | exit 0 (23.2 s, peak 1,440 MB) |
| The red table (TB and TC over the base's code, 19:26:07Z) | **A: 77 run, 23 failed and 54 passed**, exit 1 (8.4 s, peak 453 MB; TB 31 passed and 22 failed, TC 23 passed and 1 failed), with no hang, 3 `stderr |` headers and 0 `not wrapped in act` lines; each failure is at the assertion the contract names ("the page still draws"): 12 runs fail with React's "Objects are not valid as a React child", 7 with `TypeError: Cannot convert object to primitive value` and 4 with `TypeError: ... .slice is not a function`; the failing runs are N-1 (13), N-2 (9) and C-13 (1); the 54 runs that pass on the base are the 50 earlier runs of the two files and the 4 runs of N-3 and N-4, which the contract says pass there |
| Green on the candidate (19:26:27Z) | **A 77 passed** (TB 53, TC 24), 0 `not wrapped in act` lines and 1 `stderr |` header (React's warning about a missing list key in the earlier case L-1, 8.4 s, peak 442 MB) |
| B on the base (19:26:46Z) | **303 passed** (11 files in one group; 54.5 s, peak 504 MB), 3 `stderr |` headers and 2 `not wrapped in act` lines in 1 file (`BridgeEnvironmentFeed.ad1202`) |
| B on the candidate (19:27:55Z) | **303 passed** (54.9 s, peak 501 MB), each file's passed, failed and skipped counts equal to the base's, the same 3 headers and the same 2 act lines in the same file |

### Campaign of record

The mutation campaign is the 23 rows of the contract's section 6 over a baseline of 77 runs (TB and TC; every row runs both files). It runs one process at a time through the guarded wrapper (one worker, a 1,024 MB cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f209`, at the contract's commit `d1c1e7898` with the candidate's four files staged, which the commit `360c7760b` holds exactly; the files equal the oracle, hash-checked first and restored by hash after every row), each row a one-line `old` to `new` change of `wardRoomLists.ts` (rows 1 to 22) or `WardRoomChannelList.tsx` (row 23) that the cases its cell names are to kill. **It ran once, as 24 runs (the baseline and 23 rows) from 19:29:15Z to 19:34:30Z (the campaign's start and exit stamps in the chain's log): the baseline passed 77 of 77, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap.** The record is `campaign-bf1195.json` in the lane's files (the runner's log is `campaign-run.log`; the campaign copy of the contract, `contract-r2-campaign.md`, differs from revision 2 only by the file column that the runner reads). Rows 1 to 9 each take one field out of the thread guard's list and fail only the N-2 run of that field; rows 10 and 11 take the DM guard's check of the description and of the thread count away (3 and 2 runs fail); row 12 takes the latest-thread check away as a whole (8 runs); rows 13 to 15 take one of its three fields out (1 run each); rows 16 to 18 loosen the body check so that a number (2 runs), an object and a list (3) or a list (1) pass; row 19 makes a body that is `null` or missing fail (2 runs); rows 20 and 21 loosen the object test so that a list passes (2 runs) or so that `null` and a missing field fail (4 runs, N-3 and N-4); row 22 takes `every` to `some` (12 runs: the 9 runs of N-2 and 3 of N-1); and row 23, which lets a `department` that is not text reach the lookup, fails C-13.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TB 53 runs and TC 24 runs | none (baseline) | none | 77 passed (77) | none |
| 1 | `ui/src/store/wardRoomLists.ts` | N-2 [title] | 1 failed, 76 passed (77) | **N-2** |
| 2 | `ui/src/store/wardRoomLists.ts` | N-2 [author_id] | 1 failed, 76 passed (77) | **N-2** |
| 3 | `ui/src/store/wardRoomLists.ts` | N-2 [author_callsign] | 1 failed, 76 passed (77) | **N-2** |
| 4 | `ui/src/store/wardRoomLists.ts` | N-2 [thread_mode] | 1 failed, 76 passed (77) | **N-2** |
| 5 | `ui/src/store/wardRoomLists.ts` | N-2 [net_score] | 1 failed, 76 passed (77) | **N-2** |
| 6 | `ui/src/store/wardRoomLists.ts` | N-2 [reply_count] | 1 failed, 76 passed (77) | **N-2** |
| 7 | `ui/src/store/wardRoomLists.ts` | N-2 [channel_name] | 1 failed, 76 passed (77) | **N-2** |
| 8 | `ui/src/store/wardRoomLists.ts` | N-2 [created_at] | 1 failed, 76 passed (77) | **N-2** |
| 9 | `ui/src/store/wardRoomLists.ts` | N-2 [last_activity] | 1 failed, 76 passed (77) | **N-2** |
| 10 | `ui/src/store/wardRoomLists.ts` | N-1 [description object] | 3 failed, 74 passed (77) | **N-1** |
| 11 | `ui/src/store/wardRoomLists.ts` | N-1 [count list] | 2 failed, 75 passed (77) | **N-1** |
| 12 | `ui/src/store/wardRoomLists.ts` | N-1 [body number], N-1 [body object], N-1 [body list] | 8 failed, 69 passed (77) | **N-1** |
| 13 | `ui/src/store/wardRoomLists.ts` | N-1 [thread id] | 1 failed, 76 passed (77) | **N-1** |
| 14 | `ui/src/store/wardRoomLists.ts` | N-1 [created time] | 1 failed, 76 passed (77) | **N-1** |
| 15 | `ui/src/store/wardRoomLists.ts` | N-1 [last time] | 1 failed, 76 passed (77) | **N-1** |
| 16 | `ui/src/store/wardRoomLists.ts` | N-1 [body number] | 2 failed, 75 passed (77) | **N-1** |
| 17 | `ui/src/store/wardRoomLists.ts` | N-1 [body object], N-1 [body list] | 3 failed, 74 passed (77) | **N-1** |
| 18 | `ui/src/store/wardRoomLists.ts` | N-1 [body list] | 1 failed, 76 passed (77) | **N-1** |
| 19 | `ui/src/store/wardRoomLists.ts` | N-3 [null], N-3 [absent] | 2 failed, 75 passed (77) | **N-3** |
| 20 | `ui/src/store/wardRoomLists.ts` | N-1 [count list] | 2 failed, 75 passed (77) | **N-1** |
| 21 | `ui/src/store/wardRoomLists.ts` | N-3 [null], N-3 [absent], N-4 [null], N-4 [absent] | 4 failed, 73 passed (77) | **N-3**, **N-4** |
| 22 | `ui/src/store/wardRoomLists.ts` | N-2 | 12 failed, 65 passed (77) | N-1, **N-2** |
| 23 | `ui/src/components/wardroom/WardRoomChannelList.tsx` | C-13 | 1 failed, 76 passed (77) | **C-13** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** The tree is the batch branch `fix/bf-1193-bf-1194-bf-1195-the-hxi-batch-10-20261231` at `b281345ed3ed4eda9014f5a7c02d69a23d9fd48f` (its `ui` subtree `ccd6c480ce87a08eb5af35b8899edb3e0600ace6`; against `origin/main` `4c1af4ebbda4` (the merge of batch 9's pull request #2360), whose `ui` subtree is `144746219251bb40846f191eca704db3da3194d1`, eight `ui/` paths differ). The merge of the main lane's gated head into the batch branch (the fourth merge commit `901af5a70`, made after this run) holds no `ui/` path, so the batch's `ui` subtree is still `ccd6c480ce87`; that does not make this run a measurement of the merged tree: four test files of the suite (`BridgeFaults.test.tsx`, `ownedStepsApi.test.ts`, `ApprovalWave.test.tsx` and `IntentSurface.bf812.test.tsx`) start a Python process with the work tree's `src` on `PYTHONPATH`, and the merge brought in changes under `src/` (18 paths); the pull request's CI runs the whole UI suite on the merge ref. `npx tsc -b` there: exit 0 (29.4 s, peak 1,328 MB; the ledger `tsc-guarded.csv`, 19:51:08Z). The whole suite ran in three shards of one worker each through the orchestrator's runner, started together with the type check (the host had 32 logical processors and no gate of either lane; the main lane's single-process Python test streams, which it had announced on the coordination issue, ran beside it), after the start note on the coordination issue (`8263949719`) and each after a read of that issue (shards at 19:50:36Z, 19:50:36Z and 19:50:36Z; the commit charges read at their starts: 60.7%, 60.7% and 60.6%): **628 files, 7,785 passed and 1 skipped** (shard 1: 210 files and 2,455 passed, 517.6 s, peak 1,399 MB; shard 2: 209 files and 2,802 passed, 550.3 s, peak 1,265 MB; shard 3: 209 files and 2,528 passed and 1 skipped, 500.7 s, peak 1,447 MB). The base is that `ui` subtree `144746219251`, on which the whole-suite run of the previous batch measured **628 files, 7,748 passed and 1 skipped**; this batch adds 37 runs and no file (BF-1193 2 runs, BF-1194 8 runs and BF-1195 27 runs, each in an existing file), and 628 files and 7,748 + 37 passed are the measured 628 and 7,785. No test failed. The live archive file was unchanged around each shard (the runner compares its time and length before and after).

**The page.** None: the contract gives no browser row, because no supported path of the vessel was found in which these fields have the wrong type (by reading; not measured in a browser), the rule depends on no layout, focus or real network, and the cases draw the real drawers with the real React. The change was tested in jsdom only, and not against the real vessel.

### Review

- **Contract:** round 1 NOT READY (one P2, three P3, one P4 and one size finding, all verified and adopted as revision 1), round 2 (a delta review by the same reviewer) NOT READY (two P3 and one P4 text findings, all verified; repaired as revision 2); the reviewer a read-only `Diff Reviewer` on `gpt-6.1-sol`, nothing run. No round 3, under the lane's rule for text-only repairs.
- **Code, round 1:** a read-only `Diff Reviewer` on `gpt-6.1-sol` (brief `review-code1-brief.md`, 13,004 bytes), run on the staged diff (index tree `6246c9b4f260483d468b539cde0990b487e517de`; no test, build, browser or server was started by it; 825 s): **READY, `Size findings` 0, with one P4 finding of injected-only reach, recorded and not repaired:** the contract's words that a `department` that is not text "gets the grey of an unknown department" (the comment that WL-2 writes in `wardRoomLists.ts`, the contract's section 2 with its table, and its DECISIONS block) are exact only for a department channel, because `channelTypeColor` tests a ship channel first (`WardRoomChannelList.tsx:15`), so a ship channel keeps its amber. The code is as reviewed and its hashes are the Architect's; the DECISIONS entry is made exact when it is pasted (it says that a department channel keeps the grey and that a ship channel keeps its amber), the PROGRESS entry says the same, and the comment in `wardRoomLists.ts` and the contract's own sentences stay as committed. It reproduced the 26 titles of TB (13, 9, 2 and 2) and the counts (TB 53 and TC 24 runs, 77 in all; on the base 23 fail and 54 pass), found each of the 23 mutation anchors once, traced the importers of WL (4 import lines in 3 files), listed the timers of the code under test (the DM log's 15 s interval, the System view's 200 ms blur timeout and a read's 15 s time limit) and counted the historical fixtures that answer these lists (69 lines in 36 files on the base, 70 in 36 on the candidate: the added channel route).
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates): the one new row and the one amendment of the contract's section 9. The row: the message search draws an answer whose rows are not checked (P2, injected-only: `searchOutcome` checks only that `results` is a list, so a row that is `null`, a truthy number, `true` or a plain object in `thread.title` or `thread.body`, or a `channel` that is a plain object, throws while the results are drawn). The amendment to F392 (the open thread's answer is not checked; the row stays open; evidence only): the fields that the open thread draws are not checked either (`useStore.ts:2725-2746`), so a title, callsign or body that is an object throws in `WardRoomThreadDetail.tsx` or `WardRoomPostItem.tsx`. Row F429 is repaired by this change, with the channel list's lookup that BF-1177 added to it. #2034 stays open.
