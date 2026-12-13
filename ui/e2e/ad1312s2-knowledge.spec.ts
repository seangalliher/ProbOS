import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  EZRI, KIRA, fixtureStatus, installIssue1369Isolation,
  type Issue1369IsolationEvidence,
} from './_helpers';

/* AD-1312 slice 2: what only a real browser can show about one knowledge place.
 *
 * K1 opens Knowledge from the Bridge (Science, Notebooks): the notebooks directory is pressed, the notes are listed newest first,
 * the Authors group counts them under its description, an author's button (pressed by keyboard) keeps focus across the reload its
 * press starts, and a note's press opens the Records reader with its heading rendered and focus on the Document region. K2 opens the
 * notebooks while the list is refused: the status says so and no empty copy shows; Retry (by keyboard) recovers and moves focus to
 * the Browse region, a true empty is not a failure, and an answer that carries a disabled envelope says Disabled. K3 searches by
 * keyboard: one search is asked, the filters narrow the returned results and the count says so without a second search, an author's
 * button keeps focus, and the selection survives the four views. K4 opens Graph and Timeline while their service is off: each says
 * so on the shared status view, and Timeline's Retry recovers and moves focus to its region. jsdom has no layout and does not
 * perform native Tab traversal or enforce `inert`; these journeys run Chromium against Vite's development modules, not a
 * production build.
 * Every test runs at 390 and at 1440. At 390 the reader's column has no width (F188): reader content is asserted by focus, text,
 * count and attribute only, never by visibility, and the geometry of the Document region and its parent is only reported.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2-host.spec.ts): it answers a request
 * from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything else.
 * Each test ends with `escapedHttp`, `escapedSockets` and `browserErrors` empty, no write request (POST, PUT, PATCH or
 * DELETE) delivered or denied, and the read that anchors the test delivered: Knowledge writes nothing.
 * Run only with playwright.ad1312s2.config.ts (port 5219, no proxy).
 *
 * The setup below (assetPaths, the warm-up, the first-load fixtures, attachJson, reportOnly, the hooks, the navigation helpers,
 * openApp and openFromBand) is a local copy of ad1312s1b-records.spec.ts, which is a local copy of ad1312s1a-crew.spec.ts. It differs
 * in four places: the place is Knowledge, the app state is Knowledge's (openNotebooks and the selected path, no setState), the
 * hooks also keep the Tab walks of the running test, and the crew-only helpers (the roster rows, Personnel and the occurrence
 * count) are not copied. */

const generation = '13120000000000000002000000000002';
const telemetry: { profile: Record<string, unknown> } = JSON.parse(
  readFileSync(new URL('./fixtures/issue1370-telemetry.json', import.meta.url), 'utf8'),
);
const ezriProfile = { ...telemetry.profile, id: EZRI.id, callsign: 'Ezri', displayName: 'Ezri' };

const NARROW_BELOW = 900;

type Place = 'knowledge';
const ROOT_TEST_ID: Record<Place, string> = { knowledge: 'knowledge-browser-panel' };

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
  openNotebooks: () => Promise<void>;
  selectNotebookAuthor: (callsign: string) => Promise<void>;
  knowledgeBrowserOpen: boolean;
  knowledgeBrowserLoading: boolean;
  knowledgeBrowserFilters: { author: string };
  knowledgeBrowserSelectedPath: string | null;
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
  if (!baseURL) throw new Error('The isolated ad1312s2 config must supply baseURL');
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

const wardChannels = [['chan-general', 'General'], ['chan-ops', 'Operations']].map(([id, name]) => ({
  id, name, channel_type: 'ship', department: '', created_by: 'system', created_at: 1_700_000_000, archived: false, description: '',
}));
const emptyWorkPage = { work_items: [], count: 0 };
const emptyHearing = { agents: [], input: null };

const BROWSE = 'GET /api/records/browse';
const BROWSE_NOTEBOOKS = 'GET /api/records/browse?directory=notebooks';
const BROWSE_EZRI = 'GET /api/records/browse?author=Ezri&directory=notebooks';
const BROWSE_KIRA = 'GET /api/records/browse?author=Kira&directory=notebooks';
const GRAPH = 'GET /api/records/graph?include_quality=true&include_suggested=true';
const TIMELINE = 'GET /api/records/timeline?bucket=day';
const SEARCH = 'GET /api/records/search?q=drift&scope=ship&directory=notebooks';
const SENSOR_DOCUMENT = 'GET /api/records/documents/notebooks%2Fezri%2Fsensor-drift.md?reader=captain';
const SENSOR_BACKLINKS = 'GET /api/records/backlinks/notebooks%2Fezri%2Fsensor-drift.md?include_suggested=true';
const PATROL_DOCUMENT = 'GET /api/records/documents/notebooks%2Fkira%2Fpatrol-drift.md?reader=captain';
const PATROL_BACKLINKS = 'GET /api/records/backlinks/notebooks%2Fkira%2Fpatrol-drift.md?include_suggested=true';

