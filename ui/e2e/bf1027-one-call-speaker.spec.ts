import { test, expect, type Browser, type Page, type Request, type TestInfo, type WebSocketRoute } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { EZRI, KIRA, installIssue1369Isolation, type Issue1369IsolationEvidence } from './_helpers';

/* BF-1027 (#1961), M2: what only a real browser shows about one player per live call.
 *
 * ProfileChatTab elects one player for a live 1:1 call across the tabs of one browser profile with a Web Lock named
 * `probos-call-speaker:<thread id>` (ui/src/audio/callSpeaker.ts). The tab that plays shows nothing; a tab that waits shows "This call is
 * playing in another tab." and a "Play here instead" button, speaks nothing and keeps no open mic for the call. Vitest holds the election
 * against a fake lock manager (callSpeaker.bf1027.test.ts); this spec measures it against Chromium's own Web Locks, two pages of one context.
 *
 * C1 (one player, then handoff): A opens the call and plays it, B waits in line. A reply pushed to both is synthesized once, by A. A closes;
 * within 5 s B shows no notice and no button, and the next reply is synthesized once, by B (and R1 is not replayed there).
 * C2 (a stale tab reconnects; the Captain takes the call): A plays, B waits. B's event socket drops and comes back under a new stream
 * generation (a vessel restart); a reply is still synthesized once, by A, and B still waits. In B the Captain focuses "Play here instead" and
 * presses Enter: focus lands on the call audio toggle and stays there, A now shows the notice, and the next reply is synthesized once, by B.
 *
 * Hard assertions: every TTS POST count per text and per page, the lock query, the notices, the C2 focus (sampled twice, each after a double
 * requestAnimationFrame), and that `'locks' in navigator` holds on both pages (else the harness failed, not the build). Report-only (an
 * annotation and a file beside the test's output): the Chromium version, "Play here instead" aria-busy during the claim, the capabilities the
 * isolation blocked, the number of denied media requests, and any TTS POST whose text matches no pushed message.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see bf1010s2-fault-close-focus.spec.ts, whose setup is copied here): it
 * answers a request from an exact `METHOD path?search` fixture or passes an enumerated app asset to the Vite server, gives `/ws/events` a
 * synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything else. Never `page.route`. One context
 * holds both pages, so both are at one 127.0.0.1 origin and share locks; the isolation covers both. `play()` is denied by the isolation, and a
 * denied `play()` falls back to the blocked `speechSynthesis.speak`, after which that page's speech queue waits out its 45 s join timer: each
 * page therefore speaks at most once per case. The media GET each synthesis makes is the one read allowed to be denied. Run only with
 * playwright.bf1027.config.ts (port 5229, no proxy). The spec runs against Vite's development modules, not a production build. */

const GENERATION_A = '10270000000000000000000000000001';
const GENERATION_B = '10270000000000000000000000000002';
const THREAD = '10270000000000000000000000000003';
const LOCK = `probos-call-speaker:${THREAD}`;
const AUDIO_ID = `${'a'.repeat(63)}7`;

const NOTICE = 'This call is playing in another tab.';
const PLAY_HERE = 'Play here instead';
const STATUS_NAME = 'Call audio status';
const OUTPUT_TOGGLE_LABEL = 'Mute call audio';

// A pushed message is spoken as plain text: nothing here is markdown, so the text the browser synthesizes is the text pushed.
const R1 = 'First reply from Ezri about the survey.';
const R2 = 'Second reply from Ezri about the survey.';
const R3 = 'Third reply from Ezri about the survey.';
const R4 = 'Fourth reply from Ezri about the survey.';
const R5 = 'Fifth reply from Ezri about the survey.';
const R6 = 'Sixth reply from Ezri about the survey.';
const R7 = 'Seventh reply from Ezri about the survey.';
const GREETING = 'Welcome aboard, Captain, the survey is ready.';

// How long a would-be second POST gets to arrive before "exactly one" is read: the synthesis is one request and answer against a fixture.
const SETTLE_MS = 1500;
const HANDOFF_WITHIN_MS = 5000;

interface AppWindow extends Window {
  __store: {
    getState: () => {
      connected: boolean;
      liveGeneration: string | null;
      agents: Map<string, unknown>;
      threadMessages: Map<string, { id: string }[]>;
      setChatThread: (thread: unknown) => void;
      setThreadForAgent: (agentId: string, threadId: string) => void;
      openAgentProfile: (agentId: string) => void;
    };
  };
  __issue1369: { blockedCapabilities: string[] };
}

