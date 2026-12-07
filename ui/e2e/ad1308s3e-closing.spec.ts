import { test, expect, type Locator, type Page, type TestInfo, type WebSocketRoute } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  mkAgent, mkThread, installIssue1369Isolation,
  type Issue1369IsolationEvidence, type Issue1369IsolationOptions, type ThreadFixture,
} from './_helpers';

/* AD-1308 slice 3e, the browser spec: the closing cut (#1363; #2034 F141, F142)
 *
 * R0 is the premise measure of M1: it ran against the unchanged base production code (M1 to M3 change no production file under `ui/src`), with the
 * helper's two new options in place (S3e-D7). It measures the group-room scenario only; R2's waiting link and R3's Ward Room carry
 * their own premise assertions. A group room is opened from its link
 * (`#desktop&view=room&thread=room-ab`), its composer takes an unsent draft and focus, and the routed `/ws/events` socket is closed
 * with code 1012. The helper gives the first connection the 3d generation and every later one a second generation (`GEN_B`: the first
 * with its last digit changed to 7). R0 records, before the drop and after the reconnect, the composer's locator, the open room's pair
 * (`activeProfileAgent`, `activeProfileThreadId`), the address, `liveRepairEpoch` and how many times the room's messages were read; and,
 * from the close, when the second connection came, whether `connected` turned false and "Connection lost — reconnecting..." showed,
 * and whether the composer still holds the draft and is the active element. It then asserts that the drop was observed, the second
 * connection came within 10 s, `liveGeneration` is `GEN_B`, the pair, the address, the draft and the focus are unchanged, and the
 * read count rose. It stays as the measurement: a clause that fails is a finding, not a test to loosen.
 * R1 to R3 assert what R0 measured, through the same drop and the same reconnect, from state read after the second connection's snapshot
 * (`liveGeneration` is `GEN_B`), never before it; the exception is R2's waiting-phase reads, taken on the first connection by design. R1: the open room keeps its region, its address, its pair, its draft and its focus, and its
 * messages are read again. R2: the first connection is given no snapshot, so a crew link (`#desktop&view=crew&agent=alpha`) waits with an empty
 * roster, and opens Alpha's room when the second connection's snapshot brings the roster, the address keeping the link throughout. R3: the Ward
 * Room, opened by `#desktop&view=wardroom`, is still open with focus inside it.
 * Every test of this file ends with no denied read of a thread (`GET /api/threads/...`): a thread read is fixtured or the test
 * fails, and with no gap in the connection indexes the helper routed.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2-host.spec.ts): it answers a request
 * from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` (and `eventSnapshot` and `onEventSocket` choose each connection's generation and
 * hand the test its socket) and the HMR socket a synthetic `connected` frame, and denies everything else. Each test ends
 * with `escapedHttp`, `escapedSockets` and `browserErrors` empty.
 * Run only with playwright.ad1308s3e.config.ts (port 5213, no proxy).
 *
 * A `beforeAll` warm-up loads the app once, with no backend, and waits for Vite to publish its optimized
 * dependencies: the helper denies a dependency file not yet on disk, which fails a cold tree's first test. */

const generation = '13080000000000000006000000000006';
// The reconnect's generation: the first with its last digit changed to 7 (32 lowercase hex digits, as the store requires).
const GEN_B = `${generation.slice(0, -1)}7`;
const alpha = mkAgent('alpha', 'Alpha', 'science');
const beta = mkAgent('beta', 'Beta');

const AT = 1_700_000_000;
const roomAB = mkThread('room-ab', 'Alpha, Beta', ['captain', 'alpha', 'beta'], { created_at: AT, last_active_at: AT });

const FOUND = '/api/threads/room-ab';
const READS_KEY = `GET ${FOUND}/messages?limit=200`;

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
  activeProfileAgent: string | null;
  activeProfileThreadId: string | null;
  wardRoomOpen: boolean;
  liveGeneration: string | null;
  liveRepairEpoch: number;
}

interface AppWindow extends Window {
  __store: {
    getState: () => AppState;
  };
}

