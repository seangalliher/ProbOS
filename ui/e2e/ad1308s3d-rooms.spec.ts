import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  mkAgent, mkThread, installIssue1369Isolation, fixtureStatus, fixtureAbort,
  type Issue1369IsolationEvidence, type Issue1369IsolationOptions, type ThreadFixture,
} from './_helpers';

/* AD-1308 slice 3d, the browser spec: rooms by identity (#1363; #2034 F29, F63, F65)
 *
 * L0 is the premise measure of M1, taken at the base `ui/src` before any 3d code exists (S3d-D11): a real `fetch` sees a fixture's
 * JSON (ok, status 200, the fixture's id), `fixtureStatus(404, ...)` (`ok === false`, status 404) and `fixtureAbort('connectionrefused')`
 * (a `TypeError`) as the thread read of 3d assumes, and an id that needs encoding (`a/b`, read as `a%2Fb`) reaches the fixture of its
 * own key; each outcome is reported, each read is a delivery and none is a denied read.
 * L1 opens a group room from Conversations and checks that the address names its thread, that Copy link copies `<origin>/#view=room&thread=<id>`,
 * and that a fresh document at that link opens the room again.
 * L2 loads a link to a thread the server answers 404 for: the link clears itself, nothing opens, and the thread is read once.
 * L3 loads a link whose thread read is refused: the link stays in the address, nothing opens, and the thread is read once.
 * L4 opens the Ward Room from the Communications station's action by keyboard, closes it with Escape (focus returns to the action where the Bridge
 * stays beside the Ward Room, at 800 px and above, and to the BRIDGE launcher below that, where the Bridge closed),
 * and opens it again from `#desktop&view=wardroom`.
 * L5 loads a room link in Compact: its conversation shows that thread, and neither the address nor the full App's room fields are written.
 * Every test of this file ends with no denied read of a thread (`GET /api/threads/...`): a thread read is fixtured or
 * the test fails, so a tri-state test cannot pass on an accidental denial.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2-host.spec.ts): it answers a request
 * from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything
 * else. Each test ends with `escapedHttp`, `escapedSockets` and `browserErrors` empty.
 * Run only with playwright.ad1308s3d.config.ts (port 5211, no proxy).
 *
 * A `beforeAll` warm-up loads the app once, with no backend, and waits for Vite to publish its optimized
 * dependencies: the helper denies a dependency file not yet on disk, which fails a cold tree's first test. */

const generation = '13080000000000000006000000000006';
const alpha = mkAgent('alpha', 'Alpha', 'science');
const beta = mkAgent('beta', 'Beta');

const AT = 1_700_000_000;
const roomAB = mkThread('room-ab', 'Alpha, Beta', ['captain', 'alpha', 'beta'], { created_at: AT, last_active_at: AT });
const slashRoom = mkThread('a/b', 'Slash room', ['captain', 'alpha', 'beta'], { created_at: AT, last_active_at: AT });

const FOUND = '/api/threads/room-ab';
const MISSING = '/api/threads/gone-room';
const REFUSED = '/api/threads/far-room';
// The encoded form of the id `a/b`, as `/api/threads/${encodeURIComponent(id)}` writes it.
const ENCODED = '/api/threads/a%2Fb';
const NOT_FOUND_BODY = { detail: 'Thread not found' };

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
  activeProfileAgent: string | null;
  activeProfileThreadId: string | null;
}

interface AppWindow extends Window {
  __store: {
    getState: () => AppState;
  };
  __marker?: number;
}