const SENSOR_DRIFT = 'notebooks/ezri/sensor-drift.md';
const PATROL_DRIFT = 'notebooks/kira/patrol-drift.md';
const WARP_NOTES = 'notebooks/ezri/warp-notes.md';

// The wording the tests assert: W3, W4, W7 and W9 of the contract's section 4.4, and the shared status view's messages for
// the status they read (curly quotes are written as escapes).
const AUTHORS_DESCRIPTION = 'Counted over all the notes the ship lists in this directory for these filters, whatever you searched for and however many rows the list shows. Press an author again to show everyone.';
const SEARCH_COUNT = '2 results for \u201cdrift\u201d.';
const SEARCH_COUNT_NARROWED = '1 of 2 results shown for \u201cdrift\u201d.';
const VIEW_NOTE = 'Filters and search do not change the Graph or the Timeline.';
const BROWSE_UNAVAILABLE = 'Browse: Unavailable. Retry the request.';
const BROWSE_DISABLED = 'Browse: Disabled. Review configuration with the operator.';
const GRAPH_DISABLED = 'Graph: Disabled. Review configuration with the operator.';
const TIMELINE_UNAVAILABLE = 'Timeline: Unavailable. Retry the request.';
const LIST_EMPTY = 'No entries match the current filters';

// Three notebooks and the captain's log. The fixtures list the notebooks by path, which is not newest first, so the order the
// list shows in the notebooks scope is the app's own: a note's `updated` stamp decides it.
const sensorDrift = {
  path: SENSOR_DRIFT,
  frontmatter: {
    author: 'Ezri', department: 'science', classification: 'private',
    created: '2026-12-10T10:00:00+00:00', updated: '2026-12-11T09:00:00+00:00', tags: ['sensors'],
  },
};
const warpNotes = {
  path: WARP_NOTES,
  frontmatter: {
    author: 'Ezri', department: 'science', classification: 'private',
    created: '2026-12-07T10:00:00+00:00', updated: '2026-12-08T11:00:00+00:00',
  },
};
const patrolDrift = {
  path: PATROL_DRIFT,
  frontmatter: {
    author: 'Kira', department: 'security', classification: 'department',
    created: '2026-12-11T12:00:00+00:00', updated: '2026-12-12T07:00:00+00:00',
  },
};
const captainsLog = {
  path: 'captains-log/2026-12-09.md',
  frontmatter: { author: 'captain', classification: 'ship' },
};

const browsePage = (documents: readonly unknown[], filters: Record<string, string> = {}) => (
  { documents, count: documents.length, filters_applied: filters }
);
const allPage = browsePage([captainsLog, sensorDrift, warpNotes, patrolDrift]);
const notebooksPage = browsePage([sensorDrift, warpNotes, patrolDrift], { directory: 'notebooks' });
const ezriPage = browsePage([sensorDrift, warpNotes], { author: 'Ezri', directory: 'notebooks' });
const kiraPage = browsePage([patrolDrift], { author: 'Kira', directory: 'notebooks' });
const emptyPage = browsePage([]);
const emptyGraph = { nodes: [], edges: [], generated_at: 1, node_count: 0, edge_count: 0 };
const emptyTimeline = { buckets: [], total: 0, bucket: 'day' };

const sensorDocument = { ...sensorDrift, content: '# Sensor drift\n\nThe array drifts **0.4%** an hour.' };
const patrolDocument = { ...patrolDrift, content: '# Patrol drift\n\nThe aft corridor patrol drifts off its route.' };
const backlinksOf = (path: string) => ({ path, references: [], referenced_by: [], suggested: [] });

// A snippet that the server cut at 200 characters of a body of 1251, and one that is its whole body.
const patrolSnippet = 'The patrol route drifts toward the aft corridor after every watch change. '.repeat(3).slice(0, 200);
const sensorSnippet = 'The array drifts 0.4% an hour.';
const searchPage = {
  query: 'drift',
  results: [
    { ...patrolDrift, score: 0.91, snippet: patrolSnippet, content_chars: 1251 },
    { ...sensorDrift, score: 0.82, snippet: sensorSnippet, content_chars: sensorSnippet.length },
  ],
  count: 2,
};

const recordsDown = { error: "Ship's Records not available" };
const disabledEnvelope = (code: string) => ({
  availability: { state: 'disabled', code, message: 'Disabled. Review configuration with the operator.', retryable: false },
});