function assetPaths(): Set<string> {
  const paths = new Set(['/', '/@vite/client', '/@react-refresh', '/node_modules/vite/dist/client/env.mjs']);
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
  if (!baseURL) throw new Error('The isolated ad1308s3e config must supply baseURL');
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

// Exact keys only. The first six answer the reads the app makes on `/#desktop` before any place is open (3d's spec took them from 3c's
// L0 isolation record, with the answers 3c's table gives them). The last six are 3d's room entries: the thread `room-ab`, the room list
// (`listed`), the room summaries, the messages of `room-ab` (every thread read of this file is a fixture), and the Ward Room's channels
// and unread counts (empty answers, which render nothing). Every other read stays denied and is attached report-only.
let listed: ThreadFixture[] = [];

function fixtures(): Issue1369IsolationOptions['fixtures'] {
  const answer = (body: unknown) => () => body;
  return new Map<string, () => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    ['GET /api/hearing/state', answer({ agents: [], input: null })],
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/capability-requests/actionable', answer({ view: 'actionable', requests: [] })],
    ['GET /api/skill-requests?status=pending', answer({ requests: [] })],
    ['GET /api/wardroom/dms', answer([])],
    [`GET ${FOUND}`, answer(roomAB)],
    ['GET /api/threads?include_archived=false&limit=100', () => ({ threads: listed })],
    ['GET /api/threads/summaries', answer({ summaries: {} })],
    [READS_KEY, answer({ thread_id: 'room-ab', messages: [] })],
    ['GET /api/wardroom/channels', answer({ channels: [] })],
    ['GET /api/wardroom/notifications?agent_id=captain', answer({ unread: {} })],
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
// Each routed `/ws/events` socket by connection index, and when (in this process) the helper routed it.
let sockets: WebSocketRoute[] = [];
let connectedAt: number[] = [];

// The generation each `/ws/events` connection is given in its snapshot, or null for none: the first connection gets the 3d generation
// and every later one GEN_B (R0's plan, which beforeEach restores). A test may replace it before it navigates.
type SnapshotPlan = (index: number) => string | null;
const FIRST_THEN_B: SnapshotPlan = index => (index === 0 ? generation : GEN_B);
const NONE_THEN_B: SnapshotPlan = index => (index === 0 ? null : GEN_B);
let snapshotPlan: SnapshotPlan = FIRST_THEN_B;

// `page` is requested first so its blank document exists before the init scripts are registered:
// they read localStorage, which a blank document denies.
test.beforeEach(async ({ page: _page, context, baseURL }) => {
  if (!baseURL) throw new Error('The isolated ad1308s3e config must supply baseURL');
  listed = [];
  sockets = [];
  connectedAt = [];
  snapshotPlan = FIRST_THEN_B;
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [alpha, beta], generation, assetPaths, fixtures: fixtures(),
    eventSnapshot: index => snapshotPlan(index),
    onEventSocket: (socket, index) => { sockets[index] = socket; connectedAt[index] = Date.now(); },
  });
  // The welcome card covers the whole window on a first visit; every test starts as a returning user.
  await context.addInitScript(() => localStorage.setItem('hxi_seen_intro', 'true'));
});

test.afterEach(async ({}, testInfo) => {
  const deniedKeys = isolation.deniedHttp.map(entry => entry.key);
  await attachJson(testInfo, 'isolation', {
    deniedHttp: deniedKeys,
    deniedSockets: isolation.deniedSockets,
    deliveries: isolation.deliveries.map(delivery => delivery.key),
  });
  await reportOnly(testInfo, 'denied reads', deniedKeys.length === 0 ? '(none)' : deniedKeys.join(' | '));
  expect(isolation.escapedHttp).toEqual([]);
  expect(isolation.escapedSockets).toEqual([]);
  expect(isolation.browserErrors).toEqual([]);
  // Read again, not from `deniedKeys`: a read can be denied while the attachments above are being written.
  expect(isolation.deniedHttp.map(entry => entry.key).filter(key => key.startsWith('GET /api/threads/'))).toEqual([]);
  // A connection index below `sockets.length` that no socket filled would be a hole: a connection the helper never routed.
  expect(Array.from(sockets, socket => socket !== undefined), 'every connection index was routed').not.toContain(false);
});

