import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  EZRI, KIRA, fixtureStatus, installIssue1369Isolation,
  type Issue1369IsolationEvidence,
} from './_helpers';

/* AD-1312 slice 1a: what only a real browser can show about finding a collaborator and telling unknown from none.
 *
 * Test 1 crosses the whole journey through the real band: Crew, a search that narrows the list, a person, their Service tab
 * with no switches (and the tools the ship resolves for them), and Manage access in Personnel, which opens Personnel at that
 * person. Tests 2 and 4 make a read fail (the crew manifest; the service record's tools) and assert that the page says so
 * and the rest of the page stays intact; test 2 also presses Retry and shows the list recover. Test 3 reads presence: a dot
 * named "Recently active" for a reading, "Availability unknown" for none, and no dot for a post nobody fills. jsdom has no
 * layout and no `inert`.
 * Every test runs at 390 and at 1440. At 390 Personnel's floating rectangle does not fit (F156), so test 1 asserts the record
 * pane's text at both widths and only reports its geometry.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2-host.spec.ts): it answers a request
 * from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything else.
 * Each test ends with `escapedHttp`, `escapedSockets` and `browserErrors` empty and no write request (POST, PUT, PATCH or
 * DELETE) delivered or denied: viewing never changes anything.
 * Run only with playwright.ad1312s1a.config.ts (port 5215, no proxy).
 *
 * The setup below (assetPaths, the warm-up, attachJson, reportOnly, the hooks, openApp, openFromBand and the helpers it
 * uses) is a local copy of ad1308s3a-lifecycle.spec.ts, trimmed to the one place this spec opens, the crew roster. */

const generation = '13120000000000000001000000000001';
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
  if (!baseURL) throw new Error('The isolated ad1312s1a config must supply baseURL');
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

// What the service record resolves for Ezri at read access or more.
const ezriRecord = {
  agent_id: EZRI.id, callsign: 'Ezri', department: 'science', rank: 'lieutenant',
  tools: ['file_reader', 'web_search'], active_assignments: [],
};

// Exact keys only. The first 23 keys are 3a's first-load entries (ad1308s3a-lifecycle.spec.ts), with Ezri for its Alpha and
// without its Beta: each answers a read that the app, the Bridge, the Ward Room, the Work Board or the quarters make when a
// test opens them. The rest answer the reads of this spec's journey.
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
    // The Service Record's own reads under Personnel. Each was a `deniedHttp` entry of this spec's first run of test 1, and
    // is answered with the empty page its consumer accepts (ServiceRecord, StandingOrders and SkillManagement).
    [`GET /api/crew/${EZRI.id}/standing-orders`, answer({ tiers: [] })],
    [`GET /api/crew/${EZRI.id}/tools`, answer({ certifications: [] })],
    [`GET /api/crew/${EZRI.id}/skills`, answer({ skills: [] })],
    ['GET /api/skills/registry', answer({ skills: [] })],
    [`GET /api/crew/${EZRI.id}/directives`, answer({ directives: [] })],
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
// The fixtures of the running test. The isolation reads it per request, so a test may replace an entry before it navigates.
let answers: Map<string, () => unknown>;