// Exact keys only. The first 23 keys are 3a's first-load entries (ad1308s3a-lifecycle.spec.ts), with Ezri for its Alpha and
// without its Beta: each answers a read that the app, the Bridge, the Ward Room, the Work Board or the quarters make when a
// test opens them. The rest are this spec's own: Knowledge's reads, with the notes of the notebooks.
function fixtures(): Map<string, () => unknown> {
  const answer = (body: unknown) => () => body;
  return new Map<string, () => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    [`GET /api/agent/${EZRI.id}/profile`, answer(ezriProfile)],
    [`GET /api/agent/${EZRI.id}/chat/history`, answer({ memories: [] })],
    ['GET /api/hearing/state', answer(emptyHearing)],
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/capability-requests/actionable', answer({ view: 'actionable', requests: [] })],
    ['GET /api/skill-requests?status=pending', answer({ requests: [] })],
    ['GET /api/faults?limit=50&offset=0', answer({ faults: [], total: 0, limit: 50, offset: 0 })],
    ['GET /api/wardroom/channels', answer({ channels: wardChannels })],
    ['GET /api/wardroom/channels/chan-general/threads?limit=50&sort=recent', answer({ threads: [] })],
    ['GET /api/wardroom/notifications?agent_id=captain', answer({ unread: {} })],
    ['GET /api/wardroom/dms', answer([])],
    ...['blocked', 'draft', 'failed', 'in_progress', 'open', 'review', 'scheduled']
      .map((status): [string, () => unknown] => [`GET /api/work-items?status=${status}&limit=101`, answer(emptyWorkPage)]),
    ...['cancelled', 'done']
      .map((status): [string, () => unknown] => [`GET /api/work-items?status=${status}&limit=21`, answer(emptyWorkPage)]),
    ['GET /api/threads?include_archived=false&limit=100', answer({ threads: [] })],
    ['GET /api/threads/summaries', answer({ summaries: {} })],
    [BROWSE, answer(allPage)],
    [BROWSE_NOTEBOOKS, answer(notebooksPage)],
    [BROWSE_EZRI, answer(ezriPage)],
    [BROWSE_KIRA, answer(kiraPage)],
    [GRAPH, answer(emptyGraph)],
    [TIMELINE, answer(emptyTimeline)],
    [SENSOR_DOCUMENT, answer(sensorDocument)],
    [SENSOR_BACKLINKS, answer(backlinksOf(SENSOR_DRIFT))],
    [PATROL_DOCUMENT, answer(patrolDocument)],
    [PATROL_BACKLINKS, answer(backlinksOf(PATROL_DRIFT))],
    [SEARCH, answer(searchPage)],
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
// The fixtures of the running test. The isolation reads it per request, so a test may replace an entry before it navigates
// or while it runs.
let answers: Map<string, () => unknown>;
// The read that shows the running test reached the fixtured server; each test sets it first.
let anchor: string;
// The Tab and Shift+Tab walks of the running test, as `tabUntilFocused` made them; attached to the test's output.
let tabWalks: { target: string; backwards: boolean; presses: number }[];

// `page` is requested first so its blank document exists before the init scripts are registered:
// they read localStorage, which a blank document denies.
test.beforeEach(async ({ page: _page, context, baseURL }) => {
  if (!baseURL) throw new Error('The isolated ad1312s2 config must supply baseURL');
  answers = fixtures();
  tabWalks = [];
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [EZRI, KIRA], generation, assetPaths, fixtures: answers,
  });
  // The welcome card covers the whole window on a first visit; every test starts as a returning user.
  await context.addInitScript(() => localStorage.setItem('hxi_seen_intro', 'true'));
});

const WRITE_REQUEST = /^(POST|PUT|PATCH|DELETE) /;

test.afterEach(async ({}, testInfo) => {
  const delivered = isolation.deliveries.map(delivery => delivery.key);
  const denied = isolation.deniedHttp.map(entry => entry.key);
  await attachJson(testInfo, 'isolation', {
    deniedHttp: denied,
    deniedSockets: isolation.deniedSockets,
    deliveries: delivered,
  });
  await attachJson(testInfo, 'tab-walks', tabWalks);
  expect(isolation.escapedHttp).toEqual([]);
  expect(isolation.escapedSockets).toEqual([]);
  expect(isolation.browserErrors).toEqual([]);
  // A check over an empty record proves nothing: the journey reached the fixtured server before the record is read.
  expect(delivered, `the journey reached the fixtured server at ${anchor}`).toContain(anchor);
  expect([...delivered, ...denied].filter(key => WRITE_REQUEST.test(key)), 'no write request was delivered or denied').toEqual([]);
});

const deliveredTo = (key: string): unknown[] => (
  isolation.deliveries.filter(delivery => delivery.key === key).map(delivery => delivery.response)
);

const rosterHolds = (page: Page, agentId: string) => page.evaluate(
  id => (window as unknown as AppWindow).__store.getState().agents.has(id), agentId,
);