const rosterHolds = (page: Page, agentId: string) => page.evaluate(
  id => (window as unknown as AppWindow).__store.getState().agents.has(id), agentId,
);

async function waitForApp(page: Page): Promise<void> {
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  await expect.poll(() => rosterHolds(page, 'alpha')).toBe(true);
}

async function openApp(page: Page): Promise<void> {
  await page.goto('/#desktop');
  await waitForApp(page);
}

const GROUP_TITLE = 'Alpha, Beta';
const ROOM_LINK = '/#desktop&view=room&thread=room-ab';
const ROOM_HASH = '#desktop&view=room&thread=room-ab';
const DRAFT = 'draft before the drop';
// What CognitiveCanvas shows while `connected` is false (an em dash after "lost").
const DROP_NOTICE = 'Connection lost \u2014 reconnecting...';
// The client waits 1 s before its first reconnect (useWebSocket.ts); the waits below allow ten times that.
const RECONNECT_BUDGET_MS = 10_000;
const SETTLE_MS = 2000;
const SAMPLE_MS = 25;

const groupRoom = (page: Page): Locator => page.getByRole('region', { name: GROUP_TITLE, exact: true });
const composerOf = (room: Locator): Locator => room.getByPlaceholder('Message...', { exact: true });

// Everything R0 records about the open room at one moment.
interface Observed {
  activeProfileAgent: string | null;
  activeProfileThreadId: string | null;
  hash: string;
  liveRepairEpoch: number;
  liveGeneration: string | null;
  connected: boolean;
  reads: number;
  roomVisible: boolean;
  composerPresent: boolean;
  composerValue: string | null;
  composerFocused: boolean;
}

async function observe(page: Page, room: Locator, composer: Locator): Promise<Observed> {
  const store = await page.evaluate(() => {
    const state = (window as unknown as AppWindow).__store.getState();
    return {
      activeProfileAgent: state.activeProfileAgent,
      activeProfileThreadId: state.activeProfileThreadId,
      hash: location.hash,
      liveRepairEpoch: state.liveRepairEpoch,
      liveGeneration: state.liveGeneration,
      connected: state.connected,
    };
  });
  const composerPresent = (await composer.count()) > 0;
  const field = composerPresent
    ? await composer.evaluate(el => ({ value: (el as HTMLInputElement).value, focused: el === document.activeElement }), undefined, { timeout: 2000 })
    : { value: null, focused: false };
  return {
    ...store,
    reads: isolation.deliveries.filter(entry => entry.key === READS_KEY).length,
    roomVisible: await room.isVisible(),
    composerPresent,
    composerValue: field.value,
    composerFocused: field.focused,
  };
}

