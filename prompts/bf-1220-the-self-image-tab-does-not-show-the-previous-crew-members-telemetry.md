# BF-1220 -- The Self-image tab does not show the previous crew member's telemetry

**Drafted by:** `claude-architect` (Claude Code, Opus 5.6), 2027-01-01

**Revised by:** `claude-architect` (Claude Code, Opus 5.6) and the HXI orchestrator, 2027-01-01, in three rounds of the contract review and the round-three brake. Revision 1 (27 hunks: text, and two comment lines of the new test file; AP-1 and every assertion unchanged) after round 1 (seven findings of the text, three P3 and four P4): the socket's guarantees name what the page tries and what the vessel refuses; the first-read table names its conditions; the counts of reads are stated for the telemetry logic and for the history's scheduling; the reach guards; the hidden-history follow-up; two enumerations; and the filing qualification. Revision 2 (10 hunks: text, and one more comment line of the new test file) after round 2 (four findings of the text, two P3 and two P4): the channel and the order of the first answers (a first HTTP request can fail after the socket's snapshot; the history kept under a 503 is hidden and is never shown again), the optional check's socket error frame, and the test comment about the vessel's first snapshot. Revision 3 (4 hunks, text only) after round 3 (one P4 finding of the text) and the round-three brake, which the Architect decided as a rescope with the design line "holds", without a fourth round: three sentences about the base now depend on what the tab has received since it was mounted, not on what one crew member had (the first row of the table, the values that stand under an error line, and the condition on which the base's history is already mounted). The production block AP-1 and the new test file's runs are unchanged since the draft.

**Status:** revision 3, after round 3 of the contract review and its round-three brake (rescope): final
**Issue:** #2034. It stays open.
**Closed by this change:** the row of the Self-image tab (to be filed after the merge of batch 16, and ticked by this change)
**Depends on:** batch 16 (the tree only, no behaviour).
**Tests:** 6 new runs in 1 new file. No existing case changes.
**Tree of every anchor:** `HEAD:ui` = `94ab162caa42830ff4288a648efa22d431a512b3` (read at `7a197de60f82c0379c8677339084c57bd2aa8887`). Blobs: AP `098ebd61846789ec16fec5cf4fb8ad869bebcf8d`, SI `590d229620ec3a2df5994beb65f542eb84eceb0d`. The orchestrator re-anchors on the tree the batch is built on, and records the sha256 of AP and TN.

## 0. Scope

What the Self-image tab shows after a change of crew member. UI only.

**Short names:** **AP** `ui/src/components/profile/AgentProfilePanel.tsx`; **SI** `ui/src/components/profile/SelfImageTab.tsx` (read only); **WT** `ui/src/components/profile/ProfileWorkTab.tsx` (read only); **TN** `ui/src/components/profile/__tests__/AgentProfilePanel.selfImage.bf1220.test.tsx` (new).

**Other changes**
- Batch 16: BF-1214 (`20efc7fa5`) changes `ProfileServiceTab.tsx` and its test. BF-1216 (`049c62d08`) changes `useServiceStatus.ts` and `FullSystem.test.tsx`. BF-1215 names `useSourceBindingsStore.ts` and its test. AP and SI are not among them.
- Batch 17: BF-1218 and BF-1219 name AP as a mount of the chat tab and as the file that this change edits. They change neither AP nor SI. Nothing is read from them.
- The trackers `DECISIONS.md` and `PROGRESS.md` are edited by every change.

| Blocks | New runs | On the base | Mutation rows | Whole suite, this change alone on the read tree |
|---|---|---|---|---|
| AP-1, TN | 6 | 3 fail, 3 pass | 1 to 4 | 633 files, 7,922 passed, 1 skipped (predicted) |

## 1. Problem

`SelfImageTab` keeps its last snapshot and its error line without the crew member they are for (SI:82-83). Its divergence history does the same with its last answer and its hidden state (SI:304-305). Their effects run again for a new crew member, but do not empty these first (SI:85-243, 307-341). AP:895 mounts the tab without a key, so all of it lives on when the crew member changes while the tab is open.

- The earlier crew member's signals, voice modulation and avatar summary stay under the new name until the new one's first snapshot.
- If an error of the new one comes before his first snapshot, from the read or from the socket, they stay under that error line.
- The earlier one's history stays until a read of the new one's history succeeds or answers 503. A success shows the new one's. A 503 hides the section, until a later read succeeds and shows the new one's (SI:315-326, 343). Any other failure leaves on screen what was there, without a word (SI:328-331).
- The earlier one's error line stays until the new one's first snapshot, or until an error of the new one replaces it.

**Reach.** Ordinary, by reading, not measured in a browser. Brief when the new crew member's first snapshot and his history both come at once. The values stay longer when his snapshot is slow, when his socket opens and sends nothing, or when his telemetry reads fail before it. The history stays longer when its reads are slow, or fail with anything but a 503. AP is the only production mount of the tab, and `ui/src/App.tsx` the only mount of AP, so this is the full HXI and not Compact or Mobile. The tab is offered for a crew member, and also while the profile is still unknown (AP:429, 464-466): for an agent who is not crew it stays until his profile says so. The chosen tab stays chosen when the crew member changes (AP:122, 470), except after a notification that matches (below the table). These change him under an open tab:

| What he does | Line |
|---|---|
| presses another row of the crew roster | `ui/src/components/CrewRosterPanel.tsx:249` |
| presses another orb | `ui/src/components/CognitiveCanvas.tsx:47`; `ui/src/canvas/agents.tsx:436` |
| runs a crew command in the command palette | `ui/src/components/bridge/paletteCommands.ts:59` |
| starts a new chat with one crew member | `ui/src/components/chats/NewChatModal.tsx:67` |
| opens an ordinary 1:1 conversation from the chats list or from a work item | `ui/src/components/chats/ChatsPanel.tsx:384`; `ui/src/components/work/WorkBoard.tsx:927` |
| types a crew link, or the link of a 1:1 conversation, into the address bar | `ui/src/navigation/roomUrl.ts` |

A group room shows only Chat (AP:462-463), so it does not show the fault. A notification that matches the room on screen in its live generation, its thread and its host selects Chat just after the room opens (AP:127-133). One that does not match leaves the chosen tab as it is.

**The vessel, by reading** (`src/probos/routers/agents.py`).

| Request | Answers |
|---|---|
| socket `/{id}/avatar-telemetry-stream` (`:2112`) | It refuses before the handshake when the crew-scope check fails (`:2131-2132`), when avatars or telemetry are off, or for an unknown id (`:2137-2149`). After the handshake it can send an error frame and close, when a telemetry service is missing or there are too many connections (`:2162-2176`). When these gates pass it tries to send a full snapshot first (`:2197-2212`); a failure of that is only logged (`:2233-2237`). Then come snapshots and diffs |
| `GET /{id}/avatar-telemetry` (`:2022-2048`) | 200 with the snapshot; 401 or 403 when the crew-scope check fails (`:2026`; `auth.py:52-72`); 503 when avatars or telemetry are off; 404 for an unknown id |
| `GET /{id}/avatar-telemetry/divergence-history` (`:2610-2669`) | 200 with `agent_id`, `history` and `aggregate`; 503 when avatars, telemetry or divergence detection are off; 404 for an unknown id |

Every 503 of these two reads comes from a setting of the whole vessel, not of one crew member. All three settings are on as shipped (`config/system.yaml:1565, 1616, 1625`).

## 2. Solution

The tab gets `key={agentId}` at its mount in AP. A change of crew member removes the old tab and mounts a new one, which starts at "Awaiting telemetry…". The Profile, Memory and Lessons tabs have the same key (AP:890, 893, 898). The divergence history is a child of the tab, so it is new too.

A is the crew member before, B the one on screen, and the Self-image tab stays chosen. At the change A's values and history are on screen, without an error line, unless the row says otherwise. B's snapshots, errors and reads are those since the change.

- **Telemetry.** A snapshot or an error can come from the read or from the socket. Once B has a snapshot, a later error is the same on the base and now: it stands over his values until the next snapshot (SI:106, 110, 167, 176, 187). That includes a first HTTP read that fails after the socket's first snapshot.
- **History.** Once B has a snapshot or an error, and a read of his history has succeeded or answered 503, the section is the same on the base and now: a success shows his history, a 503 hides the section until a later success, and any other failure leaves it as it is (SI:315-331, 343).

