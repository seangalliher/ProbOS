import { test, expect, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  mkAgent, mkThread, installIssue1369Isolation, fixtureStatus, fixtureAbort,
  type Issue1369IsolationEvidence, type Issue1369IsolationOptions,
} from './_helpers';

/* AD-1308 slice 3d, the browser spec: rooms by identity (#1363; #2034 F29, F63, F65)
 *
 * L0 is the premise measure of M1, taken at the base `ui/src` before any 3d code exists (S3d-D11). The three outcomes of 3d's
 * thread read (found, missing, unreachable) rest on what a real `fetch` sees for the three answers the harness can give: a
 * fixture's JSON, `fixtureStatus(404, ...)` and `fixtureAbort('connectionrefused')`. L0 asks the page for each, and for one
 * thread id that needs encoding (`a/b`, read as `a%2Fb`), and asserts what the page saw: ok with status 200 and the fixture's
 * id; `ok === false` with status 404; a rejection with a `TypeError`; and the encoded read answered by the fixture of its own
 * key. It reports the status, `ok`, error name and JSON id of each, and asserts that each read is a delivery and none a denied
 * read. Every test of this file ends with no denied read of a thread (`GET /api/threads/...`): a thread read is fixtured or
 * the test fails, so a tri-state test cannot pass on an accidental denial.
 *
 * L1 to L5 (a group room's Copy link and reload, a stale link, an unreachable read, the Ward Room, Compact) join L0 in M4.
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
}

interface AppWindow extends Window {
  __store: {
    getState: () => AppState;
  };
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
// refused connection, and a found thread whose id needs encoding.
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