test('premise: a 1012 close reconnects in about a second, and the room, its draft, its focus and its address survive', async ({ page }, testInfo) => {
  listed = [roomAB];
  expect(GEN_B, 'the second generation has the shape the store accepts').toMatch(/^[0-9a-f]{32}$/);
  expect(GEN_B, 'the second generation is not the first').not.toBe(generation);

  await page.goto(ROOM_LINK);
  await waitForApp(page);
  const room = groupRoom(page);
  await expect(room, 'the group room rendered from its link').toBeVisible();
  const composer = composerOf(room);
  await expect(composer, 'the room has one composer').toHaveCount(1);
  await composer.focus();
  await page.keyboard.type(DRAFT);
  await expect(composer, 'the composer took the draft').toHaveValue(DRAFT);
  await expect(composer, 'the composer has focus').toBeFocused();
  expect(sockets.length, 'one event socket is open before the drop').toBe(1);

  const before = await observe(page, room, composer);
  const closedAt = Date.now();
  await sockets[0].close({ code: 1012, reason: 'AD-1308 S3e reconnect' });

  // The drop lasts about a second, so it is sampled every 25 ms from the close until the client is connected to a second socket.
  const dropNotice = page.getByText(DROP_NOTICE);
  let connectedFalseMs: number | null = null;
  let noticeVisibleMs: number | null = null;
  const deadline = closedAt + RECONNECT_BUDGET_MS;
  while (Date.now() < deadline) {
    const connected = await page.evaluate(() => (window as unknown as AppWindow).__store.getState().connected);
    if (!connected && connectedFalseMs === null) connectedFalseMs = Date.now() - closedAt;
    if (noticeVisibleMs === null && await dropNotice.isVisible()) noticeVisibleMs = Date.now() - closedAt;
    if (connected && sockets.length >= 2) break;
    await page.waitForTimeout(SAMPLE_MS);
  }
  const secondConnectionMs = sockets.length >= 2 ? connectedAt[1] - closedAt : null;

  let liveGenerationMs: number | null = null;
  if (sockets.length >= 2) {
    const generationDeadline = Date.now() + RECONNECT_BUDGET_MS;
    while (Date.now() < generationDeadline) {
      const live = await page.evaluate(() => (window as unknown as AppWindow).__store.getState().liveGeneration);
      if (live === GEN_B) {
        liveGenerationMs = Date.now() - closedAt;
        break;
      }
      await page.waitForTimeout(SAMPLE_MS);
    }
  }
  const atGeneration = await observe(page, room, composer);
  await page.waitForTimeout(SETTLE_MS);
  const after = await observe(page, room, composer);

  const holds = {
    premiseRoomOpen: before.activeProfileThreadId === 'room-ab' && before.hash === ROOM_HASH,
    dropObserved: connectedFalseMs !== null && noticeVisibleMs !== null,
    secondConnectionWithin10s: secondConnectionMs !== null && secondConnectionMs <= RECONNECT_BUDGET_MS,
    liveGenerationIsSecond: after.liveGeneration === GEN_B,
    pairKept: after.activeProfileAgent === before.activeProfileAgent
      && after.activeProfileThreadId === before.activeProfileThreadId,
    addressKept: after.hash === before.hash,
    draftKept: after.composerValue === DRAFT,
    focusKept: after.composerFocused,
    readCountRose: after.reads > before.reads,
  };
  const record = {
    project: testInfo.project.name,
    composer: composer.toString(),
    generations: { first: generation, second: GEN_B },
    before,
    connectedFalseMs,
    noticeVisibleMs,
    secondConnectionMs,
    liveGenerationMs,
    atGeneration,
    after,
    sockets: sockets.length,
    holds,
  };
  await attachJson(testInfo, `r0-${testInfo.project.name}`, record);
  console.log(`R0 ${testInfo.project.name}: ${JSON.stringify(record)}`);

  for (const [clause, held] of Object.entries(holds)) expect.soft(held, `R0 clause ${clause}`).toBe(true);
});

// The drop of every reconnect test, as R0 drops: the first event socket is closed with 1012, as a server that restarts closes it.
const DROP = { code: 1012, reason: 'AD-1308 S3e reconnect' };
const CREW_LINK = '/#desktop&view=crew&agent=alpha';
const CREW_HASH = '#desktop&view=crew&agent=alpha';
const WARDROOM_HASH = '#desktop&view=wardroom';
// How long R2 watches the empty roster before it drops the socket.
const WAITING_MS = 1000;
// A drop lasts about a second, so a wait for the reconnect that sampled fewer times than this did not watch it.
const MIN_SAMPLES = 10;

const anyRoom = (page: Page): Locator => page.getByRole('region', { name: /^(?:Alpha|Beta|Alpha, Beta)$/ });
const crewRoom = (page: Page): Locator => page.getByRole('region', { name: 'Alpha', exact: true });
const wardRoomPanel = (page: Page): Locator => page.getByTestId('wardroom-panel');
const messageReads = (): number => isolation.deliveries.filter(entry => entry.key === READS_KEY).length;
const focusIn = (container: Locator): Promise<boolean> => container.evaluate(el => el.contains(document.activeElement));
const addressOf = (page: Page): Promise<string> => page.evaluate(() => location.hash);
const activeElement = (page: Page): Promise<string> => page.evaluate(() => {
  const el = document.activeElement;
  return el === null ? '(none)' : `${el.tagName.toLowerCase()}${el.id ? `#${el.id}` : ''}[${el.getAttribute('data-testid') ?? el.getAttribute('aria-label') ?? ''}]`;
});