function assetPaths(): Set<string> {
  const paths = new Set(['/', '/@vite/client', '/@react-refresh', '/node_modules/vite/dist/client/env.mjs']);
  // ui/node_modules may be a junction into another worktree's install: Vite then serves its client env module from the package's real
  // location, under /@fs/, and without this entry the isolation denies it and the app never boots.
  const viteEnv = fileURLToPath(new URL('../node_modules/vite/dist/client/env.mjs', import.meta.url));
  if (existsSync(viteEnv)) paths.add(`/@fs/${encodeURI(realpathSync(viteEnv).replaceAll('\\', '/'))}`);
  for (const directory of ['src', 'node_modules/.vite/deps']) {
    const root = fileURLToPath(new URL(`../${directory}/`, import.meta.url));
    if (!existsSync(root)) continue;
    for (const file of readdirSync(root, { recursive: true, withFileTypes: false })) {
      const relative = String(file).replaceAll('\\', '/');
      if (/\.(?:tsx?|m?js|css|json)$/.test(relative)) {
        paths.add(`/${directory}/${encodeURI(relative)}`);
      }
    }
  }
  return paths;
}

const depsDirectory = fileURLToPath(new URL('../node_modules/.vite/deps/', import.meta.url));

// What Vite has not published yet: the metadata file, or a file that one of its `optimized` entries names.
function missingDependencyFiles(): string[] {
  let optimized: Record<string, { file: string }>;
  try {
    optimized = JSON.parse(readFileSync(join(depsDirectory, '_metadata.json'), 'utf8')).optimized ?? {};
  } catch {
    return ['_metadata.json'];
  }
  const files = Object.values(optimized).map(entry => entry.file);
  if (files.length === 0) return ['_metadata.json lists no optimized dependency'];
  return files.filter(file => !existsSync(join(depsDirectory, file)));
}

test.beforeAll(async ({ browser }, testInfo) => {
  // A cold dependency optimization can outlast the 60 s default of a hook.
  testInfo.setTimeout(300_000);
  const baseURL = testInfo.project.use.baseURL;
  if (!baseURL) throw new Error('The isolated bf1027 config must supply baseURL');
  const origin = new URL(baseURL).origin;
  const context = await browser.newContext({ baseURL, serviceWorkers: 'block' });
  try {
    // Backend-free by construction: only same-origin GETs outside /api/ reach the server; every socket is closed.
    await context.route('**/*', async route => {
      const request = route.request();
      const url = new URL(request.url());
      if (request.method() === 'GET' && url.origin === origin && !url.pathname.startsWith('/api/')) {
        await route.continue();
      } else {
        await route.abort('blockedbyclient');
      }
    });
    await context.routeWebSocket(/.*/, socket => socket.close());
    const page = await context.newPage();
    await page.goto('/#desktop', { waitUntil: 'networkidle', timeout: 120_000 });
    await expect.poll(missingDependencyFiles, {
      message: 'Vite has not published its optimized dependencies under node_modules/.vite/deps',
      timeout: 90_000,
    }).toEqual([]);
  } finally {
    await context.close();
  }
});

const emptyHearing = { agents: [], input: null };

const telemetry: { profile: Record<string, unknown> } = JSON.parse(
  readFileSync(new URL('./fixtures/issue1370-telemetry.json', import.meta.url), 'utf8'),
);
const ezriProfile = { ...telemetry.profile, id: EZRI.id, callsign: 'Ezri', displayName: 'Ezri', rank: 'lieutenant', trust: 0.72 };

// GET /api/config, which the app reads when it mounts: a snapshot with no sections is a valid answer (isConfigSnapshot).
const configSnapshot = {
  config: { system: { name: 'Fixture', version: '0.0.0', log_level: 'INFO' } },
  secret_present: {}, sections: [], domain_counts: {}, domain_order: [], section_count: 0,
  config_path: 'fixture.yaml', uptime_seconds: 1, csrf_token: 'fixture',
};

// The 1:1 thread with Ezri, as the store holds it and as GET /api/threads/{id} answers it (AD791aChatThreadView): its call is live.
const dmThread = {
  id: THREAD, title: 'Ezri', participants: ['captain', EZRI.id], created_at: 1_789_436_000, last_active_at: 1_789_437_001,
  pinned: false, archived: false, metadata: { meeting_active: true },
};