const nav = (page: Page): Locator => page.locator('nav[aria-label="Ship navigation"]');
const navigateToggle = (page: Page): Locator => nav(page).getByRole('button', { name: 'Navigate', exact: true });
const placeRoot = (page: Page, place: Place): Locator => page.locator(`[data-testid="${ROOT_TEST_ID[place]}"]`);
const viewportWidth = (page: Page): number => page.viewportSize()?.width ?? 0;
const isWide = (page: Page): boolean => viewportWidth(page) >= NARROW_BELOW;
const bandItemId = (place: Place): string => `hxi-nav-${place}`;
const focusIn = (container: Locator): Promise<boolean> => container.evaluate(el => el.contains(document.activeElement));

async function openApp(page: Page): Promise<void> {
  await page.goto('/#desktop');
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  await expect.poll(() => rosterHolds(page, EZRI.id)).toBe(true);
}

// Opens Navigate by keyboard (focus the toggle, press Enter) and returns its list.
async function openNavigate(page: Page): Promise<Locator> {
  await expect(navigateToggle(page)).toHaveAttribute('aria-expanded', 'false');
  await navigateToggle(page).focus();
  await expect(navigateToggle(page)).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(navigateToggle(page)).toHaveAttribute('aria-expanded', 'true');
  const controls = await navigateToggle(page).getAttribute('aria-controls');
  expect(controls).toBeTruthy();
  const list = page.locator(`[id="${controls}"]`);
  await expect(list).toBeVisible();
  return list;
}

// Activates a place's band item by keyboard: focus the item, press Enter. Below 900 px the item sits in the Navigate list,
// which is opened by keyboard first. Asserts its own premises: the place was closed, the item is there, the place is open,
// and focus is inside it.
async function openFromBand(page: Page, place: Place): Promise<void> {
  const root = placeRoot(page, place);
  await expect(root, `${place} is closed before its band item is activated`).toHaveCount(0);
  if (!isWide(page)) await openNavigate(page);
  const item = page.locator(`#${bandItemId(place)}`);
  await expect(item, `the ${place} band item is there`).toBeVisible();
  await item.focus();
  await expect(item).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(root, `${place} is open`).toBeVisible();
  await expect.poll(() => focusIn(root), { message: `focus is inside ${place}` }).toBe(true);
}

const knowledgePanel = (page: Page): Locator => placeRoot(page, 'knowledge');
const viewTab = (page: Page, name: 'LIST' | 'READER' | 'GRAPH' | 'TIMELINE'): Locator => (
  knowledgePanel(page).getByRole('button', { name, exact: true })
);
const listRows = (page: Page): Locator => knowledgePanel(page).locator('[data-testid^="knowledge-list-row-"]');
const authorsGroup = (page: Page): Locator => knowledgePanel(page).locator('[data-testid="knowledge-authors"]');
const documentRegion = (page: Page): Locator => knowledgePanel(page).locator('[aria-label="Document resource"]');
const selectedPath = (page: Page) => page.evaluate(
  () => (window as unknown as AppWindow).__store.getState().knowledgeBrowserSelectedPath,
);

// Opens the Bridge, expands its Science station and presses the Notebooks row by keyboard (focus, then Enter), with the locators of
// ad1202-bridge-shell.spec.ts. The row is `[data-testid="notebooks-toggle"]`, named "Open Notebooks".
async function openNotebooksFromBridge(page: Page): Promise<void> {
  const bridge = page.locator('#bridge-panel');
  await page.locator('#bridge-launcher').click();
  await expect(bridge, 'the Bridge is open').not.toHaveAttribute('inert');
  await expect(bridge.locator('[data-station="science"]'), 'the Bridge has a Science station').toHaveCount(1);
  const disclosure = bridge.locator('[data-station="science"] button[aria-expanded]').first();
  if (await disclosure.getAttribute('aria-expanded') === 'false') await disclosure.click();
  await expect(disclosure).toHaveAttribute('aria-expanded', 'true');
  const notebooks = bridge.getByRole('button', { name: 'Open Notebooks', exact: true });
  await expect(notebooks).toHaveCount(1);
  await notebooks.focus();
  await expect(notebooks).toBeFocused();
  await page.keyboard.press('Enter');
}

// Presses Tab (Shift+Tab when `backwards`) from where focus is until `target` holds it, at most `limit` times, and then expects it
// focused. It is for the step after a press that can drop focus: the next control is reached from where that press left focus, so
// a lost focus fails the walk, or the assertion before it, instead of being hidden by a `focus()` on the next control.
async function tabUntilFocused(page: Page, target: Locator, { backwards = false, limit = 40 } = {}): Promise<void> {
  const holdsFocus = (): Promise<boolean> => target.evaluate(element => element === document.activeElement, undefined, { timeout: 10_000 });
  expect(await holdsFocus(), `focus is away from ${target} when the walk starts`).toBe(false);
  let presses = 0;
  while (presses < limit && !(await holdsFocus())) {
    await page.keyboard.press(backwards ? 'Shift+Tab' : 'Tab');
    presses += 1;
  }
  tabWalks.push({ target: String(target), backwards, presses });
  await expect(target, `focus reached ${target} within ${limit} presses`).toBeFocused();
}