const storeState = (page: Page) => page.evaluate(() => {
  const state = (window as unknown as AppWindow).__store.getState();
  return {
    connected: state.connected,
    roster: state.agents.size,
    activeProfileAgent: state.activeProfileAgent,
    activeProfileThreadId: state.activeProfileThreadId,
    wardRoomOpen: state.wardRoomOpen,
    liveGeneration: state.liveGeneration,
    liveRepairEpoch: state.liveRepairEpoch,
    hash: location.hash,
  };
});

// Polls `check` every SAMPLE_MS for up to `budgetMs`: the time it took to hold, or null when it never did.
async function waitFor(page: Page, check: () => Promise<boolean>, budgetMs = RECONNECT_BUDGET_MS): Promise<number | null> {
  const startedAt = Date.now();
  while (Date.now() - startedAt < budgetMs) {
    if (await check()) return Date.now() - startedAt;
    await page.waitForTimeout(SAMPLE_MS);
  }
  return null;
}

// Returns once the count of delivered reads of the room's messages has not moved for 150 ms, so a read still arriving from the room's
// opening is not counted as the reconnect's. Throws when the count was still changing after 3 s (20 intervals of 150 ms).
async function settleReads(page: Page): Promise<void> {
  let last = messageReads();
  for (let attempt = 0; attempt < 20; attempt += 1) {
    await page.waitForTimeout(150);
    const now = messageReads();
    if (now === last) return;
    last = now;
  }
  throw new Error("the room's message reads were still changing after the 3 s bound");
}

interface Reconnect {
  closedAt: number;
  connectedFalseMs: number | null;
  secondConnectionMs: number | null;
  liveGenerationMs: number | null;
  samples: number;
}

// Closes the first event socket, then samples every SAMPLE_MS until the client is connected to a second socket and holds the second
// generation (RECONNECT_BUDGET_MS for each). `onSample` runs once per sample, so a test can watch what must hold throughout the drop.
async function dropAndReconnect(page: Page, onSample?: (elapsedMs: number) => Promise<void>): Promise<Reconnect> {
  const closedAt = Date.now();
  await sockets[0].close(DROP);
  let connectedFalseMs: number | null = null;
  let liveGenerationMs: number | null = null;
  let samples = 0;
  const sample = async (): Promise<{ connected: boolean; live: string | null }> => {
    const state = await page.evaluate(() => {
      const { connected, liveGeneration } = (window as unknown as AppWindow).__store.getState();
      return { connected, live: liveGeneration };
    });
    if (!state.connected && connectedFalseMs === null) connectedFalseMs = Date.now() - closedAt;
    await onSample?.(Date.now() - closedAt);
    samples += 1;
    return state;
  };
  const deadline = closedAt + RECONNECT_BUDGET_MS;
  while (Date.now() < deadline) {
    const { connected } = await sample();
    if (connected && sockets.length >= 2) break;
    await page.waitForTimeout(SAMPLE_MS);
  }
  const secondConnectionMs = sockets.length >= 2 ? connectedAt[1] - closedAt : null;
  if (sockets.length >= 2) {
    const generationDeadline = Date.now() + RECONNECT_BUDGET_MS;
    while (Date.now() < generationDeadline) {
      const { live } = await sample();
      if (live === GEN_B) {
        liveGenerationMs = Date.now() - closedAt;
        break;
      }
      await page.waitForTimeout(SAMPLE_MS);
    }
  }
  return { closedAt, connectedFalseMs, secondConnectionMs, liveGenerationMs, samples };
}

// The scenario ran: the drop was seen, a second connection came and the client took its generation. Without it an "unchanged" clause shows nothing.
function expectReconnected(dropped: Reconnect): void {
  expect(dropped.connectedFalseMs, 'the drop was observed: connected turned false').not.toBeNull();
  expect(
    dropped.secondConnectionMs !== null && dropped.secondConnectionMs <= RECONNECT_BUDGET_MS,
    'a second connection came within 10 s',
  ).toBe(true);
  expect(dropped.liveGenerationMs, 'liveGeneration became the second generation within 10 s').not.toBeNull();
  expect(dropped.samples, 'the reconnect was sampled').toBeGreaterThanOrEqual(MIN_SAMPLES);
}