interface ThreadMessageDto {
  id: string; thread_id: string; author_id: string; role: 'agent'; body: string; created_at: number; metadata: Record<string, unknown>;
}
interface Post { page: 'A' | 'B' | '?'; text: string }
interface PatchRecord { page: 'A' | 'B' | '?'; live: boolean }
interface ChatRecord { page: 'A' | 'B' | '?'; body: Record<string, unknown> }
interface EventSocket { socket: WebSocketRoute; index: number; generation: string; sequence: number; open: boolean }

// What the fixtures answer and what the test records, reset by beforeEach: the thread's transcript, the TTS POSTs with the page that made
// each, the pushed texts, and the `/ws/events` sockets in connection order.
let transcript: ThreadMessageDto[];
let posts: Post[];
let pushed: string[];
let eventSockets: EventSocket[];
let pageA: Page;
let pageB: Page;
// Whether the thread's call is live on the server: the thread fixture reads it and the PATCH fixture writes it (reset to live by beforeEach).
let threadLive: boolean;
// The Start/End PATCHes and the greeting POSTs, each with the page that made it; the time each text's first TTS POST arrived (ms).
let patches: PatchRecord[];
let chats: ChatRecord[];
let postAt: Record<string, number>;
// The write requests a case may make beyond the synthesis (empty unless the case adds them: C3 adds the PATCH and the greeting POST,
// C4 the playback signal of the drop).
let allowedWrites: Set<string>;

const pageOf = (request: Request): 'A' | 'B' | '?' => {
  const from = request.frame().page();
  return from === pageA ? 'A' : from === pageB ? 'B' : '?';
};

// The synthesis POST: recorded with the page that made it, answered with a 64-hex attachment id (the audio itself is a denied media read).
const synthesisAnswer = (request: Request): unknown => {
  const { text } = request.postDataJSON() as { text: string };
  posts.push({ page: pageOf(request), text });
  postAt[text] ??= Date.now();
  return { backend: 'kokoro', audio_attachment_id: AUDIO_ID, visemes_deferred: false, visemes: [] };
};

const SYNTHESIS = 'POST /api/avatars/tts';
const TTS_PLAYBACK = 'POST /api/audio/tts-playback';
const PATCH_THREAD = `PATCH /api/threads/${THREAD}`;
const CHAT_POST = `POST /api/agent/${EZRI.id}/chat`;

// The thread as the server holds it now: its call is live while `threadLive` says so.
const threadNow = (): unknown => ({ ...dmThread, metadata: threadLive ? { meeting_active: true } : {} });

// Start or End call: the server records the flag and answers the thread.
const patchAnswer = (request: Request): unknown => {
  const { meeting_active: live } = request.postDataJSON() as { meeting_active: boolean };
  threadLive = live;
  patches.push({ page: pageOf(request), live });
  return threadNow();
};

// The call greeting: recorded, answered with GREETING.
const chatAnswer = (request: Request): unknown => {
  chats.push({ page: pageOf(request), body: request.postDataJSON() as Record<string, unknown> });
  return { response: GREETING };
};

// Exact keys only: the reads the app and the 1:1 chat make when a test opens Ezri's thread (first-load entries of bf1064-pending-focus.spec.ts
// and bf1010s2-fault-close-focus.spec.ts; a read without a fixture is denied and fails the test) and this spec's own: the speech backend's
// status, the synthesis and the playback signal a dropped utterance fires (a plain 200: a 404 or 503 would halt it).
function fixtures(): Map<string, (request: Request) => unknown> {
  const answer = (body: unknown) => () => body;
  return new Map<string, (request: Request) => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    [`GET /api/agent/${EZRI.id}/profile`, answer(ezriProfile)],
    [`GET /api/agent/${EZRI.id}/chat/history`, answer({ memories: [] })],
    ['GET /api/hearing/state', answer(emptyHearing)],
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/build/queue', answer({ status: 'ok', items: [], active_count: 0 })],
    ['GET /api/capability-requests/actionable', answer({ view: 'actionable', requests: [] })],
    ['GET /api/skill-requests?status=pending', answer({ requests: [] })],
    [`GET /api/threads/${THREAD}/messages?limit=200`, () => ({ thread_id: THREAD, messages: transcript })],
    [`GET /api/threads/${THREAD}`, threadNow],
    [`GET /api/artifacts/thread/${THREAD}?limit=1001`, answer({ thread_id: THREAD, artifacts: [] })],
    ['GET /api/wardroom/dms', answer([])],
    ['GET /api/threads?include_archived=false&limit=100', answer({ threads: [] })],
    ['GET /api/threads/summaries', answer({ summaries: {} })],
    ['GET /api/system/extensions', answer({ commercial_loaded: false, providers: [], hooks: [], pre_intent_auth_hooks: [] })],
    ['GET /api/perception/budget', answer({
      session_id: 'fixture', calls_this_session: {}, calls_today: {}, total_session: 0, total_today: 0,
      session_ceiling_estimate: 0, next_allowed_in_seconds: 0, consumer_wired: false,
    })],
    ['GET /api/voice/health', answer({ primary_stt: 'browser', engine: 'browser', backend_available: false, healthy: false })],
    ['GET /api/lessons/status', answer({ enabled: false, agents: [], timeline_id: null, lesson: null })],
    ['GET /api/config', answer(configSnapshot)],
    ['GET /api/avatars/tts/status', answer({ enabled: true, backend: 'kokoro', sentence_pipelining_enabled: false })],
    [SYNTHESIS, synthesisAnswer],
    [TTS_PLAYBACK, answer({})],
    [PATCH_THREAD, patchAnswer],
    [CHAT_POST, chatAnswer],
  ]);
}