| Moment | On the base | Now |
|---|---|---|
| Since the tab was mounted, no snapshot and no error has come, for any crew member | "Awaiting telemetry…" | the same |
| B has no snapshot and no error yet | **A's values**. With them **A's history** until a read of B's history succeeds (then B's history) or answers 503 (then no history section, until a later success shows B's). Any other failure leaves what was there | "Awaiting telemetry…" |
| B's first snapshot is there, and no read of his history has ended yet | B's values, **A's history** | B's values, history "loading…" |
| an error of B comes before he has received a snapshot, from the read or from the socket | the error line over **A's values** | the error line, and no values |
| B has a snapshot or an error, and every read of his history that has ended failed, not with a 503 | **A's history** | history "loading…" |
| A's error line was on screen at the change; B has no snapshot and no error yet | **A's error line**, over the values that stood under it, if any (**A's**, or those of a crew member before him if A had no snapshot) | "Awaiting telemetry…" |
| A's history was hidden by a 503; no read of B's history has succeeded or answered 503 yet | hidden | history "loading…", once B has a snapshot or an error |
| a read for A, or a frame of his socket, comes late | nothing changes | the same |
| A is chosen again while A is on screen | the tab starts no new read for it, and his values stay | the same |
| B's values are on screen, and he goes back to A | **B's values** until A's first new snapshot, under A's error line if an error comes before it | "Awaiting telemetry…" until then, or until an error |

**Late answers.** Each effect run has its own `cancelled` flag, set by its cleanup. It guards both reads and the socket's frames (SI:104, 110, 162, 316, 323), and it works on a removal as on a change.

**What a remount changes besides the state.** The tab closes its socket, if it has one, and tries a new one, as on the base, because the effect depends on `agentId` (SI:237-243). The history's reads can start later (the Limits). The tab has no toggle and no choice of the Captain's. Only the scroll position of the history's own list is lost, and that list was another crew member's.

### Limits

- The loading line shows at each change of crew member while the tab is open, also when he goes back to one he saw before.
- B's history is read only once he has a snapshot or an error, as when the tab is first opened, and its 5 s polls start then. While he has neither, it is not read. On the base the first read came at once when the history was already mounted, that is when a snapshot or an error had come since the tab was mounted, for A or for a crew member before him (SI:245-251, 334-335). Otherwise it waited there too.
- With divergence detection off, the history section can show "loading…" from B's first snapshot or error until its 503 is read, and then goes, as when the tab is first opened.
- While B has no snapshot and no error, "Awaiting telemetry…" stays. That includes a first socket that opens within 5 s and then sends nothing: no HTTP read starts while it stays open (SI:149-159). An error before the socket opens, a close, or a constructor that throws starts the HTTP reads at once, unless they already run (SI:117, 193-202, 219-222). A handshake that hangs starts them after 5 s (SI:142-147). They go on every 2 s until a socket opens. That stops the later ones, but a read already sent still counts: its answer or its failure can come after the socket's first snapshot.
- A history read that fails with anything but a 503 still says nothing. Section 9 has the row.

### Rejected

- **Emptying the four states at the start of each effect run.** Two effects to change, and one render with the earlier values comes first.
- **Keeping each answer with its crew member, as the tool access does.** More code in two components, for the same result.
- **The same key on the Work tab (AP:889), to close F507.** That tab holds more than its error text. The key would also drop the line under a card that says the vessel did not confirm a change (WT:88, 300-304), which today is still there when he comes back to that crew member with the tab still open. It would lose a failure that comes after the change, close the sections he opened (WT:81-83), and read the templates at each change (WT:146-149). Section 9 amends F507.

## 3. The change

The SEARCH occurs once.

**AP-1.**

```
<<<<<<< SEARCH
        {effectiveTab === 'self_image' && isCrew && (
          <SelfImageTab agentId={agentId} isActive={effectiveTab === 'self_image'} />
        )}
=======
        {/* BF-1220 (#2034): the tab and its divergence history do not check whose answer they hold. The key gives each
            crew member a new tab, so the earlier one's values, history and error line go with him. */}
        {effectiveTab === 'self_image' && isCrew && (
          <SelfImageTab key={agentId} agentId={agentId} isActive={effectiveTab === 'self_image'} />
        )}
>>>>>>> REPLACE
```

## 4. Tests

The cases mount `AgentProfilePanel`, because the key is there. A case that mounts `SelfImageTab` alone and changes its `agentId` would fail on the candidate too.

**TN.** A new file, `ui/src/components/profile/__tests__/AgentProfilePanel.selfImage.bf1220.test.tsx`. The whole file:

```tsx
/* BF-1220 (#2034): the Self-image tab shows the crew member on screen, not the one before him.
 *
 * Real: AgentProfilePanel, SelfImageTab with its divergence history, useStore and useLessonsStore.
 * Module doubles (8 `vi.mock`s, each renders nothing): the chat tab, the artifact drawer, the avatar popout, and the
 * Work, Info, Service, Health and Memory tabs.
 * Global doubles:
 * - `fetch` answers the panel's own reads at once (the avatars flag, the lesson status, the profiles) and does not list
 *   them. It lists each telemetry and history read in `calls` and holds it until the case or the afterEach settles it.
 *   It lists and rejects any other request.
 * - `WebSocket`, in the cases that open the tab with 'socket': it lists each socket in `calls` and delivers only what the
 *   case gives it. The other cases have no WebSocket (`src/test/setup.ts`), so the tab uses its HTTP fallback at once.
 * - fake timers: the tab's polls (2 s and 5 s) run only when a case moves the clock.
 */
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { Agent, AgentProfileData } from '../../../store/types';
import { resetLessonsStoreForTests } from '../../../store/useLessonsStore';
import { useStore } from '../../../store/useStore';
import { AgentProfilePanel } from '../AgentProfilePanel';

vi.mock('../ProfileChatTab', () => ({ ProfileChatTab: () => null }));
vi.mock('../../artifacts/ArtifactDrawer', () => ({ ArtifactDrawer: () => null }));
vi.mock('../CrewAvatarPopout', () => ({ CrewAvatarPopout: () => null }));
vi.mock('../ProfileWorkTab', () => ({ ProfileWorkTab: () => null }));
vi.mock('../ProfileInfoTab', () => ({ ProfileInfoTab: () => null }));
vi.mock('../ProfileServiceTab', () => ({ ProfileServiceTab: () => null }));
vi.mock('../ProfileHealthTab', () => ({ ProfileHealthTab: () => null }));
vi.mock('../ProfileMemoryTab', () => ({ ProfileMemoryTab: () => null }));

type Id = 'kirk' | 'spock';

const TREND: Record<Id, number> = { kirk: 0.12, spock: -0.05 };
const EMOTION: Record<Id, string> = { kirk: 'warm', spock: 'concerned' };

// What the tab shows for each of them.
const LOADING = 'Awaiting telemetry…';
const HISTORY_LOADING = 'loading…';
const FAILED = 'telemetry error: Error: HTTP 500';
const SIGNAL: Record<Id, string> = { kirk: 'trust_delta: +0.12', spock: 'trust_delta: -0.05' };
const noteOf = (id: Id): string => `Reply intended as \`${EMOTION[id]}\`: the rule check named \`intent_${EMOTION[id]}\` `
  + '(rule match 1.00, signed divergence +0.00).';
const entryOf = (id: Id): string => `22:13:20 ${noteOf(id)}`;

const telemetry = (id: Id): string => `/api/agent/${id}/avatar-telemetry`;
const history = (id: Id): string => `/api/agent/${id}/avatar-telemetry/divergence-history?limit=20`;
const stream = (id: Id): string => `socket /api/agent/${id}/avatar-telemetry-stream`;
const TAB_READ = /^\/api\/agent\/(kirk|spock)\/avatar-telemetry(\/divergence-history\?limit=20)?$/;
const PROFILE_READ = /^\/api\/agent\/(kirk|spock)\/profile$/;

const agentOf = (id: Id): Agent => ({
  id, agentType: 'scout', callsign: id, displayName: 'Scout', pool: 'ops', state: 'active',
  confidence: 0.8, trust: 0.7, tier: 'domain', isCrew: true, position: [0, 0, 0],
});

const profileOf = (id: Id): AgentProfileData => ({
  id, agentType: 'scout', callsign: id, displayName: 'Scout', rank: 'ensign', agencyLevel: 'reactive',
  department: 'ops', state: 'active', tier: 'domain', pool: 'ops', isCrew: true, trust: 0.7, confidence: 0.8,
  trustHistory: [], personality: {}, specialization: [], hebbianConnections: [],
  memoryCount: 0, uptime: 0, proactiveCooldown: null,
});

const snapshotOf = (id: Id) => ({
  agent_id: id,
  expression_resting: 'neutral',
  current_signals: { trust_delta: TREND[id], load: 0, working_state: 'idle', tier3_alert: false },
  mouth_active: false,
  applied_modulation: null,
  dsl_summary: null,
  last_observed_at: 1700000000,
  degraded_reasons: [],
  sampling_rate_ms: 250,
  sampling_tier: 'high',
});

const historyOf = (id: Id) => ({
  agent_id: id,
  history: [{
    timestamp: 1700000000,
    result: {
      intent_emotion: EMOTION[id], applied_fired_rules: [`intent_${EMOTION[id]}`], match_score: 1,
      signed_divergence: 0, magnitude: 0, corrected: false, delivery: null,
    },
    note: noteOf(id),
  }],
  aggregate: { window_size: 1, total: 1, diverged: 0, percentage: 0 },
});

const reply = (body: unknown, status = 200): Response =>
  ({ ok: status === 200, status, json: async () => body }) as Response;

let calls: string[];
let held: Array<{ url: string; resolve: (response: Response) => void; reject: (reason: Error) => void }>;
let sockets: FakeSocket[];

class FakeSocket {
  path: string;
  closed = false;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;

  constructor(url: string) {
    this.path = `socket ${new URL(url).pathname}`;
    calls.push(this.path);
    sockets.push(this);
  }

  close(): void {
    this.closed = true;
  }
}

const flush = (): Promise<void> => act(async () => {
  for (let turn = 0; turn < 12; turn += 1) await Promise.resolve();
});

/** Settles every held read of `url` with an answer. */
async function answer(url: string, body: unknown, status = 200): Promise<void> {
  for (const read of held) if (read.url === url) read.resolve(reply(body, status));
  await flush();
}

/** Settles every held read of `url` with no answer. */
async function drop(url: string): Promise<void> {
  for (const read of held) if (read.url === url) read.reject(new TypeError('Failed to fetch'));
  await flush();
}

function socketOf(id: Id): FakeSocket {
  const socket = sockets.find((candidate) => candidate.path === stream(id));
  if (!socket) throw new Error(`premise: no socket was opened for ${id}`);
  return socket;
}

/** Opens a crew member's socket and delivers a full first snapshot, as when the vessel's first send succeeds. */
async function connect(id: Id): Promise<void> {
  const socket = socketOf(id);
  await act(async () => {
    socket.onopen?.();
    socket.onmessage?.({ data: JSON.stringify({ type: 'snapshot', ...snapshotOf(id) }) });
  });
  await flush();
}

/** What the tab shows of its loading line, its error line, its trust signal and its divergence history. */
const shown = (): string[] => [
  'self-image-loading', 'self-image-error', 'signal-trust-delta', 'divergence-loading', 'divergence-history-entry',
].flatMap((id) => screen.queryAllByTestId(id).map((element) => element.textContent ?? ''));

/** Shows a crew member in the panel with the store's action that the roster, an orb and the palette reach. */
async function show(id: Id): Promise<void> {
  act(() => { useStore.getState().openAgentProfile(id); });
  await flush();
}

/** Opens the panel for kirk on its Self-image tab, with his first snapshot still on its way. */
async function open(transport: 'socket' | 'http'): Promise<void> {
  if (transport === 'socket') vi.stubGlobal('WebSocket', FakeSocket);
  render(<AgentProfilePanel />);
  await flush();
  fireEvent.click(screen.getByRole('button', { name: 'Self-image' }));
  await flush();
  expect(shown(), 'premise: kirk has no snapshot yet').toEqual([LOADING]);
  expect(calls, 'premise: one request for kirk').toEqual([transport === 'socket' ? stream('kirk') : telemetry('kirk')]);
}

beforeEach(() => {
  vi.useFakeTimers();
  localStorage.clear();
  resetLessonsStoreForTests();
  calls = [];
  held = [];
  sockets = [];
  vi.stubGlobal('fetch', async (input: unknown): Promise<Response> => {
    const url = String(input);
    if (url === '/api/config/avatars-enabled') return reply({ enabled: false });
    if (url === '/api/lessons/status') return reply({}, 404);
    const profile = PROFILE_READ.exec(url);
    if (profile) return reply(profileOf(profile[1] as Id));
    calls.push(url);
    if (!TAB_READ.test(url)) throw new Error('Not expected');
    return new Promise<Response>((resolve, reject) => { held.push({ url, resolve, reject }); });
  });
  useStore.setState({
    agents: new Map([['kirk', agentOf('kirk')], ['spock', agentOf('spock')]]),
    activeProfileAgent: 'kirk',
    activeProfileThreadId: null,
    notificationNavigation: null,
    chatThreads: new Map(),
    threadIdByAgent: new Map(),
    agentConversations: new Map(),
  });
});

// The panel goes first, so that a read settled here starts nothing new. Also when an assertion threw.
afterEach(async () => {
  cleanup();
  for (const read of held) read.resolve(reply({}, 404));
  await flush();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  resetLessonsStoreForTests();
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
});

describe('the Self-image tab belongs to the crew member on screen (BF-1220)', () => {
  it('S-1 until the new crew member has a snapshot the tab says that it waits, and then his own values come', async () => {
    await open('socket');
    await connect('kirk');
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown(), "premise: kirk's values and history are on screen").toEqual([SIGNAL.kirk, entryOf('kirk')]);
    const body = screen.getByTestId('self-image-tab').parentElement;

    await show('spock');
    expect(shown()).toEqual([LOADING]);
    expect(body?.isConnected, "the panel's body was not rebuilt").toBe(true);
    expect(socketOf('kirk').closed, "kirk's socket is closed").toBe(true);

    await connect('spock');
    expect(shown()).toEqual([SIGNAL.spock, HISTORY_LOADING]);
    await answer(history('spock'), historyOf('spock'));
    expect(shown()).toEqual([SIGNAL.spock, entryOf('spock')]);
    expect(calls).toEqual([stream('kirk'), history('kirk'), stream('spock'), history('spock')]);
  });

  it.each<[string, boolean]>([
    ['answer', false],
    ['fail', true],
  ])('S-2 the reads of the earlier crew member %s late: they change nothing', async (_label, fails) => {
    await open('http');
    await answer(telemetry('kirk'), snapshotOf('kirk'));
    await act(async () => { await vi.advanceTimersByTimeAsync(2000); });
    expect(calls, "premise: kirk's history and his second telemetry read run")
      .toEqual([telemetry('kirk'), history('kirk'), telemetry('kirk')]);
    await show('spock');
    await answer(telemetry('spock'), snapshotOf('spock'));
    expect(shown(), "premise: spock's values are on screen").toEqual([SIGNAL.spock, HISTORY_LOADING]);

    if (fails) {
      await drop(telemetry('kirk'));
      await drop(history('kirk'));
    } else {
      await answer(telemetry('kirk'), snapshotOf('kirk'));
      await answer(history('kirk'), historyOf('kirk'));
    }
    expect(shown()).toEqual([SIGNAL.spock, HISTORY_LOADING]);

    await answer(history('spock'), historyOf('spock'));
    expect(shown()).toEqual([SIGNAL.spock, entryOf('spock')]);
    // Sorted: the order of spock's two reads is not what this case is about.
    expect([...calls].sort()).toEqual([
      telemetry('kirk'), history('kirk'), telemetry('kirk'), telemetry('spock'), history('spock'),
    ].sort());
  });

  it('S-3 when the read for the new crew member fails, the earlier values do not stand under his error', async () => {
    await open('http');
    await answer(telemetry('kirk'), snapshotOf('kirk'));
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown(), "premise: kirk's values and history are on screen").toEqual([SIGNAL.kirk, entryOf('kirk')]);

    await show('spock');
    await answer(telemetry('spock'), null, 500);
    expect(shown()).toEqual([FAILED, HISTORY_LOADING]);
    expect(calls).toEqual([telemetry('kirk'), history('kirk'), telemetry('spock'), history('spock')]);
  });

  it('S-4 the error of one crew member does not stay for the next', async () => {
    await open('http');
    await answer(telemetry('kirk'), null, 500);
    expect(shown(), "premise: kirk's error is on screen").toEqual([FAILED, HISTORY_LOADING]);

    await show('spock');
    expect(shown()).toEqual([LOADING]);
    await answer(telemetry('spock'), snapshotOf('spock'));
    expect(shown()).toEqual([SIGNAL.spock, HISTORY_LOADING]);
    expect(calls).toEqual([telemetry('kirk'), history('kirk'), telemetry('spock'), history('spock')]);
  });

  it('S-5 the same crew member again, and a panel that draws again, keep the values and read nothing', async () => {
    await open('socket');
    await connect('kirk');
    await answer(history('kirk'), historyOf('kirk'));
    expect(shown(), "premise: kirk's values and history are on screen").toEqual([SIGNAL.kirk, entryOf('kirk')]);

    await show('kirk');
    // A new map of the crew, as an event of the vessel gives the store: the panel draws again.
    act(() => { useStore.setState({ agents: new Map(useStore.getState().agents) }); });
    await flush();
    expect(shown()).toEqual([SIGNAL.kirk, entryOf('kirk')]);
    expect(calls).toEqual([stream('kirk'), history('kirk')]);
  });
});
```

| Case | On the base: the first failing assertion |
|---|---|
| S-1 | `toEqual([LOADING])` after the change: it receives kirk's signal and entry |
| S-3 | `toEqual([FAILED, HISTORY_LOADING])`: it receives the error line, kirk's signal and kirk's entry |
| S-4 | `toEqual([LOADING])` after the change: it receives kirk's error line and "loading…" |
| S-2 [answer], [fail], S-5 | none: they pass, and guard today's behaviour |

- **Held reads.** The `afterEach` removes the panel and then settles what is left, on every path. Settling a read twice does nothing.
- **Timers.** The tab's own: the socket's 5 s wait, the 2 s and 5 s polls, and the reconnect wait. The panel's own reads start request deadlines and are answered at once. All are fake, and only S-2 moves the clock, by 2 s.
- **Not tested:** an error frame of the socket, a 503 on a history read before or after the change, a history read that fails another way for the new crew member, and the return to an earlier crew member. They rest on the same remount, by reading.

**What exists today.** `SelfImageTab` is on 56 lines in 23 files of `ui/src`:

| Files | Lines | Use |
|---|---|---|
| AP, SI, `useStore.ts` | 5 | production; the last is a comment |
| `test/setup.ts` | 2 | comments on the missing WebSocket |
| `SelfImageTab.test`, `.diffFrame`, `.divergenceHistory`, `avatarTelemetry.crewScope.f265` | 34 | mount the tab. None changes the crew member; one changes `isActive` |
| 15 files, each with one `vi.mock` of the tab | 15 | stubs |

Eleven more test files mount AP without that stub (`avatarFocus`, `avatarPlacement`, `designAvatar`, `groupSurface`, `threadKeyed`, `uploadVRM`, `visionToggle`, `size`, `layoutCrossing`, `liveToolProgress.shells`, `ProfileChatTab.bf918`). By a search for the tab's label, only `AgentTelemetry.issue1370` selects it, and that file stubs it. `AgentProfilePanel.ad1074a` reads AP as text, and matches only the chat row and the drawer. None of these needs a change.

**No browser row.** The repair is React's own keyed remount, which jsdom runs with the same React. It adds no focus call and no element. At a change the tab closes its socket, if it has one, and tries one new socket, as on the base; whether that one opens and sends a snapshot is the vessel's part (section 1). A search for `self_image|Self-image|avatar-telemetry` over `ui/e2e` gives 3 lines in 3 files, all about the fleet stream. No spec opens this tab, so none has to be run for it.

## 5. Enumeration

**The class:** a tab of the crew panel that shows what it read for the crew member before. The mounts are AP:872-899.

| Tab | Verdict |
|---|---|
| Self-image (AP:895) | repaired here |
| Service | its instructions are BF-1214's; the other two sections check whose answer they hold |
| Work (AP:889) | F507, amended in section 9 |
| Profile, Memory, Lessons | keyed by the crew member |
| Health | draws the panel's own profile read |
| Chat | keeps its state across crew members by design; not read for this prompt |

## 6. Mutation table

4 rows, all in AP. Each `old` occurs once in the final file. Killers are by reading. A red from a transform error is not a kill. Report a survivor to the Architect and do not weaken a test.

| Row | File | `old` | `new` | Killed by |
|---|---|---|---|---|
| 1 | AP | `<SelfImageTab key={agentId} agentId` | `<SelfImageTab agentId` | S-1, S-3, S-4 |
| 2 | AP | `<SelfImageTab key={agentId}` | `<SelfImageTab key={effectiveTab}` | S-1, S-3, S-4 |
| 3 | AP | `<div style={{ flex: 1, minHeight: 0, overflow: 'hidden' }}>` | `<div key={agentId} style={{ flex: 1, minHeight: 0, overflow: 'hidden' }}>` | S-1 |
| 4 | AP | `<SelfImageTab key={agentId}` | `<SelfImageTab key={Math.random()}` | S-5 |

- **Row 1** is the base. **Row 2** is a key that does not change with the crew member.
- **Row 3** puts a key on the body of the panel, which would rebuild every tab. S-1 sees the old element go.
- **Row 4** can turn other cases red too, because the panel also draws again when its own reads answer.
- **Bounded.** Every row runs TN only. No row changes the dependencies of an effect or the identity of a function. In row 4 the key changes only when AP draws, and the tab writes nothing that AP reads, so none can loop.

The campaign runs once, on the reviewed tree. Its baseline is TN (6 runs). Record the base tree and the sha256 of AP and TN.

## 7. Milestones

One Builder delegation, about 4 tool calls; stop and report at 8. Apply blocks byte for byte. No `git stash`. Stage by path; never `git add -A`.

**Before M1,** the orchestrator:

1. **Re-anchors.** A hunk in AP or SI since the tree in the header goes to the Architect.
2. **Applies both blocks** in a scratch tree, records both sha256, and runs `npx tsc -b` and the tables below. A type message or a count that differs goes to the Architect before the Builder starts.
3. **Measures the base counts** of Run B and of the whole suite.

| Run | Files |
|---|---|
| A (1) | TN |
| B (4) | `AgentProfilePanel.ad1074a`, `AgentProfilePanel.threadKeyed`, `AgentTelemetry.issue1370`, `singleEntry.guard.ad1308` (the first and the last read the sources) |

Each run is guarded: one worker, the lane's memory cap and time limit. Count the `not wrapped in act` lines of each file of both runs, for B on the base and on the candidate. TN adds none, by reading. A rise in any file goes to the Architect. Silence nothing.

| Step | Do | Oracle |
|---|---|---|
| M1 | TN on the base; Run A | 6 run, 3 fail and 3 pass, each fail at the assertion of section 4, no hang |
| M2 | AP-1; Runs A and B | A 6 passed; B as on the base, 0 failed |
| Review, commit 1 | a fresh `Diff Reviewer` (`gpt-6.1-sol`, read-only); the orchestrator commits | |
| Host free | the orchestrator: `npx tsc -b`, the whole UI suite, the campaign | exit 0; section 12's counts; 4 rows killed |
| M3 | the documents, after merging `origin/main`; commit 2 | the ledger check exits 0 |

If a case is red or green against this table, stop and report the first failing assertion. Do not change an assertion to fit.

## 8. What does not change

- The file SI: its URLs, its poll intervals, its reconnects and its texts.
- What the vessel answers.
- The other tabs, the body of the panel, and the tab that is chosen.
- At a change of crew member: the close of the tab's socket, the try of a new one, and the telemetry reads.

The history reads do change. They start, and go on every 5 s, only once the new crew member has a snapshot or an error. While he has neither there are none, where the base could already read (the Limits).

## 9. Follow-ups (not here)

**Closed by this change,** after the merge: the row of the Self-image tab (to be filed after the merge of batch 16, and ticked by this change). Search terms, each with 0 lines in the dump of 20:28Z: `setSnap`, `Awaiting telemetry`, `PanelDivergenceHistory`, `self-image-tab`.

**Amendment of F507** (P4; the Work tab's ownership error stays when the crew member changes; the row stays open):
- The lines are now WT:86, 186, 199-201 and 329-334. An ownership read that fails after the change also puts its error under the new crew member.
- A key at AP:889 is not the cure. It would also drop the line of a change that the vessel did not confirm (WT:88, 300-304), and lose a failure that comes after the change.
- **A likely repair:** keep the text with the crew member it is for, and show it only for him.

**New rows for #2034:**

- **(P4, ordinary reach: the history read fails with anything but a 503; pre-existing; by reading; size: small.)** **The Self-image tab's divergence history says nothing when its read fails.** While the section stays mounted, such a failure leaves it as it is: "loading…", the last history, or hidden after an earlier 503 (SI:315-316, 328-331, 343-351). The comment there says that the telemetry error line covers it, but that line reports only the telemetry read and the socket's error frames (SI:110, 167).
  - **Owner:** the HXI lane.
  - **Searched in the dump:** `divergence-loading`, `Divergence history`, `silent degrade`: 0 each. `divergence-history`: 8 lines, about F265, F288 and the crew-scope check. One of them, the note to the main lane, describes this silence, and no row asks for a repair.
- **(P4, ordinary reach: the tab's content is taller than the room; pre-existing; by reading, not measured; size: small.)** **The Self-image tab does not scroll.** Its outer element has no `overflow` (SI:254), and the panel's body cuts off what does not fit (AP:871). The Work, Service, Profile, Health and Lessons tabs scroll themselves. The divergence history is last, so it goes first. The room opens at 420 by 580 (`ui/src/layout/presentationState.ts:33`), and he can make it larger.
  - **First step:** measure it in a browser with a full history.
  - **Owner:** the HXI lane.
  - **Searched in the dump:** `cannot scroll`, `cannot be scrolled`: 0 each. `does not scroll`: 1 line, about a test.

**Already a row, unchanged:** F288 (the tab polls a refused read without end). Nothing for the main lane.

## 10. Review brief

Verify these properties. Class each finding as ordinary reach or injected-only.

1. For every row of the table in section 2, under the premise stated above it, the tab shows what the row says, on the base and on the candidate.
2. A late answer, a late failure or a late frame for a crew member who is gone changes nothing on screen.
3. A change of crew member closes the tab's socket, if it has one, and tries one new socket. It rebuilds the tab only, not the body of the panel.
4. S-1, S-3 and S-4 fail on the base at the named assertion, and the other three runs pass there. No run leaves a read open, also when an assertion throws.
5. TN compiles under `strict`, and each `old` of section 6 occurs once in the final AP.
6. The fixtures have the shape of `AvatarTelemetrySnapshot.to_dict`, of the socket's snapshot frame and of the history route.
7. The comment, the Limits, the pull request's text and the documents say what the code does.

## 11. Tracking

- **Number:** BF-1220, claimed on #2173 (`8290360931`). The orchestrator enumerates again before the commit.
- **ASCII only:** the DECISIONS entry, the PROGRESS entry, the Build notes and the pull request's text hold no other character, apart from the em dashes of the two `## Era V` anchor lines below.
- **Build notes:** append to this prompt. Quote only figures that a retained record shows, each with its tree and scope.
- **DECISIONS.md** (M3), with the build's date in the place of `<date>`. The heading stays there once, so the block applies whether or not other entries are there:

```
<<<<<<< SEARCH
## Era V — Civilization (Phases 31-36)
=======
## Era V — Civilization (Phases 31-36)

### BF-1220 -- The Self-image tab does not show the previous crew member's telemetry (<date>, #2034)
- **The rule.** The Self-image tab, with its divergence history and its error line, belongs to the crew member on screen. When he changes, it starts again at the loading line. This closes the row of the Self-image tab on #2034, which is filed after the merge of batch 16.
- **How.** The tab is keyed by the crew member at its mount, as the Profile, Memory and Lessons tabs are. The Work tab is not keyed: it also holds the lines of changes that the vessel did not confirm, which must still be there when the Captain comes back to that crew member with the tab still open.
- **What it does not cover.** The loading line shows at each change of crew member, and his history is read only after his first snapshot or error. A divergence history read that fails with anything but a 503 still says nothing. The Work tab's ownership error still stays for the next crew member (F507).
>>>>>>> REPLACE
```

- **PROGRESS.md:** one top entry directly under `# ProbOS Progress`, in the form of the lane's entries there (Cause, Change, Tests, Reach, Remaining, Contract), with the measured numbers. That heading also stays there once.
  - Heading: `**BF-1220 (<date>), #2034 -- The Self-image tab does not show the previous crew member's telemetry.**`
  - It keeps the last bullet of the DECISIONS entry whole. Remaining: the two new rows and the amendment of section 9, each with its priority and its reach.
  - It names the row that the change closes, without an F number: `the row of the Self-image tab on #2034 (to be filed after the merge of batch 16, and ticked by this change)`. If the row is filed by then, write `filed` for `to be filed`.