// What a page's `fetch` of one path did: it resolved (a status, `ok`, the body's `id` and `detail`) or it rejected (the error's name).
interface FetchOutcome {
  settled: 'resolved' | 'rejected';
  ok: boolean | null;
  status: number | null;
  id: string | null;
  detail: string | null;
  errorName: string | null;
  errorIsTypeError: boolean;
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
  if (!baseURL) throw new Error('The isolated ad1308s3d config must supply baseURL');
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

// Exact keys only. The first six answer the reads the app makes on `/#desktop` before any place is open (3c's L0 isolation
// record lists them as its deliveries; the three it leaves denied are `/api/system/extensions`, `/api/perception/budget` and
// `/api/config`), with the answers 3c's table gives them. The last four are the thread reads of L0: a found thread, a 404, a
// refused connection, and a found thread whose id needs encoding. The last five answer reads that a run of L1, L4 or L5 made
// and was denied (each was an entry of its `deniedHttp`): the room list, the room summaries and the messages of `room-ab`
// (every thread read of this file is a fixture), and the Ward Room's channels and unread counts (empty answers, which render
// nothing). The Bridge's and Compact's other reads stay denied and are attached report-only.
// What `GET /api/threads` answers now (3b's `threadsNow`): read when the request arrives. Only L1 lists a room, so Compact in
// L5 starts with no thread to fall back on.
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
    [`GET ${MISSING}`, answer(fixtureStatus(404, NOT_FOUND_BODY))],
    [`GET ${REFUSED}`, answer(fixtureAbort('connectionrefused'))],
    [`GET ${ENCODED}`, answer(slashRoom)],
    ['GET /api/threads?include_archived=false&limit=100', () => ({ threads: listed })],
    ['GET /api/threads/summaries', answer({ summaries: {} })],
    [`GET ${FOUND}/messages?limit=200`, answer({ thread_id: 'room-ab', messages: [] })],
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

// `page` is requested first so its blank document exists before the init scripts are registered:
// they read localStorage, which a blank document denies.
test.beforeEach(async ({ page: _page, context, baseURL }) => {
  if (!baseURL) throw new Error('The isolated ad1308s3d config must supply baseURL');
  listed = [];
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [alpha, beta], generation, assetPaths, fixtures: fixtures(),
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

// One real `fetch` per path, in order, from the page: what it resolved with, or what it rejected with.
async function fetchEach(page: Page, paths: string[]): Promise<Record<string, FetchOutcome>> {
  return page.evaluate(async (list: string[]) => {
    const outcomes: Record<string, FetchOutcome> = {};
    for (const path of list) {
      try {
        const response = await fetch(path);
        const body = (await response.json().catch(() => null)) as { id?: unknown; detail?: unknown } | null;
        const fields: { id?: unknown; detail?: unknown } = body ?? {};
        outcomes[path] = {
          settled: 'resolved',
          ok: response.ok,
          status: response.status,
          id: typeof fields.id === 'string' ? fields.id : null,
          detail: typeof fields.detail === 'string' ? fields.detail : null,
          errorName: null,
          errorIsTypeError: false,
        };
      } catch (error) {
        outcomes[path] = {
          settled: 'rejected',
          ok: null,
          status: null,
          id: null,
          detail: null,
          errorName: error instanceof Error ? error.name : String(error),
          errorIsTypeError: error instanceof TypeError,
        };
      }
    }
    return outcomes;
  }, paths);
}

const summarise = (path: string, outcome: FetchOutcome): string => outcome.settled === 'rejected'
  ? `${path} rejected with ${outcome.errorName}`
  : `${path} status ${outcome.status}, ok ${outcome.ok}, id ${outcome.id}`;

test('premise: the three fixture answers reach fetch as found, 404 and a refused connection', async ({ page }, testInfo) => {
  await openApp(page);
  const paths = [FOUND, MISSING, REFUSED, ENCODED];
  const outcomes = await fetchEach(page, paths);

  // Reported before the premise assertions, so a premise that does not hold still leaves its measurement.
  await attachJson(testInfo, `premise-${testInfo.project.name}`, paths.map(path => ({ path, ...outcomes[path] })));
  await reportOnly(testInfo, 'premise fetch outcomes', paths.map(path => summarise(path, outcomes[path])).join(' | '));

  expect(outcomes[FOUND]).toMatchObject({ settled: 'resolved', ok: true, status: 200, id: 'room-ab' });
  expect(outcomes[MISSING]).toMatchObject({ settled: 'resolved', ok: false, status: 404, detail: 'Thread not found' });
  expect(outcomes[REFUSED]).toMatchObject({ settled: 'rejected', errorName: 'TypeError', errorIsTypeError: true });
  expect(outcomes[ENCODED]).toMatchObject({ settled: 'resolved', ok: true, status: 200, id: 'a/b' });

  // A fulfilled answer is recorded after it is sent (an abort, just before it aborts), so the last delivery can trail the page's return.
  const keys = paths.map(path => `GET ${path}`);
  const delivered = (key: string): unknown[] => isolation.deliveries.filter(entry => entry.key === key).map(entry => entry.response);
  await expect.poll(() => keys.reduce((count, key) => count + delivered(key).length, 0)).toBe(keys.length);
  expect(delivered(`GET ${FOUND}`)).toEqual([roomAB]);
  expect(delivered(`GET ${MISSING}`)).toEqual([{ status: 404, json: NOT_FOUND_BODY }]);
  expect(delivered(`GET ${REFUSED}`)).toEqual([{ aborted: 'connectionrefused' }]);
  expect(delivered(`GET ${ENCODED}`)).toEqual([slashRoom]);
  expect(isolation.deniedHttp.map(entry => entry.key).filter(key => keys.includes(key))).toEqual([]);
});

const GROUP_TITLE = 'Alpha, Beta';
const ROOM_HASH = '#desktop&view=room&thread=room-ab';
const COMPACT_HASH = '#compact&view=room&thread=room-ab';
// BRIDGE_SIDE_BY_SIDE_MIN_WIDTH (host.ts): the Bridge stays beside a surface that opens at this width and above, and closes below it.
const BRIDGE_BESIDE_MIN_WIDTH = 800;

const locationHash = (page: Page): Promise<string> => page.evaluate(() => location.hash);
const roomFields = (page: Page): Promise<{ agent: string | null; thread: string | null }> => page.evaluate(() => {
  const state = (window as unknown as AppWindow).__store.getState();
  return { agent: state.activeProfileAgent, thread: state.activeProfileThreadId };
});
const marker = (page: Page): Promise<number | undefined> => page.evaluate(() => (window as unknown as AppWindow).__marker);
const deliveriesOf = (key: string): unknown[] => isolation.deliveries.filter(entry => entry.key === key).map(entry => entry.response);
const focusIn = (container: Locator): Promise<boolean> => container.evaluate(el => el.contains(document.activeElement));
const writeClipboard = (page: Page, text: string): Promise<void> => page.evaluate(value => navigator.clipboard.writeText(value), text);
const readClipboard = (page: Page): Promise<string> => page.evaluate(() => navigator.clipboard.readText());

const groupRoom = (page: Page): Locator => page.getByRole('region', { name: GROUP_TITLE, exact: true });
// Any room these tests can open: the 1:1 room of Alpha or of Beta, or the group room.
const anyRoom = (page: Page): Locator => page.getByRole('region', { name: /^(?:Alpha|Beta|Alpha, Beta)$/ });
const wardRoomPanel = (page: Page): Locator => page.getByTestId('wardroom-panel');
const bridgePanel = (page: Page): Locator => page.locator('#bridge-panel');

interface CentreHit {
  rect: { left: number; top: number; right: number; bottom: number; width: number; height: number };
  centre: { x: number; y: number };
  onControl: boolean;
  topmost: string;
}

// The control's rect, and what is topmost at its centre: the control passes when it is that element or holds it.
const centreHit = (control: Locator): Promise<CentreHit> => control.evaluate(el => {
  const r = el.getBoundingClientRect();
  const x = r.left + r.width / 2;
  const y = r.top + r.height / 2;
  const topmost = document.elementFromPoint(x, y);
  return {
    rect: { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height },
    centre: { x, y },
    onControl: topmost !== null && el.contains(topmost),
    topmost: topmost === null
      ? '(nothing)'
      : `${topmost.tagName.toLowerCase()}${topmost.id ? `#${topmost.id}` : ''}[${topmost.getAttribute('data-testid') ?? topmost.getAttribute('aria-label') ?? ''}]`,
  };
});

// Activates Conversations' band item by keyboard (3a's openFromBand): focus the item, press Enter. Asserts its own premises:
// Conversations was closed, the item is there, Conversations is open, and focus is inside it.
async function openConversationsFromBand(page: Page): Promise<void> {
  const panel = page.getByTestId('chats-panel');
  await expect(panel, 'Conversations is closed before its band item is activated').toHaveCount(0);
  const item = page.locator('#hxi-conversations');
  await expect(item, 'the Conversations band item is there').toBeVisible();
  await item.focus();
  await expect(item).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(panel, 'Conversations is open').toBeVisible();
  await expect.poll(() => focusIn(panel), { message: 'focus is inside Conversations' }).toBe(true);
}

test("a group room's Copy link reopens it after a reload", async ({ page, context }, testInfo) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  listed = [roomAB];
  await openApp(page);
  await openConversationsFromBand(page);
  const row = page.getByTestId('chat-row-room-ab');
  await expect(row, 'Conversations lists the group room').toBeVisible();
  await row.getByText(GROUP_TITLE, { exact: true }).click();

  const room = groupRoom(page);
  await expect(room, 'the group room opened').toBeVisible();
  await expect(room.getByTestId('group-surface-title'), "the room's title is the group title").toHaveText(GROUP_TITLE);
  expect(await roomFields(page), 'the open room is the thread room-ab, hosted by Alpha').toEqual({ agent: 'alpha', thread: 'room-ab' });
  await expect.poll(() => locationHash(page), { message: 'the address names the group room' }).toBe(ROOM_HASH);

  const copy = room.getByRole('button', { name: 'Copy link to this room' });
  await expect(copy, 'the Copy link control is there').toBeVisible();
  const hit = await centreHit(copy);
  await reportOnly(testInfo, 'copy link hit test', JSON.stringify({ project: testInfo.project.name, ...hit }));
  expect(hit.onControl, `the Copy link control passes a centre hit test (topmost at its centre: ${hit.topmost})`).toBe(true);

  // A value left in the clipboard must not satisfy the final assertion.
  const sentinel = 'ad1308s3d-clipboard-sentinel';
  await writeClipboard(page, sentinel);
  expect(await readClipboard(page), 'the clipboard holds the sentinel before the copy').toBe(sentinel);
  await copy.click();
  await expect(room.getByText('Link copied', { exact: true }), 'the control confirmed the copy').toBeVisible();
  const origin = await page.evaluate(() => location.origin);
  const copied = `${origin}/#view=room&thread=room-ab`;
  const clipboard = await readClipboard(page);
  await reportOnly(testInfo, 'copied link', clipboard);
  expect(clipboard, 'the clipboard holds the room link').toBe(copied);

  await room.getByRole('button', { name: 'Close profile', exact: true }).click();
  await expect(room, 'the room closed').toHaveCount(0);
  await expect.poll(() => locationHash(page), { message: 'closing the room clears the address' }).toBe('#desktop');

  await page.evaluate(() => { (window as unknown as AppWindow).__marker = 1; });
  expect(await marker(page), 'the marker is set in this document').toBe(1);
  // A `page.goto(copied)` from `#desktop` is a fragment navigation: the same document (measured: the marker stayed 1 in all
  // three projects), and the link would reach the hashchange reader, not the boot reader. The copied link is put in the
  // address without an event, as 2a's stale-link test does, and the page is reloaded.
  await page.evaluate(link => history.replaceState(null, '', link), copied);
  expect(await locationHash(page), 'the copied link is in the address').toBe('#view=room&thread=room-ab');
  await page.reload();
  expect(await marker(page), 'a fresh document loaded').toBeUndefined();
  await waitForApp(page);
  await expect(groupRoom(page), 'the copied link reopened the group room').toBeVisible();
  await expect(groupRoom(page).getByTestId('group-surface-title')).toHaveText(GROUP_TITLE);
  expect(await roomFields(page), 'the room is open for the thread room-ab').toEqual({ agent: 'alpha', thread: 'room-ab' });
  expect(await locationHash(page), 'the address is unchanged').toBe('#view=room&thread=room-ab');
});

test('a stale room link clears itself and opens nothing', async ({ page }) => {
  await page.goto('/#desktop&view=room&thread=gone-room');
  await waitForApp(page);
  const key = `GET ${MISSING}`;
  await expect.poll(() => deliveriesOf(key), { message: 'the link read the thread, and the server answered 404' })
    .toEqual([{ status: 404, json: NOT_FOUND_BODY }]);
  await expect.poll(() => locationHash(page), { message: 'the stale link cleared itself' }).toBe('#desktop');
  await expect(anyRoom(page), 'no room is open').toHaveCount(0);
  expect(await roomFields(page), 'no room fields are set').toEqual({ agent: null, thread: null });
  expect(deliveriesOf(key), 'the thread was read once').toHaveLength(1);
});

test('an unreachable thread read leaves the link in place', async ({ page }) => {
  await page.goto('/#desktop&view=room&thread=far-room');
  await waitForApp(page);
  const key = `GET ${REFUSED}`;
  await expect.poll(() => deliveriesOf(key), { message: 'the link read the thread, and the connection was refused' })
    .toEqual([{ aborted: 'connectionrefused' }]);
  // A link that is going to be cleared is cleared as soon as the read settles; a second to see that it is not.
  await page.waitForTimeout(1000);
  expect(await locationHash(page), 'the link is still in the address').toBe('#desktop&view=room&thread=far-room');
  await expect(anyRoom(page), 'no room is open').toHaveCount(0);
  expect(await roomFields(page), 'no room fields are set').toEqual({ agent: null, thread: null });
  expect(deliveriesOf(key), 'the thread was read once').toHaveLength(1);
});

test('the Ward Room opens from the Communications station and gives focus back', async ({ page }, testInfo) => {
  await openApp(page);
  const wardRoom = wardRoomPanel(page);
  await expect(wardRoom, 'the Ward Room is closed before the station action runs').toHaveAttribute('inert', '');

  const launcher = page.locator('#bridge-launcher');
  await launcher.click();
  await expect(bridgePanel(page), 'BRIDGE is open').not.toHaveAttribute('inert');
  const disclosure = bridgePanel(page).locator('[data-station="communications"] button[aria-expanded]').first();
  await expect(disclosure, 'the Communications station is there').toBeVisible();
  if (await disclosure.getAttribute('aria-expanded') === 'false') await disclosure.click();
  await expect(disclosure, 'the Communications station is open').toHaveAttribute('aria-expanded', 'true');

  const action = bridgePanel(page).getByTestId('ward-room-action');
  await expect(action, 'the Ward Room action is there').toBeVisible();
  await action.focus();
  await expect(action).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(wardRoom, 'the action opened the Ward Room').not.toHaveAttribute('inert');
  await expect(wardRoom).toBeVisible();
  await expect.poll(() => focusIn(wardRoom), { message: 'focus is inside the Ward Room' }).toBe(true);

  // The host rule (S2-D2): the Bridge stays beside the Ward Room at 800 px and above and closes below. Where it stays, the
  // action is there to take focus back; where it closed, the action went with it and the BRIDGE launcher holds focus.
  const beside = (page.viewportSize()?.width ?? 0) >= BRIDGE_BESIDE_MIN_WIDTH;
  if (beside) await expect(bridgePanel(page), 'the Bridge stays open beside the Ward Room').not.toHaveAttribute('inert');
  else await expect(bridgePanel(page), 'the Bridge closed when the Ward Room opened').toHaveAttribute('inert', '');

  await page.keyboard.press('Escape');
  await expect(wardRoom, 'Escape closed the Ward Room').toHaveAttribute('inert', '');
  await expect(
    beside ? action : launcher,
    beside ? 'focus is back on the action that opened the Ward Room' : 'focus is on the BRIDGE launcher, the action having gone with the Bridge',
  ).toBeFocused();
  const active = await page.evaluate(() => {
    const el = document.activeElement;
    return el === null ? null : `${el.tagName.toLowerCase()}${el.id ? `#${el.id}` : ''}[${el.getAttribute('data-testid') ?? el.getAttribute('aria-label') ?? ''}]`;
  });
  await reportOnly(testInfo, 'focus after Escape', JSON.stringify({ project: testInfo.project.name, beside, active }));

  await page.evaluate(() => { location.hash = '#desktop&view=wardroom'; });
  await expect(wardRoom, 'the address opened the Ward Room').not.toHaveAttribute('inert');
  await expect(wardRoom).toBeVisible();
});

test('Compact reads the same room link', async ({ page }) => {
  await page.goto(`/${COMPACT_HASH}`);
  const conversation = page.getByTestId('compact-conversation');
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect(conversation, 'the Compact shell mounted').toBeVisible({ timeout: 45_000 });
  await expect(page.locator('nav[aria-label="Ship navigation"]'), 'the full App did not mount').toHaveCount(0);
  await expect.poll(() => rosterHolds(page, 'alpha'), { message: 'the roster holds alpha' }).toBe(true);
  await expect(conversation, 'the conversation shows the linked room').toHaveAttribute('data-thread-id', 'room-ab');
  expect(deliveriesOf(`GET ${FOUND}`).length, 'the link read the thread').toBeGreaterThanOrEqual(1);
  expect(await roomFields(page), "Compact set none of the full App's room fields").toEqual({ agent: null, thread: null });
  expect(await locationHash(page), 'the address is unchanged').toBe(COMPACT_HASH);
});