async function attachJson(testInfo: TestInfo, name: string, value: unknown): Promise<void> {
  const file = testInfo.outputPath(`${name}.json`);
  writeFileSync(file, JSON.stringify(value, null, 2));
  await testInfo.attach(name, { path: file, contentType: 'application/json' });
}

// Report-only measurements: an annotation, and a file beside the test's output so a passing run keeps them.
async function reportOnly(testInfo: TestInfo, type: string, description: string): Promise<void> {
  testInfo.annotations.push({ type, description });
  const file = testInfo.outputPath(`report-only-${type.replaceAll(/\W+/g, '-')}.txt`);
  writeFileSync(file, `${type}: ${description}\n`);
  await testInfo.attach(`report-only ${type}`, { path: file, contentType: 'text/plain' });
}

let isolation: Issue1369IsolationEvidence;

// Connection 0 and 1 are the two pages' first sockets (A opens first and its socket is routed before B's page is opened); connection 2 is B's
// reconnect after its socket was closed (C2), under a new stream generation, as after a vessel restart.
const generationFor = (index: number): string => (index >= 2 ? GENERATION_B : GENERATION_A);

// The pages are created before the isolation is installed: its init scripts read localStorage, which the blank document of a new page denies.
test.beforeEach(async ({ context, baseURL }) => {
  if (!baseURL) throw new Error('The isolated bf1027 config must supply baseURL');
  transcript = [];
  posts = [];
  pushed = [];
  eventSockets = [];
  threadLive = true;
  patches = [];
  chats = [];
  postAt = {};
  allowedWrites = new Set();
  pageA = await context.newPage();
  pageB = await context.newPage();
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [EZRI, KIRA], generation: GENERATION_A, assetPaths, fixtures: fixtures(),
    eventSnapshot: generationFor,
    onEventSocket: (socket, index) => {
      const entry: EventSocket = { socket, index, generation: generationFor(index), sequence: 1, open: true };
      socket.onClose(() => { entry.open = false; });
      eventSockets.push(entry);
    },
  });
  // The welcome card covers the whole window on a first visit; every test starts as a returning user.
  await context.addInitScript(() => localStorage.setItem('hxi_seen_intro', 'true'));
});

const WRITE_REQUEST = /^(POST|PUT|PATCH|DELETE) /;
// The one read allowed to be denied: the audio of a synthesis (`new Audio(...)` is a media request), and `play()` is denied too.
const MEDIA_READ = /^GET \/api\/chat\/attachments\/[0-9a-f]{64}$/;

test.afterEach(async ({}, testInfo) => {
  const delivered = isolation.deliveries.map(delivery => delivery.key);
  const denied = isolation.deniedHttp.map(entry => entry.key);
  await attachJson(testInfo, 'isolation', {
    deniedHttp: denied,
    deniedSockets: isolation.deniedSockets,
    deliveries: delivered,
  });
  expect(isolation.escapedHttp).toEqual([]);
  expect(isolation.escapedSockets).toEqual([]);
  expect(isolation.browserErrors).toEqual([]);
  expect(
    denied.filter(key => !MEDIA_READ.test(key)),
    'no read was denied but the audio of a synthesis: every read the journey made has a fixture',
  ).toEqual([]);
  // A check over an empty record proves nothing: the journey reached the fixtured server before the record is read.
  expect(delivered, `the journey reached the fixtured server at ${SYNTHESIS}`).toContain(SYNTHESIS);
  expect(
    [...delivered, ...denied].filter(key => WRITE_REQUEST.test(key) && key !== SYNTHESIS && !allowedWrites.has(key)),
    'no write request other than a synthesis (and the ones the case allows) was delivered or denied',
  ).toEqual([]);
});