// A node that a press unmounts takes its mark with it, so a button that still has the mark afterwards was not replaced.
const markNode = (target: Locator): Promise<void> => target.evaluate(node => node.setAttribute('data-before-press', ''));
const isMarked = (target: Locator): Promise<boolean> => target.evaluate(node => node.hasAttribute('data-before-press'));

// Where a region is in the viewport. Reported, never asserted: at 390 the reader's column has no width (F188).
async function reportBox(page: Page, testInfo: TestInfo, type: string, region: Locator): Promise<void> {
  const box = await region.evaluate(el => {
    const r = el.getBoundingClientRect();
    return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
  });
  await reportOnly(testInfo, type, JSON.stringify({ project: testInfo.project.name, viewport: page.viewportSize(), box }));
}

test('Notebooks from the Bridge opens Knowledge on the notebooks: authors, newest first, and the Records reader', async ({ page }, testInfo) => {
  anchor = BROWSE_NOTEBOOKS;
  await openApp(page);
  // A previous author is in the store while Knowledge is closed (the adapter then asks for no read): the Bridge press must clear it.
  await page.evaluate(() => (window as unknown as AppWindow).__store.getState().selectNotebookAuthor('Ezri'));
  expect(await page.evaluate(() => {
    const state = (window as unknown as AppWindow).__store.getState();
    return { open: state.knowledgeBrowserOpen, author: state.knowledgeBrowserFilters.author };
  }), 'Knowledge is closed and the previous author filter is Ezri').toEqual({ open: false, author: 'Ezri' });
  await openNotebooksFromBridge(page);

  // Knowledge is open before the old window is said to be absent.
  const panel = knowledgePanel(page);
  await expect(panel, 'Knowledge is open').toBeVisible();
  await expect(panel.locator('[data-testid="filter-dir-notebooks"]')).toHaveAttribute('aria-pressed', 'true');
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store.getState().knowledgeBrowserFilters.author),
    { message: 'the Bridge press cleared the previous author filter' },
  ).toBe('');
  await expect(page.locator('[data-testid="notebooks-panel"]')).toHaveCount(0);

  const rows = listRows(page);
  await expect(rows, 'the notebooks list shows its three notes').toHaveCount(3);
  expect(await rows.evaluateAll(nodes => nodes.map(node => node.getAttribute('data-testid')))).toEqual([
    `knowledge-list-row-${PATROL_DRIFT}`, `knowledge-list-row-${SENSOR_DRIFT}`, `knowledge-list-row-${WARP_NOTES}`,
  ]);

  const authors = authorsGroup(page);
  await expect(authors.getByRole('button')).toHaveText(['Ezri, 2 notes', 'Kira, 1 note']);
  await expect(authors).toHaveAccessibleName('Authors');
  await expect(authors).toHaveAccessibleDescription(AUTHORS_DESCRIPTION);

  // The group renders nothing until the author's read answers, so the pressed button is replaced (the mark shows it) and
  // focus has to be given back to the new one.
  const ezri = authors.getByRole('button', { name: 'Ezri, 2 notes', exact: true });
  await ezri.focus();
  await expect(ezri).toBeFocused();
  await markNode(ezri);
  await page.keyboard.press('Enter');
  await expect.poll(() => deliveredTo(BROWSE_EZRI)).toContainEqual(ezriPage);
  await expect(rows).toHaveCount(2);
  await expect(ezri).toHaveAttribute('aria-pressed', 'true');
  await expect(ezri).toBeFocused();
  expect(await isMarked(ezri), 'the pressed author button was replaced while the list reloaded').toBe(false);

  await tabUntilFocused(page, panel.locator(`[data-testid="knowledge-list-row-${SENSOR_DRIFT}"]`));
  await page.keyboard.press('Enter');
  await expect(rows, 'the list and its focused row were replaced by the reader').toHaveCount(0);
  await expect.poll(() => deliveredTo(SENSOR_DOCUMENT)).toContainEqual(sensorDocument);
  const reader = panel.locator('[data-testid="knowledge-reader"]');
  await expect(reader).toHaveCount(1);
  if (isWide(page)) await expect(reader).toBeVisible();
  await expect(reader.getByRole('heading', { name: 'Sensor drift' })).toHaveCount(1);
  await expect(reader.locator('[data-testid="reader-frontmatter"]')).toContainText('class: private');
  await expect(documentRegion(page)).toBeFocused();
  await reportBox(page, testInfo, 'document-region', documentRegion(page));
  await reportBox(page, testInfo, 'document-region-parent', documentRegion(page).locator('xpath=..'));
});

