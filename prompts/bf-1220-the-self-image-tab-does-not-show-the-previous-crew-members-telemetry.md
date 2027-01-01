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