const notice = (page: Page) => page.getByRole('status', { name: STATUS_NAME });
const playHere = (page: Page) => page.getByRole('button', { name: PLAY_HERE, exact: true });

async function openApp(page: Page): Promise<void> {
  await page.goto('/#desktop');
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  await expect.poll(
    () => page.evaluate(id => (window as unknown as AppWindow).__store.getState().agents.has(id), EZRI.id),
  ).toBe(true);
}

// Ezri's 1:1 with the call live, opened the way bf1064-pending-focus.spec.ts opens a chat. The Web Locks API exists on both pages or the
// harness failed.
async function openCall(page: Page): Promise<void> {
  await openApp(page);
  expect(await page.evaluate(() => 'locks' in navigator), 'Web Locks exist on this page: the harness can run').toBe(true);
  await page.evaluate(({ thread, agent }) => {
    const state = (window as unknown as AppWindow).__store.getState();
    state.setChatThread(thread);
    state.setThreadForAgent(agent, thread.id);
    state.openAgentProfile(agent);
  }, { thread: dmThread, agent: EZRI.id });
  await expect(notice(page), 'the call surface shows its status region').toBeAttached();
}

// Ezri's 1:1 as the server holds it now (C3: its call is not live), opened the same way. A view whose call is not live renders no
// `Call audio status` region, so this waits for the chat itself: the composer and the call control.
async function openChat(page: Page): Promise<void> {
  await openApp(page);
  expect(await page.evaluate(() => 'locks' in navigator), 'Web Locks exist on this page: the harness can run').toBe(true);
  await page.evaluate(({ thread, agent }) => {
    const state = (window as unknown as AppWindow).__store.getState();
    state.setChatThread(thread);
    state.setThreadForAgent(agent, thread.id);
    state.openAgentProfile(agent);
  }, { thread: threadNow(), agent: EZRI.id });
  await expect(page.getByPlaceholder('Message...'), 'the chat composer shows').toBeVisible();
  await expect(page.getByTestId('call-start'), 'the call control offers Start call').toBeVisible();
}

// A holds the call and B waits in line, in the order the cases need: B opens only after A holds the lock, so B's first request finds it taken.
async function openPair(): Promise<void> {
  await openCall(pageA);
  await expect(notice(pageA), 'A plays: its status is empty').toHaveText('');
  await expect.poll(() => lockState(pageA), { message: 'A holds the call lock' }).toMatchObject({ held: 1 });
  await openCall(pageB);
  await expect(notice(pageB), 'B waits: it says the call plays in another tab').toHaveText(NOTICE);
  await expect(playHere(pageB), 'B offers to take the call').toBeVisible();
  await expect(playHere(pageA), 'A, the player, has no button').toHaveCount(0);
}

// The lock manager's view of the call's lock from one page: held and waiting requests for this thread's lock name.
const lockState = (page: Page): Promise<{ held: number; pending: number }> => page.evaluate(async name => {
  const snapshot = await navigator.locks.query();
  const count = (list: LockInfo[] | undefined): number => (list ?? []).filter(lock => lock.name === name).length;
  return { held: count(snapshot.held), pending: count(snapshot.pending) };
}, LOCK);

// A message as the server persists it, then announced on every live `/ws/events` socket (each socket's sequence increases from 2).
function push(text: string): string {
  const id = `message-${pushed.length + 1}`;
  const createdAt = 1_789_437_100 + pushed.length;
  pushed.push(text);
  transcript.push({ id, thread_id: THREAD, author_id: EZRI.id, role: 'agent', body: text, created_at: createdAt, metadata: {} });
  for (const entry of eventSockets.filter(candidate => candidate.open)) {
    entry.sequence += 1;
    entry.socket.send(JSON.stringify({
      type: 'chat_thread_message_appended',
      timestamp: createdAt,
      stream: { generation: entry.generation, sequence: entry.sequence },
      data: { thread_id: THREAD, message_id: id, author_id: EZRI.id, role: 'agent', created_at: createdAt },
    }));
  }
  return id;
}