test('a notebooks list that cannot be read says so, never "No notebooks yet.", and Retry recovers', async ({ page }) => {
  anchor = BROWSE_NOTEBOOKS;
  answers.set(BROWSE_NOTEBOOKS, () => fixtureStatus(503, recordsDown));
  await openApp(page);
  await page.evaluate(() => (window as unknown as AppWindow).__store.getState().openNotebooks());

  const panel = knowledgePanel(page);
  await expect(panel, 'Knowledge is open').toBeVisible();
  // The refusal is on screen, and it is the one the fixture sent, before anything is said to be absent from it.
  const status = panel.locator('[aria-label="Browse status"]');
  await expect(status).toContainText(BROWSE_UNAVAILABLE);
  await expect.poll(() => deliveredTo(BROWSE_NOTEBOOKS)).toContainEqual({ status: 503, json: recordsDown });
  const retry = status.getByRole('button', { name: 'Retry Browse' });
  await expect(retry).toHaveCount(1);
  await expect(authorsGroup(page)).toHaveCount(0);
  await expect(panel).not.toContainText('No notebooks yet.');
  await expect(panel).not.toContainText(LIST_EMPTY);

  // Retry needs a ship that answers; after its press focus is on the Browse region.
  answers.set(BROWSE_NOTEBOOKS, () => notebooksPage);
  await retry.focus();
  await expect(retry).toBeFocused();
  await page.keyboard.press('Enter');
  await expect.poll(() => deliveredTo(BROWSE_NOTEBOOKS)).toContainEqual(notebooksPage);
  await expect(listRows(page)).toHaveCount(3);
  await expect(authorsGroup(page).getByRole('button')).toHaveText(['Ezri, 2 notes', 'Kira, 1 note']);
  await expect(status).toHaveCount(0);
  const browseRegion = panel.locator('[aria-label="Browse resource"]');
  await expect(browseRegion).toBeFocused();

  // A true empty is a list with nothing in it, not a failure: Refresh is reached by walking back from where Retry left focus.
  answers.set(BROWSE_NOTEBOOKS, () => emptyPage);
  const refresh = panel.getByRole('button', { name: 'Refresh', exact: true });
  await tabUntilFocused(page, refresh, { backwards: true });
  await page.keyboard.press('Enter');
  await expect.poll(() => deliveredTo(BROWSE_NOTEBOOKS)).toContainEqual(emptyPage);
  await expect(panel.locator('[data-testid="knowledge-list-empty"]')).toContainText(LIST_EMPTY);
  await expect(status).toHaveCount(0);
  await expect(refresh).toBeFocused();

  // A store that is off in configuration sends the envelope: Disabled, and nothing to retry.
  const disabled = fixtureStatus(503, disabledEnvelope('records.disabled'));
  answers.set(BROWSE_NOTEBOOKS, () => disabled);
  await page.keyboard.press('Enter');
  await expect.poll(() => deliveredTo(BROWSE_NOTEBOOKS)).toContainEqual({ status: 503, json: disabledEnvelope('records.disabled') });
  await expect(status).toContainText(BROWSE_DISABLED);
  await expect(status.getByRole('button', { name: 'Retry Browse' })).toHaveCount(0);
  // The empty copy appeared above, for the answered empty list: a refused read that follows it shows the status instead.
  await expect(panel).not.toContainText(LIST_EMPTY);
});

