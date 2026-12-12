import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  EZRI, KIRA, fixtureStatus, installIssue1369Isolation,
  type Issue1369IsolationEvidence,
} from './_helpers';

/* AD-1312 slice 1b: what only a real browser can show about records that say what they do not know.
 *
 * D1 opens Personnel at Ezri while the service record read is refused: the record pane says so once and shows none of the
 * record's rows; once the ship answers, Retry (pressed by keyboard) shows the record, with "Not reported" for what the ship
 * did not send, a billet line that claims no passed test, and the tool access the record resolved. Its record carries trust as
 * the number the ACM sends, so the Vite-served application is checked against a record it must accept. D2 opens Behavioral Metrics with the
 * engine not wired. D3 opens the Ship's Locker: holders by callsign, and a refused pack list shown as a failure, not as
 * "disabled". D4 opens Personnel's Skill Library while the coverage read is refused: a failure, not zero skills. jsdom has no
 * layout and no `inert`; these journeys run Chromium against Vite's development modules, not a production build.
 * Every test runs at 390 and at 1440. At 390 Personnel's floating rectangle does not fit (F156), so D1 and D4 assert DOM text,
 * press Personnel's controls by keyboard (focus, then Enter), and only report the panes' geometry.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2-host.spec.ts): it answers a request
 * from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything else.
 * Each test ends with `escapedHttp`, `escapedSockets` and `browserErrors` empty, no write request (POST, PUT, PATCH or
 * DELETE) delivered or denied, and the read that anchors the test delivered: viewing never changes anything.
 * Run only with playwright.ad1312s1b.config.ts (port 5217, no proxy).
 *
 * The setup below (assetPaths, the warm-up, the first-load fixtures, attachJson, reportOnly, the hooks, openApp, openFromBand,
 * the roster helpers and the pane report) is a local copy of ad1312s1a-crew.spec.ts. It differs in three places: the anchor of
 * the hooks is per test, the pane report takes the pane it measures, and the crossing into Personnel is one helper that both
 * Personnel tests call. */

const generation = '13120000000000000002000000000002';
const telemetry: { profile: Record<string, unknown> } = JSON.parse(
  readFileSync(new URL('./fixtures/issue1370-telemetry.json', import.meta.url), 'utf8'),
);
const ezriProfile = { ...telemetry.profile, id: EZRI.id, callsign: 'Ezri', displayName: 'Ezri' };

const NARROW_BELOW = 900;

type Place = 'crew';
const ROOT_TEST_ID: Record<Place, string> = { crew: 'crew-roster-panel' };

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
  openBehavioralMetrics: () => Promise<void>;
}