// `page` is requested first so its blank document exists before the init scripts are registered:
// they read localStorage, which a blank document denies.
test.beforeEach(async ({ page: _page, context, baseURL }) => {
  if (!baseURL) throw new Error('The isolated ad1312s1a config must supply baseURL');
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
  expect(delivered, 'the journey reached the fixtured server').toContain(MANIFEST);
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

const rosterPanel = (page: Page): Locator => placeRoot(page, 'crew');
const crewRow = (page: Page, name: RegExp): Locator => rosterPanel(page).getByRole('button', { name });
const crewListStatus = (page: Page): Locator => page.getByRole('status', { name: 'Crew list status' });
const findCrew = (page: Page): Locator => page.getByRole('searchbox', { name: 'Find crew' });
const room = (page: Page): Locator => page.getByRole('region', { name: 'Ezri', exact: true });

// Ezri's room is open; its Service tab is the one to open.
async function openServiceTab(page: Page): Promise<void> {
  await expect(room(page), "Ezri's room is open").toBeVisible();
  await room(page).getByRole('button', { name: 'Service', exact: true }).click();
}

// Where Personnel's record pane is in the viewport. Reported, never asserted: at 390 the console's floating rectangle does not fit (F156).
async function reportRecordPane(page: Page, testInfo: TestInfo, pane: Locator): Promise<void> {
  const box = await pane.evaluate(el => {
    const r = el.getBoundingClientRect();
    return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
  });
  await reportOnly(testInfo, 'personnel-record-pane', JSON.stringify({ project: testInfo.project.name, viewport: page.viewportSize(), box }));
}

test('the crossing: band Crew, search, a person, their Service tab with no switches, and Manage access opens Personnel at them', async ({ page }, testInfo) => {
  await openApp(page);
  await openFromBand(page, 'crew');
  // The search narrows a list that had all three posts in it.
  await expect(crewRow(page, /Ezri/)).toBeVisible();
  await expect(crewRow(page, /Kira/)).toBeVisible();
  await expect(crewRow(page, /Vacant/)).toBeVisible();
  await findCrew(page).fill('science');
  await expect(findCrew(page)).toHaveValue('science');
  await expect(crewRow(page, /Ezri/)).toBeVisible();
  await expect(crewRow(page, /Kira/)).toHaveCount(0);

  await crewRow(page, /Ezri/).click();
  await openServiceTab(page);

  // Inspection only: a panel that was read and drawn its rows, with no switch among them.
  const panel = room(page).locator('[data-testid="capability-panel"]');
  await expect(panel).toBeVisible();
  await expect(panel).toHaveAttribute('data-mode', 'inspect');
  await expect(panel.getByText('file_reader', { exact: true }), 'the explicit grant is listed').toBeVisible();
  await expect(panel.locator('[aria-pressed]')).toHaveCount(0);
  await expect(panel.getByRole('button')).toHaveCount(0);

  // Tool access lists what the service record resolved; file_reader is also the one explicit grant, so it is there twice.
  await expect(page.getByText('TOOL ACCESS (2)', { exact: true })).toBeVisible();
  await expect(page.getByText('web_search', { exact: true })).toHaveCount(1);
  await expect(page.getByText('file_reader', { exact: true })).toHaveCount(2);

  // Personnel is shut until the button opens it, and then it is at Ezri.
  const personnel = page.locator('[data-testid="personnel-console"]');
  await expect(personnel, 'Personnel is closed before the button is used').toHaveAttribute('inert', '');
  await page.getByRole('button', { name: 'Manage access in Personnel' }).click();
  await expect(personnel).not.toHaveAttribute('inert');
  const recordPane = page.locator('[data-testid="personnel-record-pane"]');
  await reportRecordPane(page, testInfo, recordPane);
  await expect(recordPane).toContainText('Ezri');
  await expect(recordPane).not.toContainText('Select a crew member');
  // Personnel keeps the access controls the Service tab has none of (:374, no button at all). Since AD-1312 S4 (S4-D3) they
  // are draft openers marked data-access-opener, not aria-pressed switches (pin P8).
  await expect(recordPane.locator('[data-access-opener]').first()).toBeVisible();

  // The journey read the Service tab's two routes and Personnel's roster, and wrote nothing (the hook after the test).
  await expect.poll(() => isolation.deliveries.map(delivery => delivery.key))
    .toEqual(expect.arrayContaining([CAPABILITIES, RECORD, PERSONNEL_ROSTER]));
});

test('a crew list that cannot be read says so, and Retry recovers', async ({ page }) => {
  const ontologyDown = { error: 'Ontology not initialized' };
  let reads = 0;
  answers.set(MANIFEST, () => (++reads === 1 ? fixtureStatus(503, ontologyDown) : crewManifest));
  await openApp(page);
  await openFromBand(page, 'crew');

  const status = crewListStatus(page);
  await expect(status).toBeVisible();
  await expect(status).toHaveText('Crew list: Unavailable. Retry the request.');
  await expect(page.getByText('Loading...')).toHaveCount(0);
  // The failure is the one the fixture sent, and nothing was listed.
  await expect.poll(() => deliveredTo(MANIFEST)).toEqual([{ status: 503, json: ontologyDown }]);
  await expect(crewRow(page, /Ezri/)).toHaveCount(0);

  const retry = rosterPanel(page).getByRole('button', { name: 'Retry Crew list' });
  await expect(retry).toBeVisible();
  await retry.click();
  await expect(crewRow(page, /Ezri/)).toBeVisible();
  await expect(status).toHaveCount(0);
  await expect.poll(() => deliveredTo(MANIFEST)).toEqual([{ status: 503, json: ontologyDown }, crewManifest]);
});

test('availability unknown, recently active and an unfilled post', async ({ page }) => {
  await openApp(page);
  await openFromBand(page, 'crew');

  const ezri = crewRow(page, /Ezri/);
  const kira = crewRow(page, /Kira/);
  const vacant = crewRow(page, /Vacant/);
  const dots = '[data-testid="presence-dot"]';
  // The presence reading arrived (Ezri's dot is the first to say so) before anyone is said to have none.
  await expect(ezri.getByRole('img', { name: 'Recently active' })).toBeVisible();
  await expect.poll(() => deliveredTo(PRESENCE)).toContainEqual({ presence: { [EZRI.id]: 'working' } });
  await expect(page.getByRole('status', { name: 'Availability status' })).toHaveCount(0);
  await expect(kira.getByRole('img', { name: 'Availability unknown' })).toBeVisible();

  await expect(vacant).toBeVisible();
  await expect(vacant).toBeDisabled();
  await expect(vacant).toContainText('Not filled');
  // The two filled posts each hold a dot, so the unfilled post holding none is a difference.
  await expect(ezri.locator(dots)).toHaveCount(1);
  await expect(kira.locator(dots)).toHaveCount(1);
  await expect(vacant.locator(dots)).toHaveCount(0);
});

test('tool access that cannot be read says so, and the explicit list still shows', async ({ page }) => {
  const recordDown = { detail: 'Agent capital service not available' };
  answers.set(RECORD, () => fixtureStatus(503, recordDown));
  await openApp(page);
  await openFromBand(page, 'crew');
  await expect(crewRow(page, /Ezri/)).toBeVisible();
  await crewRow(page, /Ezri/).click();
  await openServiceTab(page);

  const status = page.getByRole('status', { name: 'Tool access status' });
  await expect(status).toBeVisible();
  await expect(status).toHaveText('Tool access: Unavailable. Retry the request.');
  // The record read was refused with the fixture's 503, and the list that needs it is not drawn.
  await expect.poll(() => deliveredTo(RECORD)).toContainEqual({ status: 503, json: recordDown });
  await expect(page.getByText(/^TOOL ACCESS \(\d+\)$/)).toHaveCount(0);

  await expect(page.getByText('EXPLICIT TOOL GRANTS AND RESTRICTIONS (1)', { exact: true })).toBeVisible();
  await expect(room(page).locator('[data-testid="capability-panel"]').getByText('file_reader', { exact: true })).toBeVisible();
});