test("search by keyboard: filters narrow the returned results and say so, an author's button keeps focus, and the selection survives the four views", async ({ page }, testInfo) => {
  anchor = SEARCH;
  const searchesIssued: string[] = [];
  page.on('request', request => {
    if (new URL(request.url()).pathname === '/api/records/search') searchesIssued.push(request.url());
  });
  const noOtherSearchDenied = (): string[] => (
    isolation.deniedHttp.map(entry => entry.key).filter(key => key.startsWith('GET /api/records/search'))
  );
  const browserLoading = (): Promise<boolean> => page.evaluate(() => (window as unknown as AppWindow).__store.getState().knowledgeBrowserLoading);
  await openApp(page);
  await openFromBand(page, 'knowledge');

  // The directory chip keeps focus through its own press.
  const panel = knowledgePanel(page);
  const notebooksChip = panel.locator('[data-testid="filter-dir-notebooks"]');
  await notebooksChip.focus();
  await expect(notebooksChip).toBeFocused();
  await page.keyboard.press('Enter');
  await expect.poll(() => deliveredTo(BROWSE_NOTEBOOKS)).toContainEqual(notebooksPage);
  await expect(notebooksChip).toHaveAttribute('aria-pressed', 'true');
  await expect(notebooksChip).toBeFocused();

  const search = panel.getByRole('searchbox', { name: 'Search' });
  await expect(search).toBeInViewport({ ratio: 1 });
  await expect(panel.locator('[data-testid="knowledge-close"]')).toBeInViewport({ ratio: 1 });

  // One search is asked, when Enter commits it: typing asks for none (a request for another query would be denied and shown here).
  await search.focus();
  await expect(search).toBeFocused();
  await page.keyboard.type('drift');
  await page.keyboard.press('Enter');
  await expect.poll(() => deliveredTo(SEARCH)).toEqual([searchPage]);
  expect(noOtherSearchDenied(), 'no other search URL was denied').toEqual([]);
  const count = panel.locator('[data-testid="knowledge-search-count"]');
  await expect(count).toHaveText(SEARCH_COUNT);
  await expect(search).toBeFocused();
  // The search found one note by each author; the group counts the browse list, as its description says.
  const authors = authorsGroup(page);
  await expect(authors.getByRole('button')).toHaveText(['Ezri, 2 notes', 'Kira, 1 note']);

  // An author's press is one filter change: the group is replaced, focus is given back to the new button, and no second search is asked.
  const kira = authors.getByRole('button', { name: 'Kira, 1 note', exact: true });
  await tabUntilFocused(page, kira);
  await markNode(kira);
  expect(deliveredTo(SEARCH), 'the search was asked once before the author press').toHaveLength(1);
  const graphReads = deliveredTo(GRAPH).length;
  const timelineReads = deliveredTo(TIMELINE).length;
  await page.keyboard.press('Enter');
  await expect.poll(() => deliveredTo(BROWSE_KIRA)).toContainEqual(kiraPage);
  await expect(kira).toHaveAttribute('aria-pressed', 'true');
  await expect(kira).toBeFocused();
  expect(await isMarked(kira), 'the pressed author button was replaced while the list reloaded').toBe(false);
  await expect(panel.getByRole('textbox', { name: 'Author', exact: true })).toHaveValue('Kira');
  await expect(count).toHaveText(SEARCH_COUNT_NARROWED);
  await expect(panel.locator('[data-testid="knowledge-search-narrowing"]')).toBeVisible();
  await expect(authors.getByRole('button')).toHaveText(['Kira, 1 note']);
  // Every read the change started has been answered into the store (nothing is loading), after the other reads' deliveries: a second
  // search would have been issued in the same burst, so the issued and the delivered counts are both one.
  await expect.poll(() => deliveredTo(GRAPH).length).toBeGreaterThan(graphReads);
  await expect.poll(() => deliveredTo(TIMELINE).length).toBeGreaterThan(timelineReads);
  await expect.poll(browserLoading, { message: 'the reads of the filter change have completed' }).toBe(false);
  expect(searchesIssued, 'the filter change issued no new search').toHaveLength(1);
  expect(deliveredTo(SEARCH), 'the filter change asked for no new search').toHaveLength(1);
  expect(noOtherSearchDenied(), 'the filter change denied no other search URL').toEqual([]);

  const resultRow = panel.locator(`[data-testid="knowledge-search-row-${PATROL_DRIFT}"]`);
  await tabUntilFocused(page, resultRow);
  await page.keyboard.press('Enter');
  await expect(resultRow, 'the results and the focused row were replaced by the reader').toHaveCount(0);
  await expect.poll(() => deliveredTo(PATROL_DOCUMENT)).toContainEqual(patrolDocument);
  await expect(panel.locator('[data-testid="knowledge-reader"]')).toContainText('patrol-drift');
  expect(await selectedPath(page)).toBe(PATROL_DRIFT);
  await expect(documentRegion(page)).toBeFocused();
  await reportBox(page, testInfo, 'document-region', documentRegion(page));
  await reportBox(page, testInfo, 'document-region-parent', documentRegion(page).locator('xpath=..'));

  // The four views, by keyboard from the reader: each tab keeps focus, the selection stays, and the note is on Graph and Timeline only.
  const note = panel.locator('[data-testid="knowledge-view-note"]');
  await tabUntilFocused(page, viewTab(page, 'GRAPH'), { backwards: true });
  await page.keyboard.press('Enter');
  await expect(viewTab(page, 'GRAPH')).toHaveAttribute('aria-pressed', 'true');
  await expect(viewTab(page, 'GRAPH')).toBeFocused();
  await expect(panel.locator('[aria-label="Graph resource"]')).toHaveCount(1);
  expect(await selectedPath(page)).toBe(PATROL_DRIFT);
  await expect(note).toHaveText(VIEW_NOTE);
  await expect(note).toBeVisible();
  await expect(panel.locator('[aria-label="Graph resource"] [data-testid="knowledge-view-note"]'), 'the note sits outside the Graph boundary').toHaveCount(0);

  await tabUntilFocused(page, viewTab(page, 'TIMELINE'));
  await page.keyboard.press('Enter');
  await expect(viewTab(page, 'TIMELINE')).toHaveAttribute('aria-pressed', 'true');
  await expect(viewTab(page, 'TIMELINE')).toBeFocused();
  await expect(panel.locator('[aria-label="Timeline resource"]')).toHaveCount(1);
  expect(await selectedPath(page)).toBe(PATROL_DRIFT);
  await expect(note).toHaveText(VIEW_NOTE);
  await expect(note).toBeVisible();
  await expect(panel.locator('[aria-label="Timeline resource"] [data-testid="knowledge-view-note"]'), 'the note sits outside the Timeline boundary').toHaveCount(0);

  await tabUntilFocused(page, viewTab(page, 'LIST'), { backwards: true });
  await page.keyboard.press('Enter');
  await expect(viewTab(page, 'LIST')).toHaveAttribute('aria-pressed', 'true');
  await expect(viewTab(page, 'LIST')).toBeFocused();
  await expect(resultRow, 'the results are listed again').toHaveCount(1);
  await expect(resultRow).toHaveAttribute('aria-current', 'true');
  expect(await selectedPath(page)).toBe(PATROL_DRIFT);
  await expect(note).toHaveCount(0);
  expect(searchesIssued, 'the four views issued no new search').toHaveLength(1);
  expect(deliveredTo(SEARCH), 'the four views asked for no new search').toHaveLength(1);
  expect(noOtherSearchDenied(), 'the four views denied no other search URL').toEqual([]);
});