const transcriptHolds = (page: Page, messageId: string) => page.evaluate(
  ({ thread, id }) => (window as unknown as AppWindow).__store.getState().threadMessages.get(thread)?.some(message => message.id === id) === true,
  { thread: THREAD, id: messageId },
);

// The pages named have re-read the transcript with the message, and a would-be second POST has had SETTLE_MS to arrive.
async function reachedAndSettled(messageId: string, ...readers: Page[]): Promise<void> {
  for (const page of readers) {
    await expect.poll(() => transcriptHolds(page, messageId), { message: `${messageId} reached the transcript of a page` }).toBe(true);
  }
  await readers[0].waitForTimeout(SETTLE_MS);
}

const postsOf = (text: string): Post[] => posts.filter(post => post.text === text);

// A double requestAnimationFrame (a rendering update has run since the last change), then the element that holds focus: its aria-label,
// else its trimmed text, else its tag name.
const sampleFocus = (page: Page): Promise<string> => page.evaluate(
  () => new Promise<string>(resolve => {
    requestAnimationFrame(() => requestAnimationFrame(() => {
      const active = document.activeElement;
      resolve(active?.getAttribute('aria-label') || active?.textContent?.trim() || active?.tagName || 'none');
    }));
  }),
);

// What "Play here instead" says through aria-busy from before the press until it leaves the page (the claim is in flight while it is pending).
const watchBusy = (page: Page): Promise<void> => page.evaluate(() => {
  const log: (string | null)[] = [];
  (window as unknown as { __bf1027Busy: (string | null)[] }).__bf1027Busy = log;
  const find = (): Element | undefined => [...document.querySelectorAll('button')].find(button => button.textContent?.trim() === 'Play here instead');
  const button = find();
  if (!button) return;
  log.push(button.getAttribute('aria-busy'));
  new MutationObserver(() => { log.push(button.getAttribute('aria-busy')); })
    .observe(button, { attributes: true, attributeFilter: ['aria-busy'] });
});

const readBusy = (page: Page): Promise<(string | null)[]> => page.evaluate(
  () => (window as unknown as { __bf1027Busy: (string | null)[] }).__bf1027Busy,
);

// The capabilities the isolation blocked on each page named (read while the page is open).
async function blockedOn(...open: Page[]): Promise<Record<string, string[]>> {
  const blocked: Record<string, string[]> = {};
  for (const page of open) {
    blocked[page === pageA ? 'A' : 'B'] = await page.evaluate(
      () => (window as unknown as AppWindow).__issue1369.blockedCapabilities,
    );
  }
  return blocked;
}

// The report-only values, one report line per test and its file beside the test's output.
async function publish(
  testInfo: TestInfo, browser: Browser, name: string, blockedCapabilities: Record<string, string[]>,
  measurement: Record<string, unknown>,
): Promise<void> {
  const chromium = browser.version();
  const deniedMedia = isolation.deniedHttp.filter(entry => MEDIA_READ.test(entry.key)).length;
  const unmatched = posts.filter(post => !pushed.includes(post.text));
  await reportOnly(testInfo, 'chromium-version', chromium);
  await reportOnly(testInfo, 'blocked capabilities', JSON.stringify(blockedCapabilities));
  await reportOnly(testInfo, 'denied media requests', String(deniedMedia));
  await reportOnly(testInfo, 'TTS POSTs matching no pushed message', JSON.stringify(unmatched));
  const all = { chromium, blockedCapabilities, deniedMedia, unmatched, posts, ...measurement };
  await attachJson(testInfo, 'measurement', all);
  console.log(`BF1027 ${name} ${JSON.stringify(all)}`);
}

test('C1 one player, then handoff: a reply is synthesized once, by the tab that plays; when it closes the waiting tab plays the next', async ({ browser }, testInfo) => {
  test.setTimeout(150_000);
  await openPair();
  await expect.poll(() => lockState(pageA), { message: 'one tab holds the call lock and one waits for it' }).toEqual({ held: 1, pending: 1 });

  const first = push(R1);
  await reachedAndSettled(first, pageA, pageB);
  expect(postsOf(R1), 'R1 is synthesized once, by A').toEqual([{ page: 'A', text: R1 }]);
  const lockedAfterR1 = await lockState(pageA);
  const blocked = await blockedOn(pageA, pageB);

  await pageA.close();
  await expect(playHere(pageB), 'within 5 s of A closing, B has no button').toHaveCount(0, { timeout: HANDOFF_WITHIN_MS });
  await expect(notice(pageB), 'within 5 s of A closing, B says nothing').toHaveText('', { timeout: HANDOFF_WITHIN_MS });

  const second = push(R2);
  await reachedAndSettled(second, pageB);
  expect(postsOf(R2), 'R2 is synthesized once, by B').toEqual([{ page: 'B', text: R2 }]);
  expect(posts.filter(post => post.page === 'B' && post.text === R1), 'B never speaks R1, which it only showed').toEqual([]);
  await publish(testInfo, browser, 'C1', blocked, { lockedAfterR1, lockedAfterHandoff: await lockState(pageB) });
});