interface AppWindow extends Window {
  __store: {
    getState: () => AppState;
    setState: (partial: { shipsLockerOpen: boolean }) => void;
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
  if (!baseURL) throw new Error('The isolated ad1312s1b config must supply baseURL');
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

const MANIFEST = 'GET /api/ontology/crew-manifest';
const PRESENCE = 'GET /api/crew/presence';
const RECORD = `GET /api/crew/${EZRI.id}/record`;
const CAPABILITIES = `GET /api/agent/${EZRI.id}/capabilities`;
const PERSONNEL_ROSTER = 'GET /api/crew/roster';
const METRICS = 'GET /api/behavioral-metrics';
const METRICS_HISTORY = 'GET /api/behavioral-metrics/history?limit=20';
const CATALOG = 'GET /api/tools/catalog';
const PACKS = 'GET /api/packs';
const COVERAGE = 'GET /api/skills/coverage';

// The wording of the contract's section 4.6 that the tests assert: RECORD_UNREADABLE is W1, PACKS_UNREADABLE is W24,
// COVERAGE_UNREADABLE is W14, ENGINE_NOT_RUNNING is W17, HELD_BY_NOTE is W23.
const RECORD_UNREADABLE = 'Service record: Unavailable. Retry the request.';
const PACKS_UNREADABLE = 'Capability packs: Unavailable. Retry the request.';
const COVERAGE_UNREADABLE = 'Skill coverage: Unavailable. Retry the request.';
const ENGINE_NOT_RUNNING = 'The behavioral metrics engine is not running.';
const HELD_BY_NOTE = 'Held by lists explicit grants only, as the ship could read them; access from rank and department is not listed.';

// Two people and a post nobody fills (agent_id ""). The roster keys its rows by agent_type, so each entry has its own.
const crewManifest = {
  manifest: [
    {
      agent_type: 'science_officer', callsign: 'Ezri', department: 'science', post: 'Science Officer',
      rank: 'lieutenant', trust_score: 0.5, agent_id: EZRI.id,
    },
    {
      agent_type: 'security_chief', callsign: 'Kira', department: 'security', post: 'Security Chief',
      rank: 'commander', trust_score: 0.5, agent_id: KIRA.id,
    },
    {
      agent_type: 'engineer', callsign: 'Vacant', department: 'engineering', post: 'Engineer',
      rank: 'ensign', trust_score: 0.5, agent_id: '',
    },
  ],
};

// GET /api/crew/roster, the Personnel console's roster (the shape of CrewPersonnelConsole.test.tsx).
const personnelRoster = {
  crew: [
    {
      agent_id: EZRI.id, agent_type: 'science_officer', callsign: 'Ezri', post: 'Science Officer',
      department: 'science', rank: 'lieutenant', assigned: true, billet_state: 'billeted',
    },
    {
      agent_id: KIRA.id, agent_type: 'security_chief', callsign: 'Kira', post: 'Security Chief',
      department: 'security', rank: 'commander', assigned: true, billet_state: 'billeted',
    },
  ],
  count: 2,
};

// One explicit tool grant, one department skill, one request nobody here serves.
const capabilities = {
  tools: [{ id: 'file_reader', name: 'file_reader', granted: true, source: 'grant', origin: 'built_in', permission: 'read' }],
  skills: [{ id: 'summarize', name: 'summarize', granted: true, source: 'dept_default' }],
  mesh_intents: [{
    id: 'run_python', name: 'run_python', description: 'Run a script', requires_consensus: false, tier: 'core',
    origin: 'built_in', reachable: true, served: false, granted: true, source: 'role_default',
  }],
};

// The shape of ProfileServiceTab.test.tsx.
const instructions = {
  agent_type: 'science_officer',
  department: 'science',
  instructions: { present: true, char_count: 120, preview: 'You are the science officer.' },
  standing_order_tiers: [
    { tier: 'federation', source_file: 'federation.md', present: true, char_count: 800 },
    { tier: 'ship', source_file: 'ship.md', present: true, char_count: 400 },
    { tier: 'department', source_file: 'science.md', present: true, char_count: 300 },
    { tier: 'agent', source_file: 'science_officer.md', present: false, char_count: 0 },
  ],
  model: { resolved_tier: 'deep', available_tiers: ['fast', 'standard', 'deep'], note: 'Configured in Settings -> LLM Tiers.' },
};

// What the service record resolves for Ezri at read access or more (the record D4's Personnel opens on).
const ezriRecord = {
  agent_id: EZRI.id, callsign: 'Ezri', department: 'science', rank: 'lieutenant',
  tools: ['file_reader', 'web_search'], active_assignments: [],
};

// What D1's record answers once the ship can read it: trust is the float the ACM sends, no developmental skill count and no
// episode count are reported, and the billet carries no failed qualification.
const recoveredRecord = {
  agent_id: EZRI.id, callsign: 'Ezri', department: 'science', rank: 'lieutenant', trust: 0.7523,
  tools: ['file_reader'], active_assignments: [],
  billet: { billet_id: 'science-officer', title: 'Science Officer', qualified: true, missing_qualifications: [] },
};

const recordDown = { detail: 'Agent capital service not available' };
const engineNotWired = { status: 'not_available', message: 'Behavioral metrics engine not wired' };
const noHistory = { status: 'not_available', snapshots: [] };
const packsDown = { detail: 'packs unavailable' };
const coverageDown = { detail: 'coverage unavailable' };

// One tool two crew members hold by explicit grant, one nobody does; the catalog names holders by agent id.
const lockerCatalog = {
  tools: [
    { id: 'file_reader', name: 'file_reader', origin: 'built_in', held_by: [EZRI.id, KIRA.id] },
    { id: 'db_query', name: 'db_query', origin: 'built_in', held_by: [] },
  ],
  skills: [],
  mesh_intents: [],
  mcp_servers: [],
  counts: { tools: 2, skills: 0, mesh_intents: 0, mcp_servers: 0 },
};

// Exact keys only. The first 23 keys are 3a's first-load entries (ad1308s3a-lifecycle.spec.ts), with Ezri for its Alpha and
// without its Beta: each answers a read that the app, the Bridge, the Ward Room, the Work Board or the quarters make when a
// test opens them. The next keys answer the reads of S1a's journey into Personnel and of its Skill Library; the last five are
// this spec's own.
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
    [MANIFEST, answer(crewManifest)],
    [PRESENCE, answer({ presence: { [EZRI.id]: 'working' } })],
    [CAPABILITIES, answer(capabilities)],
    [`GET /api/agent/${EZRI.id}/instructions`, answer(instructions)],
    [RECORD, answer(ezriRecord)],
    [PERSONNEL_ROSTER, answer(personnelRoster)],
    // The Service Record's own reads under Personnel, answered with the empty page their consumers accept (ServiceRecord,
    // StandingOrders and SkillManagement).
    [`GET /api/crew/${EZRI.id}/standing-orders`, answer({ tiers: [] })],
    [`GET /api/crew/${EZRI.id}/tools`, answer({ certifications: [] })],
    [`GET /api/crew/${EZRI.id}/skills`, answer({ skills: [] })],
    ['GET /api/skills/registry', answer({ skills: [] })],
    [`GET /api/crew/${EZRI.id}/directives`, answer({ directives: [] })],
    // The Skill Library under Skill Coverage (D4); it was a `deniedHttp` entry of D4's first run.
    ['GET /api/skills/definitions', answer({ definitions: [] })],
    [METRICS, answer(engineNotWired)],
    [METRICS_HISTORY, answer(noHistory)],
    [CATALOG, answer(lockerCatalog)],
    [PACKS, () => fixtureStatus(503, packsDown)],
    [COVERAGE, () => fixtureStatus(503, coverageDown)],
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

// `page` is requested first so its blank document exists before the init scripts are registered:
// they read localStorage, which a blank document denies.
test.beforeEach(async ({ page: _page, context, baseURL }) => {
  if (!baseURL) throw new Error('The isolated ad1312s1b config must supply baseURL');
  answers = fixtures();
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

const occurrences = (text: string | null, needle: string): number => (text ?? '').split(needle).length - 1;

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

const rosterPanel = (page: Page): Locator => placeRoot(page, 'crew');
const crewRow = (page: Page, name: RegExp): Locator => rosterPanel(page).getByRole('button', { name });
const room = (page: Page): Locator => page.getByRole('region', { name: 'Ezri', exact: true });
const personnelConsole = (page: Page): Locator => page.locator('[data-testid="personnel-console"]');

// Ezri's room is open; its Service tab is the one to open.
async function openServiceTab(page: Page): Promise<void> {
  await expect(room(page), "Ezri's room is open").toBeVisible();
  await room(page).getByRole('button', { name: 'Service', exact: true }).click();
}

// Where a Personnel pane is in the viewport. Reported, never asserted: at 390 the console's floating rectangle does not fit (F156).
async function reportPaneBox(page: Page, testInfo: TestInfo, type: string, pane: Locator): Promise<void> {
  const box = await pane.evaluate(el => {
    const r = el.getBoundingClientRect();
    return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
  });
  await reportOnly(testInfo, type, JSON.stringify({ project: testInfo.project.name, viewport: page.viewportSize(), box }));
}

// S1a's crossing without its inspection checks: band Crew, Ezri's row, her room's Service tab, and Manage access in Personnel,
// which opens Personnel at her. Returns the record pane, once it shows her.
async function openPersonnelAtEzri(page: Page, testInfo: TestInfo): Promise<Locator> {
  await openApp(page);
  await openFromBand(page, 'crew');
  await expect(crewRow(page, /Ezri/)).toBeVisible();
  await crewRow(page, /Ezri/).click();
  await openServiceTab(page);

  const personnel = personnelConsole(page);
  await expect(personnel, 'Personnel is closed before the button is used').toHaveAttribute('inert', '');
  await page.getByRole('button', { name: 'Manage access in Personnel' }).click();
  await expect(personnel).not.toHaveAttribute('inert');
  const recordPane = page.locator('[data-testid="personnel-record-pane"]');
  await reportPaneBox(page, testInfo, 'personnel-record-pane', recordPane);
  await expect(recordPane).toContainText('Ezri');
  await expect(recordPane).not.toContainText('Select a crew member');
  return recordPane;
}

test('a service record that cannot be read says so once, and Retry recovers', async ({ page }, testInfo) => {
  anchor = RECORD;
  answers.set(RECORD, () => fixtureStatus(503, recordDown));
  const pane = await openPersonnelAtEzri(page, testInfo);

  // The refusal is on screen, and it is the one the fixture sent, before anything is said to be absent from it.
  const status = pane.getByRole('status', { name: 'Service record status' });
  await expect(status).toHaveCount(1);
  await expect(status).toContainText(RECORD_UNREADABLE);
  const refusal = { status: 503, json: recordDown };
  await expect.poll(() => deliveredTo(RECORD)).toContainEqual(refusal);
  expect(occurrences(await pane.textContent(), RECORD_UNREADABLE), 'the status text occurs once in the pane').toBe(1);
  // Case-sensitive: the skill list under the record is headed "DEVELOPMENTAL SKILLS" and says "No developmental skills.".
  await expect(pane).not.toContainText('Developmental skills');

  // Retry needs a ship that answers: every read so far was refused, and Retry sends exactly one more.
  const readsBefore = deliveredTo(RECORD).length;
  expect(deliveredTo(RECORD), 'every read of the record so far was refused')
    .toEqual(Array.from({ length: readsBefore }, () => refusal));
  answers.set(RECORD, () => recoveredRecord);
  const retry = pane.getByRole('button', { name: 'Retry Service record' });
  await expect(retry).toHaveCount(1);
  await retry.focus();
  await expect(retry).toBeFocused();
  await page.keyboard.press('Enter');
  await expect.poll(() => deliveredTo(RECORD))
    .toEqual([...Array.from({ length: readsBefore }, () => refusal), recoveredRecord]);

  // The record was accepted: its rows are there, each saying only what the ship sent.
  await expect(status).toHaveCount(0);
  await expect(pane).toContainText('Developmental skills');
  // Each label sits in its own span beside the value span; the exact label text matches no other element.
  await expect(pane.getByText('Developmental skills', { exact: true }).locator('xpath=following-sibling::span')).toHaveText('Not reported');
  await expect(pane.getByText('Episodes', { exact: true }).locator('xpath=following-sibling::span')).toHaveText('Not reported');
  await expect(pane).toContainText('No failed qualification on record for Science Officer.');
  await expect(pane).toContainText('Requirements never tested are not reported here.');
  await expect(pane).toContainText('TOOL ACCESS (1)');
  await expect(pane).not.toContainText('Fully qualified');
});

test('behavioral metrics say when the engine is not running', async ({ page }) => {
  anchor = METRICS;
  await openApp(page);
  await page.evaluate(() => (window as unknown as AppWindow).__store.getState().openBehavioralMetrics());

  const panel = page.locator('[data-testid="behavioral-metrics-panel"]');
  await expect(panel, 'the metrics panel is open').toBeVisible();
  const empty = panel.locator('[data-testid="behavioral-metrics-empty"]');
  await expect(empty).toHaveAttribute('data-reason', 'not_available');
  await expect(empty).toContainText(ENGINE_NOT_RUNNING);
  // The ship said the engine is not wired, so the old roadmap copy is absent for the right reason.
  await expect.poll(() => deliveredTo(METRICS)).toContainEqual(engineNotWired);
  await expect(panel).not.toContainText('Step 13');
  await expect(panel).not.toContainText('AD-569f');
});

test("the Ship's Locker names holders by callsign and says a failed pack read is a failure", async ({ page }) => {
  anchor = CATALOG;
  await openApp(page);
  // Both holders are in the store, so a callsign is there to be shown.
  await expect.poll(() => rosterHolds(page, KIRA.id)).toBe(true);
  await page.evaluate(() => (window as unknown as AppWindow).__store.setState({ shipsLockerOpen: true }));

  const fileReader = page.locator('[data-testid="locker-tool-file_reader"]');
  await expect(fileReader, "the Ship's Locker lists its tools").toBeVisible();
  await expect(fileReader).toContainText('Ezri, Kira');
  await expect(page.locator('[data-testid="locker-tool-db_query"]')).toContainText('None (explicit grants only)');
  // The pack list was refused: a failure is on screen, and it is the fixture's 503, before "disabled" is said to be absent.
  await expect(page.getByText(PACKS_UNREADABLE, { exact: true })).toBeVisible();
  await expect.poll(() => deliveredTo(PACKS)).toContainEqual({ status: 503, json: packsDown });
  await expect(page.locator('[data-testid="locker-packs-disabled"]')).toHaveCount(0);
  await expect(page.getByText(HELD_BY_NOTE, { exact: true })).toBeVisible();
});

test('a skill coverage read that fails is not zero skills', async ({ page }, testInfo) => {
  anchor = COVERAGE;
  await openPersonnelAtEzri(page, testInfo);

  const skillLibrary = personnelConsole(page).getByRole('button', { name: 'Skill Library' });
  await expect(skillLibrary).toHaveCount(1);
  await skillLibrary.focus();
  await expect(skillLibrary).toBeFocused();
  await page.keyboard.press('Enter');

  // The pane is open and the coverage read was refused before "zero skills" is said to be absent.
  const skillsPane = page.locator('[data-testid="personnel-skills-pane"]');
  await expect(skillsPane).toBeVisible();
  await reportPaneBox(page, testInfo, 'personnel-skills-pane', skillsPane);
  await expect(skillsPane).toContainText(COVERAGE_UNREADABLE);
  await expect.poll(() => deliveredTo(COVERAGE)).toContainEqual({ status: 503, json: coverageDown });
  await expect(skillsPane).not.toContainText('No skills in the registry.');
  await expect(skillsPane).not.toContainText('0 skills');
});