// Each clause is its own soft assertion, so a failing run reports all of them beside the record.
function expectClauses(label: string, holds: Record<string, boolean>): void {
  for (const [clause, held] of Object.entries(holds)) expect.soft(held, `${label} clause ${clause}`).toBe(true);
}

test('an open room keeps its address, its draft and its focus through a drop and reconnect, and its transcript is read again', async ({ page }, testInfo) => {
  listed = [roomAB];
  await page.goto(ROOM_LINK);
  await waitForApp(page);
  const room = groupRoom(page);
  await expect(room, 'the group room rendered from its link').toBeVisible();
  const composer = composerOf(room);
  await expect(composer, 'the room has one composer').toHaveCount(1);
  await composer.focus();
  await page.keyboard.type(DRAFT);
  await expect(composer, 'the composer took the draft').toHaveValue(DRAFT);
  await expect(composer, 'the composer has focus').toBeFocused();
  expect(sockets.length, 'one event socket is open before the drop').toBe(1);
  await settleReads(page);

  const before = await observe(page, room, composer);
  expect(before.activeProfileThreadId, 'the open room is room-ab').toBe('room-ab');
  expect(before.activeProfileAgent, 'the open room has a host').not.toBeNull();
  expect(before.hash, 'the address names the room').toBe(ROOM_HASH);
  expect(before.reads, "the room's messages were read before the drop").toBeGreaterThan(0);

  const hidden: number[] = [];
  const moved: string[] = [];
  // [ms from the close, delivered reads] at each change, to set against liveGenerationMs.
  const readsSeen: Array<[number, number]> = [[0, before.reads]];
  const dropped = await dropAndReconnect(page, async elapsedMs => {
    if (!(await room.isVisible())) hidden.push(elapsedMs);
    const hash = await addressOf(page);
    if (hash !== ROOM_HASH) moved.push(`${hash} at ${elapsedMs} ms`);
    const reads = messageReads();
    if (reads !== readsSeen[readsSeen.length - 1][1]) readsSeen.push([elapsedMs, reads]);
  });
  // The second snapshot is in (liveGeneration is the second generation), so the reads are counted against the one that completes under it.
  const readsAtGeneration = messageReads();
  const readsRoseMs = await waitFor(page, async () => messageReads() > before.reads);
  await page.waitForTimeout(SETTLE_MS);
  const after = await observe(page, room, composer);

  const holds = {
    roomVisibleThroughout: hidden.length === 0 && after.roomVisible,
    addressKeptThroughout: moved.length === 0 && after.hash === ROOM_HASH,
    pairKept: after.activeProfileAgent === before.activeProfileAgent && after.activeProfileThreadId === 'room-ab',
    draftKept: after.composerValue === DRAFT,
    focusKept: after.composerFocused,
    readCountRose: readsRoseMs !== null && after.reads > before.reads,
  };
  const record = {
    project: testInfo.project.name,
    composer: composer.toString(),
    host: before.activeProfileAgent,
    before,
    connectedFalseMs: dropped.connectedFalseMs,
    secondConnectionMs: dropped.secondConnectionMs,
    liveGenerationMs: dropped.liveGenerationMs,
    samples: dropped.samples,
    hidden,
    moved,
    readsBefore: before.reads,
    readsSeen,
    readsAtGeneration,
    readsRoseMs,
    readsAfter: after.reads,
    after,
    holds,
  };
  await attachJson(testInfo, `r1-${testInfo.project.name}`, record);
  console.log(`R1 ${testInfo.project.name}: ${JSON.stringify(record)}`);

  expectReconnected(dropped);
  expectClauses('R1', holds);
});