test('views whose service is off say so on the shared status view', async ({ page }) => {
  anchor = GRAPH;
  const graphDisabled = disabledEnvelope('knowledge_browser.disabled');
  const timelineDown = { detail: 'timeline unavailable' };
  answers.set(BROWSE, () => emptyPage);
  answers.set(GRAPH, () => fixtureStatus(503, graphDisabled));
  answers.set(TIMELINE, () => fixtureStatus(503, timelineDown));
  await openApp(page);
  await openFromBand(page, 'knowledge');

  const panel = knowledgePanel(page);
  const note = panel.locator('[data-testid="knowledge-view-note"]');
  const browserLoading = (): Promise<boolean> => page.evaluate(() => (window as unknown as AppWindow).__store.getState().knowledgeBrowserLoading);
  // The Directory chip narrows the view, so the note shows whatever the status of the Graph and Timeline reads.
  const notebooksChip = panel.locator('[data-testid="filter-dir-notebooks"]');
  await notebooksChip.focus();
  await expect(notebooksChip).toBeFocused();
  await page.keyboard.press('Enter');
  await expect.poll(() => deliveredTo(BROWSE_NOTEBOOKS)).toContainEqual(notebooksPage);
  await expect(notebooksChip).toHaveAttribute('aria-pressed', 'true');
  await expect.poll(browserLoading, { message: 'the reads of the narrowing have completed' }).toBe(false);
  await viewTab(page, 'GRAPH').focus();
  await expect(viewTab(page, 'GRAPH')).toBeFocused();
  await page.keyboard.press('Enter');
  const graphStatus = panel.locator('[aria-label="Graph status"]');
  await expect(graphStatus).toContainText(GRAPH_DISABLED);
  await expect.poll(() => deliveredTo(GRAPH)).toContainEqual({ status: 503, json: graphDisabled });
  await expect(graphStatus.getByRole('button', { name: 'Retry Graph' })).toHaveCount(0);
  await expect(note, 'the note shows beside the Graph status').toHaveText(VIEW_NOTE);
  await expect(note).toBeVisible();
  await expect(panel.locator('[aria-label="Graph resource"] [data-testid="knowledge-view-note"]'), 'the note sits outside the Graph boundary').toHaveCount(0);

  await viewTab(page, 'TIMELINE').focus();
  await expect(viewTab(page, 'TIMELINE')).toBeFocused();
  await page.keyboard.press('Enter');
  const timelineStatus = panel.locator('[aria-label="Timeline status"]');
  const timelineRegion = panel.locator('[aria-label="Timeline resource"]');
  await expect(timelineStatus).toContainText(TIMELINE_UNAVAILABLE);
  await expect.poll(() => deliveredTo(TIMELINE)).toContainEqual({ status: 503, json: timelineDown });
  await expect(note, 'the note shows beside the Timeline status').toHaveText(VIEW_NOTE);
  await expect(note).toBeVisible();
  await expect(timelineRegion.locator('[data-testid="knowledge-view-note"]'), 'the note sits outside the Timeline boundary').toHaveCount(0);
  const retry = timelineStatus.getByRole('button', { name: 'Retry Timeline' });
  await expect(retry).toHaveCount(1);
  await expect(panel.locator('[aria-label="Knowledge partial results"]')).toBeVisible();

  // Retry needs a ship that answers; after its press focus is on the Timeline region.
  answers.set(TIMELINE, () => emptyTimeline);
  await retry.focus();
  await expect(retry).toBeFocused();
  await page.keyboard.press('Enter');
  await expect.poll(() => deliveredTo(TIMELINE)).toContainEqual(emptyTimeline);
  await expect(timelineRegion).toContainText('No timeline data');
  await expect(timelineStatus).toHaveCount(0);
  await expect(timelineRegion).toBeFocused();
});