test('C2 a stale tab reconnects and the Captain takes the call: Play here instead moves the call and keeps focus on the call audio control', async ({ browser }, testInfo) => {
  test.setTimeout(150_000);
  await openPair();

  // B's event socket drops and returns under a new stream generation, as after a vessel restart: the third snapshot of the run.
  const stale = eventSockets.find(entry => entry.index === 1);
  expect(stale, 'B has an event socket to drop').toBeDefined();
  stale!.open = false;
  await stale!.socket.close({ code: 1012, reason: 'vessel restart' });
  await expect.poll(() => isolation.snapshots.length, { message: 'the third state snapshot', timeout: 20_000 }).toBe(3);
  await expect.poll(
    () => pageB.evaluate(() => (window as unknown as AppWindow).__store.getState().liveGeneration),
    { message: 'B took the new stream generation' },
  ).toBe(GENERATION_B);

  const third = push(R3);
  await reachedAndSettled(third, pageA, pageB);
  expect(postsOf(R3), 'R3 is synthesized once, by A').toEqual([{ page: 'A', text: R3 }]);
  await expect(notice(pageB), 'B still says the call plays in another tab').toHaveText(NOTICE);
  await expect(playHere(pageB), 'B still offers to take it').toBeVisible();

  // The Captain's key press in B.
  await pageB.bringToFront();
  await playHere(pageB).focus();
  await expect(playHere(pageB), 'the button holds focus before the press').toBeFocused();
  await watchBusy(pageB);
  await pageB.keyboard.press('Enter');
  await expect(playHere(pageB), 'B plays: the button is gone').toHaveCount(0);
  const landing = await sampleFocus(pageB);
  const resample = await sampleFocus(pageB);
  expect(landing, 'focus lands on the call audio control').toBe(OUTPUT_TOGGLE_LABEL);
  expect(resample, 'focus is unchanged after a double animation frame').toBe(OUTPUT_TOGGLE_LABEL);
  await expect(notice(pageB), 'B plays: its status is empty').toHaveText('');
  await expect(notice(pageA), 'A now says the call plays in another tab').toHaveText(NOTICE);
  await expect(playHere(pageA), 'A offers to take it back').toBeVisible();
  const busy = await readBusy(pageB);

  const fourth = push(R4);
  await reachedAndSettled(fourth, pageA, pageB);
  expect(postsOf(R4), 'R4 is synthesized once, by B').toEqual([{ page: 'B', text: R4 }]);
  expect(posts.filter(post => post.page === 'B' && post.text === R3), 'B never speaks R3, which it only showed').toEqual([]);
  await publish(testInfo, browser, 'C2', await blockedOn(pageA, pageB), {
    landing, resample, ariaBusyDuringClaim: busy, lockedAfterClaim: await lockState(pageB),
  });
  await reportOnly(testInfo, 'aria-busy of Play here instead during the claim', JSON.stringify(busy));
});