- `scripts/gen_ad_ledger.py` without `--online`, then with `--check`, which must exit 0.
- The roadmap gets no row.

## 12. PR text and checks

- One pull request with its batch, one gate, anchored on #2034. Title, if it goes alone: `HXI: the Self-image tab does not show the previous crew member's telemetry`. The text holds no `AD-`, `BF-` or `#` number and no closing word, except its last line, `Refs #2034`. Before the merge, `scripts/nightly_status.py --check-merge`.
- Commit messages:
  1. `BF-1220: the Self-image tab does not show the previous crew member's telemetry (#2034)`
  2. `Add the Build notes, the PROGRESS entry and the DECISIONS entry of BF-1220 (#2034)`
- The body says:
  - The Captain rebuilds `ui/dist` (`cd ui; npm run build`, then Ctrl+Shift+R). No vessel restart.
  - With the Self-image tab on screen, choosing another crew member left the earlier one's values there until the new one's first snapshot, under the new one's error line if an error came before it. The earlier one's divergence history stayed until a read of the new one's succeeded, or answered 503, which hides the section.
  - Now the tab gives way to the loading line until the new crew member's own snapshot or error comes. His divergence history is read only after that.
  - What it does not do: a read of the divergence history that fails with anything but a 503 still says nothing, and the Work tab's ownership error still stays for the next crew member.
  - Tested in jsdom, not in a browser.
- `npx tsc -b` on the batch tree: this slot stays empty until it is measured.
- The whole UI suite with this change alone on the read tree, predicted: **633** files, **7,922** passed, 1 skipped (the measured base: 632 files, 7,916 passed, 1 skipped). On the batch tree, add 1 file and 6 passed to its own base, which the orchestrator measures again.

**The Captain's optional check:** choose a crew member's Self-image tab, then press another crew member in the roster. The tab shows the loading line, perhaps too briefly to see. When the new crew member's snapshot arrives, it shows his own values. If an error arrives first, from the read or from the socket, it shows the error line and no values until a snapshot arrives. While neither a snapshot nor an error has come, the loading line stays. The earlier crew member's values do not show in any of these.

## 13. Acceptance criteria

1. Every case of section 4 behaves as its table says, on the base and on the candidate.
2. All 4 mutation rows are killed.
3. `npx tsc -b` exits 0, the whole UI suite passes with the counts of section 12, and the broad gate is green on the pushed tree.
4. No file changes but those of sections 3, 4 and 11.
5. The ledger check exits 0.
6. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 14. Prior Art and Blind Spots

**Internal.** Adopted: the key by crew member (AP:890, 893, 898), and BF-1214's reading of a keyed remount. Not adopted: the identity check of the tool access (AD-1312 S1a), for its size. **External.** None searched: a keyed remount is React's own way to reset state.

**Blind spots that the row does not name:** the earlier crew member's error line stays too; the history read and its polls move behind the first snapshot or error; the tab does not scroll.

## 15. Verified Against Codebase (2027-01-01, tree `7a197de60`)

| Claim | Line |
|---|---|
| the tab's state, its effect, its guards, its cleanup | SI:82-83; 85-243; 104, 110, 162; 227-242 |
| the history's state, its effect, its guards, its silent catch | SI:304-305; 307-341; 316, 323; 328-331 |
| the loading line, the error line, the history inside the tab | SI:245-251, 264-268, 286 |
| the mount, the siblings' keys, the body of the panel | AP:894-896; 890, 893, 898; 871 |
| the chosen tab; the group, notification and crew rules; the unknown profile | AP:122, 470; 462-463, 127-133, 464-466; 429 |
| the two writers behind the ways to choose a crew member: a crew reference, and the room reference of a 1:1 conversation | `ui/src/navigation/destinations.ts:61, 65`; `ui/src/store/useStore.ts:2120-2127, 2131-2136` |
| no WebSocket in the tests unless a case stubs it | `ui/src/test/setup.ts:52` |
| the shapes of the snapshot, the frame, the history entry and its note | `src/probos/avatars/telemetry.py:398-415`; `telemetry_frames.py:401-410`; `divergence_detector.py:185-194, 212-241` |
| the Work tab's other state | WT:81-88, 146-149, 299-304 |
| `strict` is on, and the tests are type-checked | `ui/tsconfig.json:14, 21` |

### Absence Verified

| Claim | Search | Found |
|---|---|---|
| AP is the only production mount of the tab | `SelfImageTab` over `ui/src` | 56 lines in 23 files; the only mount outside tests is AP:895 |
| no browser spec opens the tab | `self_image`, `Self-image`, `avatar-telemetry` over `ui/e2e` | 3 lines, all about the fleet stream |
| only one test reads AP by name as text | `AgentProfilePanel.tsx?raw`, `import.meta.glob`, `readFileSync` over the tests | `AgentProfilePanel.ad1074a.test.tsx:5`; the glob is `singleEntry.guard.ad1308.test.ts:9`; both are in Run B |
| the number is not used | `BF-1220` over `prompts`, `ui/src`, `docs/development` and the two trackers; `git log --all --grep=BF-1220` | 0; 0 |
| the anchors of the two trackers occur once | `^## Era V ` in `DECISIONS.md`; `^# ProbOS Progress` in `PROGRESS.md` | line 11 only; line 1 only |

Not run for this prompt: any test, build, type check, block checker or browser.

## Build notes