test("a crew link that is still waiting opens when the reconnect's snapshot brings the roster", async ({ page }, testInfo) => {
  snapshotPlan = NONE_THEN_B;
  await page.goto(CREW_LINK);
  await expect.poll(() => sockets.length, { message: 'the first event socket was opened', timeout: 45_000 }).toBe(1);

  // For a second the first connection gives no snapshot: the roster stays empty, no room opens and the link stays in the address.
  const early: string[] = [];
  let earlySamples = 0;
  const earlyUntil = Date.now() + WAITING_MS;
  while (Date.now() < earlyUntil) {
    const state = await storeState(page);
    earlySamples += 1;
    if (state.roster !== 0) early.push(`the roster held ${state.roster}`);
    if (state.activeProfileAgent !== null) early.push(`the open room was ${state.activeProfileAgent}`);
    if (state.hash !== CREW_HASH) early.push(`the address was ${state.hash}`);
    if (await anyRoom(page).count() > 0) early.push('a room region was on the page');
    await page.waitForTimeout(SAMPLE_MS);
  }
  const waiting = await storeState(page);

  const moved: string[] = [];
  const dropped = await dropAndReconnect(page, async elapsedMs => {
    const hash = await addressOf(page);
    if (hash !== CREW_HASH) moved.push(`${hash} at ${elapsedMs} ms`);
  });
  // The second snapshot is in (liveGeneration is the second generation): the roster is read from here.
  const agentOpenedMs = await waitFor(page, async () => (await storeState(page)).activeProfileAgent === 'alpha');
  const roomVisibleMs = await waitFor(page, () => crewRoom(page).isVisible());
  const after = await storeState(page);

  const holds = {
    firstSocketGaveNoSnapshot: waiting.connected && waiting.liveGeneration === null,
    waitedWithEmptyRoster: early.length === 0,
    addressKeptThroughout: moved.length === 0 && after.hash === CREW_HASH,
    roomOpenedWithTheRoster: after.roster > 0 && agentOpenedMs !== null && roomVisibleMs !== null && after.activeProfileAgent === 'alpha',
  };
  const record = {
    project: testInfo.project.name,
    waiting,
    earlySamples,
    early,
    connectedFalseMs: dropped.connectedFalseMs,
    secondConnectionMs: dropped.secondConnectionMs,
    liveGenerationMs: dropped.liveGenerationMs,
    samples: dropped.samples,
    moved,
    agentOpenedMs,
    roomVisibleMs,
    after,
    holds,
  };
  await attachJson(testInfo, `r2-${testInfo.project.name}`, record);
  console.log(`R2 ${testInfo.project.name}: ${JSON.stringify(record)}`);

  expect(earlySamples, 'the empty roster was watched').toBeGreaterThanOrEqual(MIN_SAMPLES);
  expectReconnected(dropped);
  expectClauses('R2', holds);
});

test('the Ward Room stays open with focus inside through a drop and reconnect', async ({ page }, testInfo) => {
  await openApp(page);
  const panel = wardRoomPanel(page);
  await expect(panel, 'the Ward Room is closed before the address opens it').toHaveAttribute('inert', '');
  await page.evaluate(hash => { location.hash = hash; }, WARDROOM_HASH);
  await expect(panel, 'the address opened the Ward Room').not.toHaveAttribute('inert');
  await expect(panel, 'the Ward Room is visible').toBeVisible();
  const focusedMs = await waitFor(page, () => focusIn(panel));
  expect(focusedMs, 'focus is inside the Ward Room before the drop').not.toBeNull();
  expect(sockets.length, 'one event socket is open before the drop').toBe(1);

  const observeWardRoom = async () => ({
    ...(await storeState(page)),
    panelVisible: await panel.isVisible(),
    panelInert: await panel.getAttribute('inert'),
    focusInside: await focusIn(panel),
    active: await activeElement(page),
  });
  const before = await observeWardRoom();
  expect(before.wardRoomOpen, 'the store has the Ward Room open before the drop').toBe(true);

  const dropped = await dropAndReconnect(page);
  await page.waitForTimeout(SETTLE_MS);
  const after = await observeWardRoom();

  const holds = {
    wardRoomOpen: after.wardRoomOpen,
    panelVisible: after.panelVisible && after.panelInert === null,
    focusInside: after.focusInside,
  };
  const record = {
    project: testInfo.project.name,
    focusedMs,
    before,
    connectedFalseMs: dropped.connectedFalseMs,
    secondConnectionMs: dropped.secondConnectionMs,
    liveGenerationMs: dropped.liveGenerationMs,
    samples: dropped.samples,
    after,
    holds,
  };
  await attachJson(testInfo, `r3-${testInfo.project.name}`, record);
  console.log(`R3 ${testInfo.project.name}: ${JSON.stringify(record)}`);

  expectReconnected(dropped);
  expectClauses('R3', holds);
});