test('C3 a tab open before the call starts learns it: the other tab waits, shows the notice, and speaks nothing; ending it clears both', async ({ browser }, testInfo) => {
  test.setTimeout(150_000);
  threadLive = false;
  allowedWrites.add(PATCH_THREAD);
  allowedWrites.add(CHAT_POST);
  await openChat(pageA);
  await openChat(pageB);
  await expect(notice(pageA), 'a view whose call is not live has no status region (A)').toHaveCount(0);
  await expect(notice(pageB), 'a view whose call is not live has no status region (B)').toHaveCount(0);
  expect(await lockState(pageA), 'nothing holds or waits for the call lock before the call starts').toEqual({ held: 0, pending: 0 });

  const pressed = Date.now();
  await pageA.getByTestId('call-start').click();
  await pageA.getByTestId('call-audio').click();
  await expect.poll(() => patches.length, { message: 'Start call made one PATCH' }).toBe(1);
  expect(patches, 'the PATCH is A\'s, and it starts the call').toEqual([{ page: 'A', live: true }]);
  await expect(notice(pageA), 'A plays: its status is present and empty').toHaveText('');
  await expect(notice(pageB), 'within 5 s of the press, B says the call plays in another tab').toHaveText(NOTICE, { timeout: HANDOFF_WITHIN_MS });
  await expect(playHere(pageB), 'within 5 s of the press, B offers to take the call').toBeVisible({ timeout: HANDOFF_WITHIN_MS });
  const sawNoticeAfterMs = Date.now() - pressed;
  await expect.poll(() => lockState(pageA), { message: 'A holds the call lock and B waits for it' }).toEqual({ held: 1, pending: 1 });

  await expect.poll(() => chats.length, { message: 'Start call made one greeting request' }).toBe(1);
  expect(chats[0].page, 'the greeting request is A\'s').toBe('A');
  expect(chats[0].body, 'the greeting request is the system trigger').toMatchObject({ system_trigger: true });
  const greeting = push(GREETING);
  await reachedAndSettled(greeting, pageA, pageB);
  expect(postsOf(GREETING), 'the greeting is synthesized once, by A').toEqual([{ page: 'A', text: GREETING }]);
  const blocked = await blockedOn(pageA, pageB);

  await pageB.getByTestId('call-end').click();
  await expect.poll(() => patches.length, { message: 'End call made a second PATCH' }).toBe(2);
  expect(patches[1], 'the second PATCH is B\'s, and it ends the call').toEqual({ page: 'B', live: false });
  await expect(notice(pageA), 'within 5 s of the end, A has no status region').toHaveCount(0, { timeout: HANDOFF_WITHIN_MS });
  await expect(notice(pageB), 'within 5 s of the end, B has no status region').toHaveCount(0, { timeout: HANDOFF_WITHIN_MS });
  await expect(pageA.getByTestId('call-start'), 'within 5 s of the end, A offers Start call').toBeVisible({ timeout: HANDOFF_WITHIN_MS });
  await expect.poll(() => lockState(pageA), { message: 'the call lock is released' }).toEqual({ held: 0, pending: 0 });
  await publish(testInfo, browser, 'C3', blocked, { patches, chats, sawNoticeAfterMs });
  await reportOnly(testInfo, 'ms from the press on A to B showing the notice', String(sawNoticeAfterMs));
});

test('C4 losing the call silences what was admitted: a reply queued behind a playing one is dropped when the call moves', async ({ browser }, testInfo) => {
  test.setTimeout(150_000);
  allowedWrites.add(TTS_PLAYBACK);
  await openPair();

  const fifth = push(R5);
  await reachedAndSettled(fifth, pageA, pageB);
  expect(postsOf(R5), 'R5 is synthesized once, by A').toEqual([{ page: 'A', text: R5 }]);
  const t0 = postAt[R5];
  expect(t0, 'the time of the R5 synthesis is known').toBeGreaterThan(0);

  const sixth = push(R6);
  await reachedAndSettled(sixth, pageA, pageB);
  expect(postsOf(R6), 'R6 waits behind R5 on A and is not synthesized yet').toEqual([]);

  await playHere(pageB).click();
  await expect(notice(pageA), 'within 5 s, A says the call plays in another tab').toHaveText(NOTICE, { timeout: HANDOFF_WITHIN_MS });
  await expect(playHere(pageA), 'within 5 s, A offers to take it back').toBeVisible({ timeout: HANDOFF_WITHIN_MS });
  await expect(notice(pageB), 'within 5 s, B plays: its status is empty').toHaveText('', { timeout: HANDOFF_WITHIN_MS });

  // R5's join timer on A is 45 s: a queued R6 that survived the loss is dispatched when it ends.
  await pageB.waitForTimeout(Math.max(0, t0 + 50_000 - Date.now()));
  const sixthPosts = postsOf(R6);
  const r6Seconds = postAt[R6] === undefined ? 'never' : String((postAt[R6] - t0) / 1000);
  await reportOnly(testInfo, 'seconds from the R5 POST to the R6 POST', r6Seconds);
  expect(sixthPosts, `A lost the call, so it never synthesizes R6 (R6 arrived ${r6Seconds} s after R5)`).toEqual([]);

  const seventh = push(R7);
  await reachedAndSettled(seventh, pageA, pageB);
  expect(postsOf(R7), 'R7 is synthesized once, by B').toEqual([{ page: 'B', text: R7 }]);
  await publish(testInfo, browser, 'C4', await blockedOn(pageA, pageB), { r6Seconds, lockedAfterClaim: await lockState(pageB) });
});