Built on 2027-01-01 and 2027-01-02 (clock times below are UTC, written with `Z`; a time from 00:00Z to 08:00Z is of 2027-01-02, and any other time is of 2027-01-01), in the work tree `D:\ProbOS-worktrees\speech-hxi-f236` on the branch `fix/bf-1220-the-self-image-tab-does-not-show-the-previous-crew-members-telemetry-20270101`, cut from `2dde57967d8ae35a6a30fe2e7f42ecd10d3f14e3` (`2dde57967`: the merge of batch 15's pull request #2371 into `origin/main` at 18:49:02Z; its `ui` tree is `94ab162caa42830ff4288a648efa22d431a512b3`, the `ui` tree that this contract anchors on: its "Tree of every anchor" line says that it was read at `7a197de60f82c0379c8677339084c57bd2aa8887`, batch 15's gated head, whose `ui` tree is the same), and merged, with the batch's other two slices (BF-1218, BF-1219 and BF-1220 are its three), into the batch branch `fix/bf-1218-bf-1219-bf-1220-the-hxi-batch-17-20270101`, cut from `af9061e51ef53b6971c0b23a80ca1155dac4f9c7` (`origin/main` after batch 16's pull request #2374 merged on 2027-01-02 at 00:08:59Z; that merge changes 13 paths over `a175c1725`, none under `src/`, `tests/`, `scripts/`, `config/`, `.github/` or `desktop/`, and its `ui` tree is `43957eddb26603187062166d69c62d717779951c`, which differs from the slices' base `94ab162caa42` only by the 6 `ui/` paths of batch 16) by three merge commits (`62df721c6711` for BF-1218, `286603f9fb88` for BF-1219 and `9ebe6cf3e029` for BF-1220, in that order, made at 00:47:00Z to 00:47:02Z; the batch's `ui` tree is `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`, which differs from `43957eddb266` only by the 11 `ui/` paths of the three items; no merge conflict arose). The draft pull request #2377 (opened at 00:47:37Z) ran its CI on the head of the three merges, `9ebe6cf3e029`, before the documents. One change for #2034: **BF-1220**: The Self-image tab does not show the previous crew member's telemetry. It closes the row of the Self-image tab, F519 on #2034: the contract, committed at 23:21:12Z, says of that row "to be filed after the merge of batch 16, and ticked by this change", and the row was filed afterwards, in comment `8294761149` (00:32:46Z), which is batch 16's filing comment (it files F519 to F522 and amends F503 and F491); this change ticks it after its own merge. UI and documents only; no new AD number, no vessel change. The numbers BF-1218 to BF-1223 were claimed for the HXI lane on #2173 (`8290360931`), BF-1220 among them. The orchestrator enumerated the BF numbers again on 2027-01-02 at 00:48Z, before the documents (`enum_bf_numbers.py <tree> --floor 1200`; the record is `bf-enum-b17-0048z.txt` in the lane's files, and `bf-enum-b17-0048z-commits.txt` and `bf-enum-b17-0048z-notes.txt` list the commits and the notes of #2173 that name the numbers BF-1218 to BF-1223): the git subjects of all refs and the prompt files of every work tree name BF-1218, BF-1219 and BF-1220 only for this batch's own changes (ten commits by their subjects: for BF-1218 the contract commit, the code commit and the merge commit; for BF-1219 the contract commit, one revision of its contract, the code commit and the merge commit; for BF-1220 the contract commit, the code commit and the merge commit; and the three contracts), and the highest number in each of these two sources is BF-1220; no issue title names a number above BF-1158 and no row of the roadmap's Bug Tracker one above BF-927; and five notes of #2173 name these numbers (two of this lane, its claim `8290360931` and its END note `8294282001`, and three of the main lane: its START notes `8291025461` and `8294986937` and its MERGED note `8292615567`, which name them as this lane's), none giving one to another work item (the range BF-1218 to BF-1223 was claimed for the lane in `8290360931`; the highest number named on #2173 is BF-1224, in the main lane's note `8291025461`, which keeps BF-1203, BF-1210, BF-1217 and BF-1224 and higher for itself and names BF-1218 to BF-1223 as this lane's). Counts are the contract's sections 0, 4, 6 and 7 and the orchestrator's records.

### What was built

Short names, as in the contract's section 0: **AP** `ui/src/components/profile/AgentProfilePanel.tsx` (the file that changes) and **TN** `ui/src/components/profile/__tests__/AgentProfilePanel.selfImage.bf1220.test.tsx` (the new test file) and, read only, **SI** `ui/src/components/profile/SelfImageTab.tsx` and **WT** `ui/src/components/profile/ProfileWorkTab.tsx`; a reference such as SI:245 is a line of that file, and the lines of AP are the base's unless the text says "on the candidate" (the change adds a two-line comment above the mount, so the lines below it move down by 2).

- **The contract** `prompts/bf-1220-the-self-image-tab-does-not-show-the-previous-crew-members-telemetry.md` (634 lines as committed; the LF copy of revision 3 in the lane's files is 45,247 bytes, sha256 `26678A16E80614EAFCCCB1D27102DF1AD3C553DDB1D7731AB3344B893005083A`, and the committed prompt has the same text): drafted by `claude-architect` (Opus 5.6) on 2027-01-01 and revised by the Architect and the orchestrator on 2027-01-01, in three rounds of the contract review and the round-three brake, as its provenance line counts them: three revisions, of 27, 10 and 4 hunks (the next three bullets). Round 1 read the draft after one mechanical edit by the orchestrator (the id line of the new test file now names its path, so that the lane's block checker reads the file; nothing else changed; 38,533 bytes, 626 lines). The contract depends on batch 16 for the tree only, with no behaviour: by its section 0, AP and SI are in none of batch 16's changes (BF-1214's `ProfileServiceTab.tsx` and its test, BF-1216's `useServiceStatus.ts` and `FullSystem.test.tsx`, and the files that BF-1215 names), and BF-1218 and BF-1219 of this batch name AP, as the chat tab's mount and as the file that this change edits, and change neither AP nor SI. The production block AP-1 and the cases of the new runs are as the Architect first wrote them, and so are the four mutation rows (section 6 reads the same in the draft and in the final contract); only comments changed in TN (two comment lines in revision 1, those of `connect` and of `show`, and the comment of `connect` once more in revision 2) and two bullets of the DECISIONS entry in revision 1 (the first gained the sentence that says which row it closes and that the row is filed after the merge of batch 16, the second gained "to that crew member with the tab still open"). The contract was committed before the code, and alone (its own SEARCH/REPLACE marker lines make `git diff --cached --check` refuse the prompt), as `2c4565463750da191685a2ef7096f6c1de7690b4` at 23:21:12Z (it adds the prompt only; its `ui` tree is the base's). The DECISIONS entry is the contract's own (its section 11, with the build's date in the place of `<date>`); the orchestrator pastes it with the build's date, in the documents commit and not in the slice commit. The roadmap gets no row.
- **Round 1 and revision 1.** Revision 1 (27 hunks, by the Architect: text, and two comment lines of TN; AP-1 and every assertion unchanged) followed round 1 (seven findings of the text, three P3 and four P4, each of ordinary reach and none a production regression, each verified by the Architect against the code): the socket's guarantees treated a connection attempt, a handshake and a first snapshot alike, though the vessel can refuse before the handshake, send an error frame and close, or fail to send the first snapshot, and the telemetry read can answer 401 or 403 (P3: they now name what the page tries and what the vessel refuses); the first-read table described one unstated sequence (P3: it now names its conditions); the claim that the counts of reads were unchanged was false for the divergence history, whose first read and 5 s polls start when its child mounts, after a snapshot or an error (P3: the counts are now stated for the telemetry logic and for the history's scheduling); the reach exclusions overstated the guards, because the tab is offered while a profile is still unknown and a notification selects Chat only when it matches (P4); the hidden-history follow-up left out a panel that an earlier 503 had hidden (P4); two enumerations were off, 8 lines of `divergence-history` in the dump and not 7, and the two sibling prompts name AP twice, as the chat tab's mount and as the file that this change edits (P4); and the tracker text dropped the filing qualification of the row (P4).
- **Round 2 and revision 2.** Revision 2 (10 hunks, by the Architect: text, and one more comment line of TN) followed round 2 (a delta review of revision 1 by the same reviewer: four findings of the text, two P3 and two P4, each of ordinary reach and none a production regression; NOT READY): a first HTTP request can fail after the socket has supplied a snapshot, and then the error stands over the new crew member's own values on both versions, so the claim of "no values" needed the condition "before he has received a snapshot", and a history 503 hides the section where the text said that the section stays as it is (N1, P3); the optional check left out a socket error frame (N2, P3); the history claims for a pending snapshot left out the hiding, because with the earlier crew member's history shown and the new one's history answering 503 the base shows the earlier values with no history section (N3, P4); and the test comment "as the vessel does when its gates pass" promised a first snapshot where the vessel only tries to send one (N4, P4). The Architect differed from the orchestrator's request on one point of N3: the history kept under a 503 does not show again, because a later success stores the new answer and clears the hidden state together (SI:323-326), so the new crew member's history shows and the earlier one's never comes back. In its own pass over the class "a guarantee that holds only under a channel, an order or a status that the text does not name" it repaired further sentences, which round 3 checked as new claims and found true.
- **Round 3, the round-three brake and revision 3.** Revision 3 (4 hunks, text only, by the Architect under the round-three brake) followed round 3 (a delta review of revision 2 by the same reviewer, about 23:03Z to 23:17Z: NOT READY with one finding, R3-1, P4, of the text, of ordinary reach, with no production regression and no size finding; it found N1 to N4 resolved): the first row of the table of states said that, while the earlier crew member's first snapshot is on its way and no error has come, the tab shows "Awaiting telemetry..." on the base and now; but the base keeps its snapshot across crew members (the tab is unkeyed), so when the earlier one's first visit had ended before he had a snapshot and the later one then received one, a return to the earlier one with his first snapshot pending and no error shows the later one's retained values on the base. The lane's rule forbids a fourth round on the orchestrator's own authority, so the orchestrator asked the Architect for one decision (continue, rescope, split or redesign), with a design line. The Architect answered `Design: holds` (the one production line and every TN assertion are unchanged since revision 0, and the missing conditions all describe what the base's unkeyed instance keeps, which the key removes) and chose **rescope**: R3-1 is repaired in the text, together with two sentences of its class that it found while repairing it, in 4 hunks: the status line; the table's first row (R3-1); the table's error-line row (the values that stand under the earlier crew member's error line, which on the base can be those of a crew member before him when he never had a snapshot); and the history Limit (the condition on which the base's history is already mounted: a snapshot or an error had come since the tab was mounted, for him or for a crew member before him). It did not take the premise that the orchestrator proposed ("the tab has just mounted for A"): the true condition is what the tab has received since it was mounted, for any crew member. It simulated the rest of the table against SI and reduced nothing. No oracle file changed: AP, TN and the DECISIONS entry stay byte-identical. There was no fourth round, and the repaired sentences were not reviewed again, because they are prose with no code, test, tracker or pull request consequence and the code review of the built candidate reads the same sentences (the contract's section 10, properties 1 and 7): its brief named them as properties to verify. The contract's status line reads "revision 3, after round 3 of the contract review and its round-three brake (rescope): final". The round-3 report was not saved as a file: the record of it is the orchestrator's account in the brake's request (`architect-brake-r3.req.md`), and the Architect's answer is `architect-brake-r3.out.txt` (about 23:18Z to 23:19Z).
- **BF-1220: The Self-image tab does not show the previous crew member's telemetry.** `SelfImageTab` (SI) keeps its last snapshot and its error line in state without the crew member they are for (SI:82-83), and its divergence history does the same with its last answer and its hidden state (SI:304-305); their effects run again for a new crew member but do not empty these first (SI:85-243, 307-341), and AP mounted the tab with no key (AP:895 on the base), so all of it lived on when the crew member changed while the tab was open. By reading, on the base: the earlier crew member's signals, voice modulation and avatar summary stayed under the new name until the new one's first snapshot; if an error of the new one came before his first snapshot, from the read or from the socket, they stayed under that error line; the earlier one's history stayed until a read of the new one's history succeeded or answered 503 (a success shows the new one's, and a 503 hides the section until a later read succeeds and shows the new one's: SI:315-326, 343), and any other failed history read left on screen what was there, without a word (SI:328-331); and the earlier one's error line stayed until the new one's first snapshot, or until an error of the new one replaced it. Now AP mounts the tab with `key={agentId}` (AP-1: AP:897 on the candidate, with a two-line comment above the mount at AP:894-895), the key that the Profile, Memory and Lessons tabs already have in AP (AP:890, 893 and 898 on the base): a change of crew member removes the old tab and mounts a new one, which starts at "Awaiting telemetry..." and reads for its own crew member, and the divergence history, a child of the tab, is new too. A late answer, a late failure or a late frame for a crew member who is gone changes nothing on screen, because each effect run has its own `cancelled` flag, set by its cleanup, which guards both reads and the socket's frames (SI:104, 110, 162, 316, 323) and works on a removal as on a change. The remount closes the tab's socket, if it has one, and tries a new one, as on the base, because the effect depends on `agentId` (SI:237-243); it rebuilds the tab only, not the body of the panel (S-1 asserts it); and only the scroll position of the history's own list is lost, and that list was another crew member's. The contract's table of states (its section 2) has 10 rows, each for the crew member before (A) and the one on screen (B), under the premise that the row states (what the tab has received since it was mounted, and through which channel, in which order and with which status: the conditions that rounds 1 to 3 added): rows 2 to 7 and row 10 differ between the base and the candidate (where the base shows A's values, A's history, A's error line, a history that stays hidden after a 503, or B's retained values on a return to A, the candidate shows "Awaiting telemetry...", B's error line alone, or the history's "loading..."), and rows 1, 8 and 9 are the same on both (a first mount with nothing received, a late read or frame for A, and A chosen again while A is on screen); the code review hand-simulated all ten rows and held them by reading.
- **Reach.** Ordinary, by reading, not measured in a browser. The earlier telemetry stays briefly when the new crew member's first snapshot and his history both come at once; the values stay longer when his snapshot is slow, when his socket opens and sends nothing, or when his telemetry reads fail before it, and the history stays longer when its reads are slow, or fail with anything but a 503. AP is the only production mount of the tab, and `ui/src/App.tsx` the only mount of AP, so this is the full HXI and not Compact or Mobile. The tab is offered for a crew member, and also while the profile is still unknown (AP:429, 464-466): for an agent who is not crew it stays until his profile says so. The chosen tab stays chosen when the crew member changes (AP:122, 470), except after a notification that matches, and these change the crew member under an open Self-image tab: a press on another row of the crew roster (`ui/src/components/CrewRosterPanel.tsx:249`), on another orb (`ui/src/components/CognitiveCanvas.tsx:47`; `ui/src/canvas/agents.tsx:436`), a crew command of the command palette (`ui/src/components/bridge/paletteCommands.ts:59`), a new chat with one crew member (`ui/src/components/chats/NewChatModal.tsx:67`), an ordinary 1:1 conversation opened from the chats list or from a work item (`ui/src/components/chats/ChatsPanel.tsx:384`; `ui/src/components/work/WorkBoard.tsx:927`), and a crew link, or the link of a 1:1 conversation, typed into the address bar (`ui/src/navigation/roomUrl.ts`). A group room shows only Chat (AP:462-463), so it does not show the fault; a notification that matches the room on screen in its live generation, its thread and its host selects Chat just after the room opens (AP:127-133), and one that does not match leaves the chosen tab as it is.
- **The vessel's side,** by reading (`src/probos/routers/agents.py`): the socket `/{id}/avatar-telemetry-stream` (`:2112`) refuses before the handshake when the crew-scope check fails (`:2131-2132`), when avatars or telemetry are off, or for an unknown id (`:2137-2149`); after the handshake it can send an error frame and close, when a telemetry service is missing or there are too many connections (`:2162-2176`); when these gates pass it tries to send a full snapshot first (`:2197-2212`), and a failure of that is only logged (`:2233-2237`); then come snapshots and diffs. `GET /{id}/avatar-telemetry` (`:2022-2048`) answers 200 with the snapshot, 401 or 403 when the crew-scope check fails (`:2026`; `auth.py:52-72`), 503 when avatars or telemetry are off, and 404 for an unknown id; `GET /{id}/avatar-telemetry/divergence-history` (`:2610-2669`) answers 200 with `agent_id`, `history` and `aggregate`, 503 when avatars, telemetry or divergence detection are off, and 404 for an unknown id. Every 503 of these two reads comes from a setting of the whole vessel, not of one crew member, and all three settings are on as shipped (`config/system.yaml:1565, 1616, 1625`: a reading of the shipped file, not of the settings of a live vessel).
- **Limits,** as the contract states them: the loading line shows at each change of crew member while the tab is open, also when he goes back to one he saw before; the new crew member's history is read only once he has a snapshot or an error, as when the tab is first opened, and its 5 s polls start then, while on the base the first read came at once when the history was already mounted, that is when a snapshot or an error had come since the tab was mounted, for the earlier crew member or for one before him (SI:245-251, 334-335), and otherwise waited there too; with divergence detection off, the history section can show "loading..." from his first snapshot or error until its 503 is read, and then goes, as when the tab is first opened; while he has no snapshot and no error "Awaiting telemetry..." stays, a first socket that opens within 5 s and then sends nothing included (no HTTP read starts while it stays open: SI:149-159), whereas an error before the socket opens, a close, or a constructor that throws starts the HTTP reads at once, unless they already run (SI:117, 193-202, 219-222), and a handshake that hangs starts them after 5 s (SI:142-147); the HTTP reads go on every 2 s until a socket opens, which stops the later ones, but a read already sent still counts: its answer or its failure can come after the socket's first snapshot; and a history read that fails with anything but a 503 still says nothing (the first new row of the follow-ups below).
- **Rejected,** as the contract says: emptying the four states at the start of each effect run (two effects to change, and one render with the earlier values comes first); keeping each answer with its crew member, as the tool access does (more code in two components, for the same result); and the same key on the Work tab (AP:889), to close F507: that tab holds more than its error text, so the key would also drop the line under a card that says the vessel did not confirm a change (WT:88, 300-304), which today is still there when he comes back to that crew member with the tab still open, would lose a failure that comes after the change, would close the sections he opened (WT:81-83) and would read the templates at each change (WT:146-149); the contract's section 9 amends F507 instead.
- **The class and the prior art.** The contract's class enumeration (its section 5: the tabs of the crew panel that show what they read for the crew member before, AP:872-899) repairs the Self-image tab here; gives the Service tab the verdict that its instructions are BF-1214's and that its other two sections check whose answer they hold; gives the Work tab (AP:889, no key) the verdict F507, amended in its section 9; finds the Profile, Memory and Lessons tabs keyed by the crew member; finds that the Health tab draws the panel's own profile read; and leaves Chat, which keeps its state across crew members by design, unread for this prompt. Its section 14 adopts the key by crew member (AP:890, 893, 898) and BF-1214's reading of a keyed remount, does not adopt the identity check of the tool access (AD-1312 S1a), for its size, and searched no external source (a keyed remount is React's own way to reset state); it names three blind spots that the row does not: the earlier crew member's error line stays too (this change removes it as well), the history read and its polls move behind the first snapshot or error (stated above), and the tab does not scroll (a new row below).
- **The files.** Production (1): AP (1,031 to 1,033 lines, +3 and -1: AP-1, one edit: `key={agentId}` on the Self-image tab's mount, which is AP:897 on the candidate and AP:895 on the base, and a two-line comment above the mount at AP:894-895). Tests: 1 new file, TN (296 lines, +296; no existing case changes): the describe "the Self-image tab belongs to the crew member on screen (BF-1220)" of 6 runs, S-1 to S-5 (four cases and one table of two, S-2), in which the crew members kirk and spock are told apart by their trust signal (`trust_delta: +0.12` and `trust_delta: -0.05`) and by the emotion in their divergence note (`warm` and `concerned`). TN mounts the real `AgentProfilePanel` (with the real `SelfImageTab` and its divergence history, `useStore` and `useLessonsStore`), because the key is there: a case that mounts `SelfImageTab` alone and changes its `agentId` would fail on the candidate too. Its doubles are 8 `vi.mock`s that render nothing (the chat tab, the artifact drawer, the avatar popout, and the Work, Info, Service, Health and Memory tabs); a global `fetch` that answers the panel's own reads at once (the avatars flag, the lesson status, the profiles), lists each telemetry and history read in `calls` and holds it until the case or the `afterEach` settles it, and lists and rejects any other request; a `WebSocket` (`FakeSocket`) in the cases that open the tab with 'socket' (S-1 and S-5), which lists each socket in `calls` and delivers only what the case gives it (the other cases have no WebSocket, as in `ui/src/test/setup.ts`, so the tab uses its HTTP fallback at once); and fake timers, which only S-2 moves, by 2 s. Each case states its premise first. S-1: with kirk's values and history on screen, the change to spock shows the loading line, leaves the body of the panel connected and closes kirk's socket; spock's snapshot then shows his values with the history's "loading...", and the answer of his history shows his own entry; the requests are kirk's socket and history read, then spock's. S-2 (answer, fail): kirk's reads, answered or failed after the change, change nothing on screen. S-3: when spock's first telemetry read fails, the error line and the history's "loading..." stand and none of kirk's values. S-4: kirk's error line does not stay for spock: the loading line, then his own values. S-5: choosing kirk again, and a panel that draws again (a new map of the crew in the store), keep his values and read nothing. The `afterEach` removes the panel first and then settles every held read, so a read settled there starts nothing new, also when an assertion threw. TN does not test an error frame of the socket, a 503 on a history read before or after the change, a history read that fails another way for the new crew member, or the return to an earlier crew member: they rest on the same remount, by reading. Two paths in all, 299 insertions and 1 deletion (the slice commit `49ad044e919a5399fa8505467e363cac1f089d7a` at 2027-01-02 00:24:51Z, tree `0ad6c182ee92b17af25a521080cc17a3139b7f76`, whose `ui` tree is `393d339664a81986a246a6cb1fa53e2a34ed3a39`).
- **The files equal the oracle's files by sha256** (the files that the contract's blocks emit). The Builder was a `general-purpose` agent on `claude-sonnet-5.5`, passed explicitly, with no test, type check or build in its brief (its brief is `builder-apply-brief.md` in the lane's files): in one delegation it applied TN (M1) and then AP-1 (M2) by hash. The orchestrator compared the hashes of both files with the oracle's `final` itself (status, digest, line endings and `git diff --cached --check`) and staged by path, and the pre-commit check (`precommit_check_b12.py`, RESULT OK: the staged files equal the oracle's `final`) compared them again: AP `615E3A7DC1B9ACC4995AE203E3C189723F559A257B6B3C0F57ED0FE02E65D8B8` (the base's is `8F2C0A11A7D6963145BA99BA3E07438C722C0D29C131D823A35590980FDC390A`) and TN `4C8F79AE38C1A451D6BE847CCE8634B15906D214DD9C6A105AE15152C9B521D5` (a new file), both with CRLF line endings (`oracle-final\hashes.json` in the lane's files). AP's `final` is the same in the oracles of the draft (revision 0) and of revisions 1, 2 and 3, because the production block did not change; TN's is the same in revisions 2 and 3, and the draft's was `0F6191F666FC09E9219334CE8F99A80A926D82DC0D42D882AA09C9D0608C793A` and revision 1's `C3AA0024CA97632A287B1A183596B563F113C4E0EAD4F6D467A3E155422B8E03` (comment lines of TN changed in revisions 1 and 2). The block checker reads the contract against the base's `ui` tree (`94ab162caa42830ff4288a648efa22d431a512b3`), not against the branch's own tree, and read the committed contract CLEAN there (1 production block, 1 new test file, 1 tracker block, 2 SEARCH/REPLACE pairs, 4 mutation rows). The base blobs of AP (`098ebd61846789ec16fec5cf4fb8ad869bebcf8d`) and SI (`590d229620ec3a2df5994beb65f542eb84eceb0d`) are the two that the contract's header names, and SI is the same blob in the slice commit; the committed blobs are `69e6407d78ae42942c956f0d26c52978dcfbb068` (AP) and `d3e57c6cc818e19ece952e92d0b896144624543f` (TN). The index tree at the pre-commit check was `0ad6c182ee92b17af25a521080cc17a3139b7f76` (AP +3 -1, TN +296), the tree of the slice commit, and `git diff --cached --check` was clean (the code review read that staged index and ran the whitespace check too: exit 0).
- **Not changed,** as the contract's section 8 lists: the file SI (its URLs, its poll intervals, its reconnects and its texts), what the vessel answers, the other tabs, the body of the panel and the tab that is chosen, and, at a change of crew member, the close of the tab's socket, the try of a new one and the telemetry reads. The history's reads do change: they start, and go on every 5 s, only once the new crew member has a snapshot or an error; while he has neither there are none, where the base could already read when its history was already mounted (the Limits above).

### Red table and the focused sets

The Vitest runs of the record went through the guarded wrapper (one worker, a memory cap; one process at a time). They ran after the end of the orchestrator's own gate of batch 16 (its END note, comment `8294282001` on #2173, 2027-01-02 00:06:50Z) and after batch 16's merge (2027-01-02 00:08:59Z, pull request #2374), each step preceded by a read of #2173 and a commit-charge check (at most 75%; the five readings were 67.3%, 63.0%, 62.5%, 63.6% and 62.5%). The chain's first run (`host-chain-b17-run1.log`, BF-1219's five steps) stopped before BF-1220's first step, because the orchestrator's own MERGED note (comment `8294341625`, 00:10:02Z) was a new comment after the id that the run had been given (`8294282001`); the five steps of BF-1220 ran again with the newer id (`host-chain-b17-run2.log`, 2027-01-02 00:10:56Z to 00:13:48Z), and each found no new comment since `8294341625`. Run definitions: **A** = TN (6 runs); **B** = the four files of the contract's section 7 (76 runs): `ui/src/__tests__/AgentProfilePanel.ad1074a.test.tsx` (3 runs), `ui/src/__tests__/AgentProfilePanel.threadKeyed.test.tsx` (29 runs), `ui/src/__tests__/AgentTelemetry.issue1370.test.tsx` (40 runs) and `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts` (4 runs); the first and the last read the sources. **The base** is `D:\ProbOS-worktrees\speech-hxi-red15` (a clean work tree at `2dde57967`, whose `ui` tree `94ab162caa42` is this branch's base; TN, which is not in it, was copied in for the red table and removed afterwards: `base tree restored: 0 entries left` at 00:12:18Z in the chain's log); the candidate's runs are in the work tree `D:\ProbOS-worktrees\speech-hxi-f236`, on the contract's commit `2c4565463` with the candidate's two files staged (the slice commit, made after the runs, holds that tree). The clock times of the Vitest runs are the slice runner's stamps when it called the guarded wrapper (the `====` line of each record) and, for `npx tsc -b`, the stamp of the guarded wrapper's start; the seconds and the tree's peaks are the wrapper's; the counts of `stderr |` headers and of `not wrapped in act` lines are read in both streams of each run (the records are `run-tsc.txt`, `run-redA.txt`, `run-candA.txt`, `run-baseB.txt` and `run-candB.txt` in `bf1220` of the lane's files, and the chain's full log is `host-chain-b17-run2.log`; the raw logs, which name the cases and the failing assertions, are named by the `log=` field of each record, under `C:\Users\seang\AppData\Local\Temp\hxi-capped\`). **The figures below are from runs on the final files:** AP and TN equal the oracle's `final` by sha256 (the orchestrator compared both with the oracle, the pre-commit check compared the staged files again, and every run of the campaign restored AP to its hash). Each run of the figures was made once.

| Step | Result |
|---|---|
| `npx tsc -b` in the work tree (00:11:07Z) | exit 0 (40.4 s, peak 1,513 MB) |
| The red table (TN over the base's code, 00:12:04Z) | **A: 6 runs, 3 failed and 3 passed**, exit 1 (4.5 s, peak 358 MB), not killed by the cap, with no `stderr \|` header and no `not wrapped in act` line; the 3 that fail are S-1, at TN:218 (`expect(shown()).toEqual([LOADING])` after the change: it receives kirk's signal and kirk's entry, where the loading line was expected), S-3, at TN:267 (`expect(shown()).toEqual([FAILED, HISTORY_LOADING])`: it receives the error line, kirk's signal and kirk's entry, where the error line and "loading..." were expected) and S-4, at TN:277 (`expect(shown()).toEqual([LOADING])` after the change: it receives kirk's error line and "loading...", where the loading line was expected), as the contract's section 4 says; the 3 that pass on the base are the two runs of S-2 and S-5, which guard today's behaviour |
| Green on the candidate (00:12:24Z) | **A: 6 passed**, 0 `stderr \|` headers and 0 `not wrapped in act` lines (4.6 s, peak 351 MB) |
| B on the base (00:12:45Z) | **76 passed** (4 files; 21.2 s, peak 471 MB), 25 `stderr \|` headers and 23 `not wrapped in act` lines in 2 files (20 in `AgentProfilePanel.threadKeyed.test.tsx` and 3 in `AgentTelemetry.issue1370.test.tsx`: the baselines of those two files) |
| B on the candidate (00:13:19Z) | **76 passed** (4 files; 20.7 s, peak 510 MB), each file's passed, failed and skipped counts equal to the base's (`AgentProfilePanel.ad1074a` 3, `AgentProfilePanel.threadKeyed` 29, `AgentTelemetry.issue1370` 40 and `singleEntry.guard.ad1308` 4 passed; none failed or skipped), the same 25 headers and the same 23 act lines in the same 2 files (20 and 3), so the candidate adds no act line in any file: the contract's reading that TN adds none holds |

### Campaign of record

The mutation campaign is the 4 rows of the contract's section 6 (all in AP) over a baseline of 6 runs (TN; every row runs that one file: `campaign-spec.json` holds 4 rows, 6 base runs, AP as the file that the rows change and TN as the test, which is its default). It runs one process at a time through the guarded wrapper (one worker, a memory cap) in the slice tree itself (`D:\ProbOS-worktrees\speech-hxi-f236`, at the contract's commit `2c4565463` with the candidate's two files staged; the files equal the oracle: the cases file `cases-cand.json` was read at 00:22:18Z from the output of the candidate's Run A (the `log=` file of its record: 6 runs under 5 ids), and the runner's dry pass (stamped 00:22:24Z in the chain's log; nothing run) read the 4 rows, found every `old` once in its file, found every named killer in its row's cell with runs in the cases file and its title in TN, and passed its hash checks; every record shows the file restored to its hash), each row a one-line `old` to `new` change of AP that the cases its cell names are to kill; the campaign was preceded by a read of the coordination issue at 00:22:30Z (no new comment since `8294341625`) and a commit-charge check (63.6%). **It ran once, as 5 runs (the baseline and 4 rows), from 00:22:30Z to 00:24:13Z by the chain's log, the wrapper's processes starting from 00:22:41Z (the baseline) to 00:24:04Z (row 4) by the stamps in the names of their logs (the host's local time, converted), each taking 4.4 to 6.8 s with a peak of 353 to 447 MB: the baseline passed 6 of 6, every row failed the cases its cell names and no named case passed, with 0 restore failures, no run that was not as expected and no run killed by the cap.** The record is `campaign-bf1220.json` in the lane's files (the runner's log is `campaign-run.log`, and the campaign chain's is `campaign-chain-b17-run1.log`, which also holds BF-1219's campaign). The last column names cases, and a case can stand for several failed runs: S-2 is a table of two, so row 4's 6 failed runs are S-1, the two runs of S-2, S-3, S-4 and S-5. Row 1 takes the key out, which is the base's behaviour for the tab (the contract: "Row 1 is the base"): it fails the three runs of the red table, S-1 at TN:218, S-3 at TN:267 and S-4 at TN:277. Row 2 gives the tab the key `effectiveTab`, which does not change with the crew member (the Self-image tab stays chosen): the same three cases fail, at the same three lines. Row 3 puts a key on the body of the panel as well (`<div key={agentId} style=...>`, so that every tab is rebuilt): S-1 passes its loading-line check at TN:218 and fails at TN:219, the assertion labelled "the panel's body was not rebuilt" (`body?.isConnected` is false), and no other case fails. Row 4 gives the tab a new key at every draw of the panel (`key={Math.random()}`), and all six runs fail, as the contract warns ("Row 4 can turn other cases red too, because the panel also draws again when its own reads answer"): S-5 (the named killer: the same crew member again, and a panel that draws again) fails at TN:293, receiving the loading line where kirk's signal and entry were expected; S-1 fails at TN:223 (the loading line where spock's values and the history's "loading..." were expected); and S-2 (both runs) at TN:254, S-3 at TN:268 and S-4 at TN:280, where the list of requests holds spock's telemetry read four times in place of once (S-2: 8 requests where 5 were listed; S-3 and S-4: 7 where 4 were listed). The row is bounded, as the contract says: the key changes only when AP draws, and the tab writes nothing that AP reads, so none can loop. The raw logs that name the failing lines are named by the `log` field of each record in `campaign-bf1220.json`.

| Run | File | Named killer | Counts | Cases that failed (the named killer in bold) |
|---|---|---|---|---|
| TN 6 runs | none (baseline) | none | 6 passed (6) | none |
| 1 | `ui/src/components/profile/AgentProfilePanel.tsx` | S-1, S-3, S-4 | 3 failed, 3 passed (6) | **S-1**, **S-3**, **S-4** |
| 2 | `ui/src/components/profile/AgentProfilePanel.tsx` | S-1, S-3, S-4 | 3 failed, 3 passed (6) | **S-1**, **S-3**, **S-4** |
| 3 | `ui/src/components/profile/AgentProfilePanel.tsx` | S-1 | 1 failed, 5 passed (6) | **S-1** |
| 4 | `ui/src/components/profile/AgentProfilePanel.tsx` | S-5 | 6 failed, 0 passed (6) | S-1, S-2, S-3, S-4, **S-5** |

### Type check, the whole UI suite and the page

**The type check and the whole UI suite, on the batch's `ui` tree.** Both ran in the pull request's CI on GitHub (the job `ui-tests` of the run `53225138154`: `npm run test`, which is `vitest run`, and then `npm run build`, which is `tsc -b && vite build`), on the draft pull request #2377 (opened at 00:47:37Z only for this CI run, so that the whole suite does not occupy the shared host) whose head is the batch branch `fix/bf-1218-bf-1219-bf-1220-the-hxi-batch-17-20270101` at `9ebe6cf3e0294681e1b3262a65ea4e7cc9b40f6b` (its `ui` subtree is `5bb4b0948ebbc94b02f51c363ee8e13f5e07a0c2`; against `origin/main` `af9061e51ef53b6971c0b23a80ca1155dac4f9c7` and its `ui` subtree `43957eddb26603187062166d69c62d717779951c`, eleven `ui/` paths differ, the production and test paths of the three items). The job ran on GitHub's merge ref of that head into `origin/main` (`fcf72a580232853c735bf60f21f559c4f7753a48`, made at 00:47:38Z over `af9061e51`; its tree `317caa9335e50d05dce278b0b40b9593b08e1796` is the head's own). **`npm run test` read 634 test files passed and 7,992 tests passed with 1 skipped (7,993 in all) in 409.69 s (Vitest's `Start at` 00:48:46), and `npm run build` ran its type check and the Vite build to the end (`built in 31.28s`): the job's conclusion is success (00:47:59Z to 00:56:31Z).** The base is the previous batch's measured suite on the same base `ui` subtree (`43957eddb266`, the CI run `53202391008` of pull request #2374 at its head `7c1a3a087`: 632 files, 7,944 passed and 1 skipped); this batch adds 2 files and 48 runs (BF-1218 17 runs in three existing files, BF-1219 25 runs in one new file and BF-1220 6 runs in one new file), and 632 + 2 files and 7,944 + 48 passed are the measured 634 and 7,992. No test failed. The retained record is `ci-ui-tests-b17.log.txt` in the lane's files (the job's log, read from the GitHub API); the Python shards ran in the same run and are not part of this paragraph. The documents that follow this run change no `ui/` path.

**The page.** The contract has no browser row (its section 4, "No browser row"): the repair is React's own keyed remount, which jsdom runs with the same React; it adds no focus call and no element. At a change the tab closes its socket, if it has one, and tries one new socket, as on the base; whether that one opens and sends a snapshot is the vessel's part (the contract's section 1). A search for `self_image|Self-image|avatar-telemetry` over `ui/e2e` gives 3 lines in 3 files, all about the fleet stream (the code review ran the enumeration again: 3 lines in 3 files, all fleet-stream references), so no browser spec opens this tab and none has to be run for it. The new cases were tested in jsdom only. The contract gives the Captain an optional check: choose a crew member's Self-image tab, then press another crew member in the roster; the tab shows the loading line, perhaps too briefly to see; when the new crew member's snapshot arrives, it shows his own values; if an error arrives first, from the read or from the socket, it shows the error line and no values until a snapshot arrives; while neither a snapshot nor an error has come, the loading line stays; the earlier crew member's values do not show in any of these.

### Review

- **Contract:** three rounds and the round-three brake (a rescope, no fourth round). Each reviewer was a read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `ea79bc54-1901-4d7c-9e6b-e1cb08bb61e4` for rounds 1 and 2, and the same reviewer for round 3, whose brief says that it is a follow-up of the same task; briefs `review-contract-r1-brief.md`, `review-contract-r2-brief.md` and `review-contract-r3-brief.md` of 14,068, 8,748 and 8,530 bytes), a different model family from the Architect that drafted and revised the contract. Round 1 (about 21:20Z to 22:21Z, 3,622 s, on the draft with the one mechanical edit; seven findings of the text, three P3 and four P4; NOT READY; `Size findings` 0): all seven verified and adopted as revision 1, in 27 hunks (the bullet "Round 1 and revision 1" above lists them). Round 1 also held, by reading: the defect and its production reach (the mounts are `ui/src/App.tsx`, then AP, then SI; the census `SelfImageTab|AgentProfilePanel` over `ui/src` and `ui/e2e` gave 251 lines in 51 files); the 503s of the vessel (settings of the whole vessel, on in the shipped YAML, which is not a measure of a live vessel's settings); the cure (one production hunk; SI has four state hooks and no ref, store, `localStorage` or `sessionStorage` use, so no choice of the Captain's is lost by a remount); the structure of the tests (all eight mock paths match AP's imports); each `old` of the mutation table once in AP; and the arithmetic of the figures. It did not verify native browser focus, painting or scrolling, and ran no type check, test, campaign or broad gate. Round 2 (a delta review of revision 1, the report received at 22:56Z; four findings of the text, two P3 and two P4; NOT READY; `Size findings` 0; it found findings 3 to 7 of round 1 resolved, and findings 1 and 2 resolved in part only, N1 to N4 being what remained of them): all four verified and adopted as revision 2, in 10 hunks. Round 3 (a delta review of revision 2, about 23:03Z to 23:17Z; one P4 finding of the text, of ordinary reach, R3-1; NOT READY; no size finding; the report was not saved as a file, and its record is the orchestrator's account in `architect-brake-r3.req.md`): repaired under the round-three brake, as revision 3 in 4 hunks, with no fourth round (the bullet "Round 3, the round-three brake and revision 3" above). The reviewers read files, searched and ran read-only commands and arithmetic; no test, type check, build, campaign, browser or server was started by them (each saved report lists what it did not verify, and the round-3 brief sets the same rules). The reviewers' expected first failures by reading (S-1 at TN:218, S-3 at TN:267 and S-4 at TN:277 for the red runs, S-1 at TN:219 for row 3 and S-5 at TN:293 for row 4) are the lines at which the red table and the campaign above failed.
- **Code, round 1:** a fresh read-only `Diff Reviewer` on `gpt-6.1-sol` (agent `bbbeb8ef-29ed-4975-8c3c-88f2a81db916`, about 23:32Z to 23:39Z, 466 s; brief `review-code1-brief.md`, 7,906 bytes), run on the staged diff (index tree `0ad6c182ee92b17af25a521080cc17a3139b7f76`, which is the tree of the slice commit: nothing was repaired after it; AP +3 -1 and TN +296, "+299 -1" in all; no test, build, type check, mutation campaign, server, browser or Node process was started by it): **READY with no finding, `Size findings` 0**, nothing to fix before the commit and no new finding to schedule (the contract's Limits and the follow-ups of its section 9 were not reopened). Its conclusions are by reading and by hand simulation, not by execution. Its brief named the three sentences that the round-three brake had repaired without a review of their own (the table's first row, its error-line row and the history Limit) as properties to verify, and asked for a hand simulation of each on SI and on the built AP with a first mount, a change before anything came, a return visit, a socket that opens late and an error frame. It held, by reading: all ten rows of the table of states (SI:82-83, 101-110, 161-187, 245-286, 304-351 and the staged mount at AP:897), the three repaired sentences among them, including the sequence "C's snapshot, then A without a snapshot, then A error, then B without an answer", which leaves A's error over C's values on the base, with the history already mounted because C supplied a snapshot, and the case of an HTTP read already sent that fails after the socket's snapshot, which leaves an error over B's own values on both trees; that a late answer, failure or frame for a crew member who is gone changes nothing (the reads are guarded by `cancelled`, SI:104, 110, 162, the history's updates independently, SI:316, 323, and the cleanup sets the flags before a later answer can update state); the socket's life and the boundary of the remount (SI:227-242 clears the timers, closes the old socket and stops the polling, the new instance runs the existing connection effect, and the body at AP:871 stays unkeyed; `agentId` is a string at AP:423, before the mount at AP:897; the production entry does not wrap this path in StrictMode: the StrictMode enumeration gave 24 lines in eight files, all in other tests and in lifecycle commentary); that the three red runs first fail on the base at the named assertions (S-1 at TN:218, S-3 at TN:267, S-4 at TN:277), that both S-2 runs and S-5 stay green there by design, and that the `afterEach` (TN:198-206) unmounts before it settles the held reads and restores the globals, the timers and the stores, also after a thrown assertion; that the four mutation rows fail the cases that the contract names (rows 1 and 2 keep stale state, row 3 detaches the body that S-1 captured, row 4 resets S-5 after the new map of the crew draws); the strict compilation by reading the declared types (`strict` is on, tests are included through `src`, and the unused checks are off), which it did not run; each distinct mutation anchor once in the staged AP by `git grep --cached -n -F` (AP:897, AP:897 and AP:871, rows 2 and 4 sharing one); the fixtures against `AvatarTelemetrySnapshot.to_dict` (`telemetry.py:398-415`), the socket's frame (`telemetry_frames.py:401-410`) and the history route and its serialization (`agents.py:2610-2669`; `divergence_detector.py:185-241`); and that the comment of AP, the header and the helpers of TN (`connect` describes only a successful first-snapshot path), the revised Limits and the pull request's text say what the code does. The consumer census was re-run: `rg -n "SelfImageTab|AgentProfilePanel" ui/src ui/e2e` gives 254 lines in 52 files (the contract's `SelfImageTab` alone: 56 lines in 23 files of `ui/src` on the base, and 57 lines in 24 files with TN's one header reference); all 16 names that TN imports have a use, and TN's declarations are 8 mocks, 4 ordinary tests and one table of two, 6 runs; in the production JSX there are exactly two mounts (`App.tsx` mounts AP, and AP mounts SI); the raw-source guard of AP and `ui/src/navigation/__tests__/singleEntry.guard.ad1308.test.ts` do not pin the changed Self-image mount; the scope is exactly AP and TN staged, with no unstaged tracked path and a clean cached whitespace check; and the timer enumeration over 14 relevant paths gave 21 lines in 5 files, with their cleanup traced. It did not compare the oracle hashes itself (the orchestrator did), and it did not run the compile, any test or any mutation, and the installed Vitest runner source was not available to it in the candidate tree.
- **In all:** three rounds of the contract review and the round-three brake, a contract repaired three times (revisions 1, 2 and 3; revision 3 was not reviewed again, under the brake's decision), after one mechanical edit of the orchestrator's, and one round of the code review, which found nothing, so the built code was never repaired.
- **Follow-ups** (pre-existing; by reading; to be filed on #2034 after the merge, after a search for duplicates), as the contract's section 9 words them: **two new rows** and **one amendment** of an existing row (F507), and nothing for the main lane. **Closed by this change:** the row of the Self-image tab, F519 on #2034 (the contract's section 9 says "to be filed after the merge of batch 16, and ticked by this change"; it was filed afterwards, in comment `8294761149`); its search terms, each with 0 lines in the dump of 20:28Z (the lane's `dump-2034-b17sel.txt`, written at 20:28Z, is the one that round 1 of the contract review searched, with these counts): `setSnap`, `Awaiting telemetry`, `PanelDivergenceHistory` and `self-image-tab`. **Amendment of F507** (P4, ordinary reach: a work action whose ownership read failed, then another crew member; the Work tab's ownership error stays when the crew member changes; the row stays open): the lines are now WT:86, 186, 199-201 and 329-334; an ownership read that fails after the change also puts its error under the new crew member; a key at AP:889 is not the cure (it would also drop the line of a change that the vessel did not confirm, WT:88, 300-304, and lose a failure that comes after the change); a likely repair is to keep the text with the crew member it is for, and show it only for him. **(1) P4, ordinary reach (the history read fails with anything but a 503; size small; owner the HXI lane): the Self-image tab's divergence history says nothing when its read fails.** While the section stays mounted, such a failure leaves it as it is: "loading...", the last history, or hidden after an earlier 503 (SI:315-316, 328-331, 343-351); the comment there says that the telemetry error line covers it, but that line reports only the telemetry read and the socket's error frames (SI:110, 167). Searched in the dump: `divergence-loading`, `Divergence history` and `silent degrade`: 0 each; `divergence-history`: 8 lines, about F265, F288 and the crew-scope check, and one of them, the note to the main lane, describes this silence, and no row asks for a repair. **(2) P4, ordinary reach (the tab's content is taller than the room; by reading, not measured; size small; owner the HXI lane): the Self-image tab does not scroll.** Its outer element has no `overflow` (SI:254), and the panel's body cuts off what does not fit (AP:871); the Work, Service, Profile, Health and Lessons tabs scroll themselves; the divergence history is last, so it goes first; the room opens at 420 by 580 (`ui/src/layout/presentationState.ts:33`), and he can make it larger; the first step is to measure it in a browser with a full history. Searched in the dump: `cannot scroll` and `cannot be scrolled`: 0 each; `does not scroll`: 1 line, about a test. **Already a row, unchanged:** F288 (the tab polls a refused read without end). Row F519 is repaired by this change, and it is ticked on #2034 after the merge. #2034 stays open.
