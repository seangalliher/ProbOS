import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { EZRI, KIRA, installIssue1369Isolation, type Issue1369IsolationEvidence } from './_helpers';

/* AD-1312 slice 4: what only a real browser can show about administration in context.
 *
 * E1 walks Personnel by keyboard with the Bridge open: the Personnel station action opens it, a roster row selects Ezri, the opener of her
 * restricted skill opens a one-change draft with focus on Discard, Escape closes the draft and returns focus to the opener while Personnel
 * stays open, and a second Escape closes Personnel and returns focus to the station action. With the Bridge closed it measures Personnel's
 * box at each width (full width under the band at 390, inside the window below it from 768), that nothing scrolls sideways, that every band
 * item and the Dock (or Undock) and Close controls are reachable by `elementFromPoint` (the controls also at least 24 by 24), the stacked
 * layout at 390 and after Dock at 1440, that an open draft fits the record pane, and the widths of the two crew pickers (Tool Certs and
 * Roles). E2 opens Metrics and the Ship's Locker from their stations by keyboard (focus moves in, Escape closes and returns focus to the
 * station action); with the Bridge closed the Locker leaves the band reachable, and Metrics' Refresh and Close are reachable and lie inside
 * its window. E3 opens Ezri's Health tab: ArrowRight on the cooldown slider opens the draft with focus kept on the slider and nothing sent,
 * and Escape closes it with the interval unchanged and the room still open. The boxes are reported next to the measurement's section 3 and
 * 5 cells, never asserted against them. jsdom has no layout, does not perform native Tab traversal and keeps focus on a button that has
 * become disabled; these journeys run Chromium against Vite's development modules, not a production build.
 * Every test runs at 390, 768 and 1440; below 900 px the band's items sit in the Navigate list.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2-host.spec.ts): it answers a request
 * from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything else.
 * Each test ends with `escapedHttp`, `escapedSockets`, `browserErrors` and `deniedHttp` empty, no write request (POST, PUT, PATCH
 * or DELETE) delivered or denied, and the read that anchors the test delivered: these tests write nothing to the server (no draft
 * is applied).
 * Run only with playwright.ad1312s4.config.ts (port 5223, no proxy).
 *
 * The setup below (assetPaths, the warm-up, the first-load fixtures, attachJson, reportOnly, the hooks, nav, navigateToggle, boxOf,
 * overflowing, tabUntilFocused and settle) is a local copy of ad1312s3-settings.spec.ts. It differs in five places: the app state names
 * the members these walks read, the fixtures add every read they make (GET /api/system/services included: expanding Engineering mounts
 * useServiceStatus), the Settings locators are not copied, the hooks also require deniedHttp empty, and assetPaths also allows Vite's
 * client env module at its real /@fs/ path, because ui/node_modules may be a junction into another worktree's install. */

const generation = '13120000000000000004000000000004';
const telemetry: { profile: Record<string, unknown> } = JSON.parse(
  readFileSync(new URL('./fixtures/issue1370-telemetry.json', import.meta.url), 'utf8'),
);
// Ezri as a crew member whose proactive-cooldown override is 300 s (the Health tab's slider reads "5 min").
const ezriProfile = {
  ...telemetry.profile, id: EZRI.id, callsign: 'Ezri', displayName: 'Ezri', rank: 'lieutenant', trust: 0.72, proactiveCooldown: 300,
};

const NARROW_BELOW = 900;
const SIZE_FLOOR = 24;

type OpenFlag = 'bridgeOpen' | 'personnelConsoleOpen' | 'behavioralMetricsOpen' | 'shipsLockerOpen';

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
  bridgeOpen: boolean;
  personnelConsoleOpen: boolean;
  behavioralMetricsOpen: boolean;
  shipsLockerOpen: boolean;
  openAgentProfile: (agentId: string) => void;
  openPersonnelConsole: (agentId?: string) => void;
  openBehavioralMetrics: () => Promise<void>;
}

interface AppWindow extends Window {
  __store: {
    getState: () => AppState;
    setState: (partial: Partial<AppState>) => void;
  };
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
  if (!baseURL) throw new Error('The isolated ad1312s4 config must supply baseURL');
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

const ROSTER = 'GET /api/crew/roster';
const RECORD = `GET /api/crew/${EZRI.id}/record`;
const CAPABILITIES = `GET /api/agent/${EZRI.id}/capabilities`;
const PROFILE = `GET /api/agent/${EZRI.id}/profile`;
const METRICS = 'GET /api/behavioral-metrics';
const METRICS_HISTORY = 'GET /api/behavioral-metrics/history?limit=20';
const CATALOG = 'GET /api/tools/catalog';
const PACKS = 'GET /api/packs';
const TOOLS = 'GET /api/tools';
const ROLES = 'GET /api/crew/roles';

// GET /api/config, which the app reads when it mounts: a snapshot with no sections is a valid answer (isConfigSnapshot).
const configSnapshot = {
  config: { system: { name: 'Fixture', version: '0.0.0', log_level: 'INFO' } },
  secret_present: {}, sections: [], domain_counts: {}, domain_order: [], section_count: 0,
  config_path: 'fixture.yaml', uptime_seconds: 1, csrf_token: 'fixture',
};

// The Personnel roster (the shape of CrewPersonnelConsole.test.tsx): two people, Ezri first in her department's group.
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

// Ezri's service record, in the members isCrewRecord accepts: a trust, three cognitive skills, a duty, an assignment and a billet.
const ezriRecord = {
  agent_id: EZRI.id, callsign: 'Ezri', department: 'science', rank: 'lieutenant', agency_level: 'lieutenant', trust: 0.7523,
  skill_count: 2, cognitive_skill_count: 3, tool_count: 3, duty_count: 1, episode_count: 4,
  cognitive_skills: [
    { skill_id: 'summarize', name: 'summarize', description: 'Condense a long report' },
    { skill_id: 'triage', name: 'triage', description: 'Rank incoming requests' },
    { skill_id: 'forecast', name: 'forecast', description: 'Project a trend forward' },
  ],
  tools: ['file_reader', 'web_search', 'db_query'],
  duties: [{ duty_id: 'sensor-sweep', description: 'Sweep the sensor array', interval_seconds: 3600, priority: 3 }],
  active_assignments: [{ id: 'assignment-1', title: 'Survey the nebula', status: 'active' }],
  billet: { billet_id: 'science-officer', title: 'Science Officer', qualified: true, missing_qualifications: [] },
  vision_capable: false,
};

// What GET /api/agent/{id}/capabilities lists for Ezri (isCapabilitiesBody): the tool and the skill with a restriction on file, and a
// mesh capability she serves, two she may request and one that is restricted.
const mesh = (id: string, served: boolean, granted: boolean, source: string, requiresConsensus = false) => ({
  id, name: id, description: `Mesh capability ${id}`, requires_consensus: requiresConsensus, tier: 'core', origin: 'built_in',
  reachable: true, served, granted, source,
});
const capabilities = {
  tools: [
    { id: 'file_reader', name: 'file_reader', granted: true, source: 'grant', origin: 'built_in', permission: 'read', grant_id: 'grant-file-reader' },
    { id: 'web_search', name: 'web_search', granted: true, source: 'grant', origin: 'built_in', permission: 'read', grant_id: 'grant-web-search' },
    { id: 'db_query', name: 'db_query', granted: false, source: 'restriction', origin: 'built_in', permission: 'read', grant_id: 'restriction-db-query' },
  ],
  skills: [
    { id: 'summarize', name: 'summarize', granted: true, source: 'dept_default' },
    { id: 'triage', name: 'triage', granted: true, source: 'grant' },
    { id: 'forecast', name: 'forecast', granted: false, source: 'restriction' },
  ],
  mesh_intents: [
    mesh('do_science', true, true, 'role_default'),
    mesh('run_python', false, true, 'role_default'),
    mesh('consensus_write', false, true, 'role_default', true),
    mesh('web_fetch', false, false, 'restriction'),
  ],
};

// Tool certifications (isCertificationsPayload), skills (isSkillsPayload) and the skill registry (isRegistryPayload).
const ezriCertifications = {
  certifications: [
    { grant_id: 'grant-file-reader', tool_id: 'file_reader', permission: 'read', is_restriction: false, reason: 'Standing duty', issued_by: 'captain' },
    { grant_id: 'restriction-db-query', tool_id: 'db_query', permission: 'read', is_restriction: true, reason: 'Under review', issued_by: 'captain' },
  ],
};
const ezriSkills = {
  skills: [
    { skill_id: 'navigation', name: 'Navigation', category: 'core', proficiency: 3, proficiency_label: 'APPLY' },
    { skill_id: 'spectroscopy', name: 'Spectroscopy', category: 'science', proficiency: 2, proficiency_label: 'ASSIST' },
  ],
};
const skillRegistry = {
  skills: [
    { skill_id: 'navigation', name: 'Navigation', category: 'core' },
    { skill_id: 'spectroscopy', name: 'Spectroscopy', category: 'science' },
    { skill_id: 'triage', name: 'Triage', category: 'medical' },
  ],
};

// One pending capability request, for Ezri (isCapabilityRequestView: a pending request cannot be retried).
const ezriRequest = {
  id: 'request-ezri-1', agent_id: EZRI.id, kind: 'grant', target: 'web_fetch', rationale: 'Needed to read the survey archive',
  work_item_id: null, status: 'pending', created_at: 1_789_437_000, decided_at: null, decided_by: '', decision_reason: '',
  payload: null, can_retry_fulfilment: false,
};

// Behavioral metrics (isBehavioralMetricsLatest and isBehavioralMetricsHistory): the latest snapshot and three earlier ones.
const behavioralSnapshot = (timestamp: number, quality: number) => ({
  timestamp, frame_diversity_score: 0.62, synthesis_rate: 0.41, cross_dept_trigger_rate: 0.33, anchor_grounded_rate: 0.71,
  behavioral_quality_score: quality, convergence_correctness_rate: 0.58, threads_analyzed: 12,
  department_representation: { science: 0.6, security: 0.4 },
});
const latestMetrics = { status: 'ok', ...behavioralSnapshot(1_789_437_300, 0.55) };
const metricsHistory = {
  snapshots: [
    behavioralSnapshot(1_789_436_400, 0.48), behavioralSnapshot(1_789_436_700, 0.51), behavioralSnapshot(1_789_437_000, 0.55),
  ],
};

// The Ship's Locker (isCatalogBody and isPacksInventory): four tools, two skills, two mesh capabilities, one MCP server, and two packs.
const lockerCatalog = {
  tools: [
    { id: 'file_reader', name: 'file_reader', origin: 'built_in', held_by: [EZRI.id, KIRA.id] },
    { id: 'web_search', name: 'web_search', origin: 'built_in', held_by: [EZRI.id] },
    { id: 'db_query', name: 'db_query', origin: 'built_in', held_by: [] },
    { id: 'sensor_sweep', name: 'sensor_sweep', origin: 'built_in', held_by: [KIRA.id] },
  ],
  skills: [
    { id: 'summarize', name: 'summarize', department: 'science', held_by: [EZRI.id] },
    { id: 'triage', name: 'triage', held_by: [] },
  ],
  mesh_intents: [
    { id: 'run_python', name: 'run_python', tier: 'core', requires_consensus: false },
    { id: 'consensus_write', name: 'consensus_write', tier: 'core', requires_consensus: true },
  ],
  mcp_servers: [{ url: 'http://127.0.0.1:9000/mcp' }],
  counts: { tools: 4, skills: 2, mesh_intents: 2, mcp_servers: 1 },
};
const packsInventory = {
  enabled: true,
  packs: [
    { name: 'demo-pack', version: '1.0.0', description: 'A demonstration pack', ok: true, error: null, has_hooks: false, has_mcp: false },
    { name: 'broken-pack', ok: false, error: 'manifest is not valid JSON' },
  ],
  counts: { total: 2, valid: 1, error: 1 },
};

// The two crew pickers' own reads: the tool catalog that Tool Certs lists (GET /api/tools), and the role templates that Roles lists
// (fetchRolesApi reads `roles` and takes any array; no row is needed to measure the picker).
const toolsCatalog = {
  tools: [{ tool_id: 'file_reader', name: 'file_reader', tool_type: 'built_in', description: 'Read a file', domain: 'general', department: '', enabled: true }],
};
const noRoles = { roles: [] };

// Exact keys only. The first 23 keys are 3a's first-load entries (ad1308s3a-lifecycle.spec.ts), with Ezri for its Alpha and
// without its Beta: each answers a read that the app, the Bridge, the Ward Room, the Work Board or the quarters make when a
// test opens them. The next keys are the reads the first runs of S3 showed denied (the two badges every test mounts and the
// profile room E3 opens) and the app's own config read. The rest are this spec's: Personnel's, the Bridge's, Metrics', the
// Locker's and the two crew pickers'.
function fixtures(): Map<string, () => unknown> {
  const answer = (body: unknown) => () => body;
  return new Map<string, () => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    [PROFILE, answer(ezriProfile)],
    [`GET /api/agent/${EZRI.id}/chat/history`, answer({ memories: [] })],
    ['GET /api/hearing/state', answer(emptyHearing)],
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/build/queue', answer({ status: 'ok', items: [], active_count: 0 })],
    ['GET /api/capability-requests/actionable', answer({ view: 'actionable', requests: [ezriRequest] })],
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
    ['GET /api/system/extensions', answer({ commercial_loaded: false, providers: [], hooks: [], pre_intent_auth_hooks: [] })],
    ['GET /api/perception/budget', answer({
      session_id: 'fixture', calls_this_session: {}, calls_today: {}, total_session: 0, total_today: 0,
      session_ceiling_estimate: 0, next_allowed_in_seconds: 0, consumer_wired: false,
    })],
    ['GET /api/voice/health', answer({ primary_stt: 'browser', engine: 'browser', backend_available: false, healthy: false })],
    ['GET /api/lessons/status', answer({ enabled: false, agents: [], timeline_id: null, lesson: null })],
    ['GET /api/templates', answer({ templates: [] })],
    [`GET /api/work-items?assigned_to=${EZRI.id}&limit=101`, answer(emptyWorkPage)],
    [`GET /api/work-items?assigned_to=${EZRI.id}&status=done&limit=11`, answer(emptyWorkPage)],
    ['GET /api/config', answer(configSnapshot)],
    ['GET /api/system/services', answer({ services: [] })],
    [ROSTER, answer(personnelRoster)],
    [RECORD, answer(ezriRecord)],
    [CAPABILITIES, answer(capabilities)],
    [`GET /api/crew/${EZRI.id}/tools`, answer(ezriCertifications)],
    [`GET /api/crew/${EZRI.id}/skills`, answer(ezriSkills)],
    ['GET /api/skills/registry', answer(skillRegistry)],
    [`GET /api/crew/${EZRI.id}/standing-orders`, answer({ tiers: [] })],
    [`GET /api/crew/${EZRI.id}/directives`, answer({ directives: [] })],
    [METRICS, answer(latestMetrics)],
    [METRICS_HISTORY, answer(metricsHistory)],
    [CATALOG, answer(lockerCatalog)],
    [PACKS, answer(packsInventory)],
    [TOOLS, answer(toolsCatalog)],
    [ROLES, answer(noRoles)],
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
// The read that shows the running test reached the fixtured server; each test sets it first.
let anchor: string;
// The Tab and Shift+Tab walks of the running test, as `tabUntilFocused` made them; attached to the test's output.
let tabWalks: { target: string; backwards: boolean; presses: number }[];

// `page` is requested first so its blank document exists before the init scripts are registered:
// they read localStorage, which a blank document denies.
test.beforeEach(async ({ page: _page, context, baseURL }) => {
  if (!baseURL) throw new Error('The isolated ad1312s4 config must supply baseURL');
  tabWalks = [];
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [EZRI, KIRA], generation, assetPaths, fixtures: fixtures(),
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
  expect(denied, 'no read was denied: every read the journey made has a fixture').toEqual([]);
  // A check over an empty record proves nothing: the journey reached the fixtured server before the record is read.
  expect(delivered, `the journey reached the fixtured server at ${anchor}`).toContain(anchor);
  expect([...delivered, ...denied].filter(key => WRITE_REQUEST.test(key)), 'no write request was delivered or denied').toEqual([]);
});

const wasDelivered = (key: string): boolean => isolation.deliveries.some(delivery => delivery.key === key);

const rosterHolds = (page: Page, agentId: string) => page.evaluate(
  id => (window as unknown as AppWindow).__store.getState().agents.has(id), agentId,
);
const storeFlag = (page: Page, flag: OpenFlag): Promise<boolean> => page.evaluate(
  name => (window as unknown as AppWindow).__store.getState()[name], flag,
);

const nav = (page: Page): Locator => page.locator('nav[aria-label="Ship navigation"]');
const navigateToggle = (page: Page): Locator => nav(page).getByRole('button', { name: 'Navigate', exact: true });
const viewportWidth = (page: Page): number => page.viewportSize()?.width ?? 0;
const isWide = (page: Page): boolean => viewportWidth(page) >= NARROW_BELOW;
const focusIn = (container: Locator): Promise<boolean> => container.evaluate(el => el.contains(document.activeElement));

const byId = (scope: Locator, id: string): Locator => scope.locator(`[data-testid="${id}"]`);
const launcher = (page: Page): Locator => page.locator('#bridge-launcher');
const bridge = (page: Page): Locator => page.locator('#bridge-panel');
const stationAction = (page: Page, id: string): Locator => byId(bridge(page), id);
const personnelConsole = (page: Page): Locator => page.locator('[data-testid="personnel-console"]');
const metricsPanel = (page: Page): Locator => page.locator('[data-testid="behavioral-metrics-panel"]');
const lockerPanel = (page: Page): Locator => page.locator('[data-testid="ships-locker-panel"]');
const headerControl = (page: Page, name: string): Locator => personnelConsole(page).getByRole('button', { name, exact: true });

async function openApp(page: Page): Promise<void> {
  await page.goto('/#desktop');
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  await expect.poll(() => rosterHolds(page, EZRI.id)).toBe(true);
}

// Presses native Tab or Shift+Tab to a target that is not initially focused, up to limit presses. Callers must assert post-activation
// focus separately; this walk can recover from body focus.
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

// Opens the Bridge by keyboard (focus the launcher, press Enter). Asserts its own premises: it was closed, it is open, and focus is inside it.
async function openBridge(page: Page): Promise<void> {
  expect(await storeFlag(page, 'bridgeOpen'), 'the Bridge is closed before its launcher is used').toBe(false);
  await launcher(page).focus();
  await expect(launcher(page)).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(bridge(page), 'the Bridge is open').not.toHaveAttribute('inert');
  await expect.poll(() => focusIn(bridge(page)), { message: 'focus is inside the Bridge' }).toBe(true);
}

// A station mounts its actions only while its section is expanded: Tab to its disclosure and press Enter.
async function expandStation(page: Page, station: string): Promise<void> {
  const disclosure = bridge(page).locator(`[data-station="${station}"] button[aria-expanded]`).first();
  await expect(disclosure, `the ${station} station starts collapsed`).toHaveAttribute('aria-expanded', 'false');
  await tabUntilFocused(page, disclosure, { limit: 60 });
  await page.keyboard.press('Enter');
  await expect(disclosure, `the ${station} station is expanded`).toHaveAttribute('aria-expanded', 'true');
}

// Tabs to a station action and presses Enter: the window it opens is the caller's to check.
async function pressStationAction(page: Page, action: Locator): Promise<void> {
  await tabUntilFocused(page, action, { limit: 60 });
  await page.keyboard.press('Enter');
}

interface Box { left: number; top: number; right: number; bottom: number; width: number; height: number }
const boxOf = (target: Locator): Promise<Box> => target.evaluate(el => {
  const r = el.getBoundingClientRect();
  return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
});

// A box lies inside another, to half a pixel (layout rounds).
const lies = (inner: Box, outer: Box): boolean => (
  inner.left >= outer.left - 0.5 && inner.right <= outer.right + 0.5 && inner.top >= outer.top - 0.5 && inner.bottom <= outer.bottom + 0.5
);

interface Reach { inView: boolean; hit: boolean; covering: string }
// Whether the centre of a control is in the viewport and the pointer would land on the control (or inside it), and what covers it if not.
const reach = (target: Locator): Promise<Reach> => target.evaluate(el => {
  const r = el.getBoundingClientRect();
  const x = r.left + r.width / 2;
  const y = r.top + r.height / 2;
  const inView = x >= 0 && x <= window.innerWidth && y >= 0 && y <= window.innerHeight;
  const top = inView ? document.elementFromPoint(x, y) : null;
  const hit = top !== null && (top === el || el.contains(top));
  const covering = top === null ? 'nothing in view' : (top.closest('[data-testid]')?.getAttribute('data-testid') ?? top.tagName.toLowerCase());
  return { inView, hit, covering };
});

// The band: the Bridge launcher and every button, link or role=button in the ship navigation that is rendered (3 items below 900 px,
// 6 from 900 px), each with whether it is in view and reachable by the pointer.
const bandItems = (page: Page): Promise<(Reach & { label: string })[]> => page.evaluate(() => {
  const found = new Set<Element>(document.querySelectorAll([
    'nav[aria-label="Ship navigation"] button', 'nav[aria-label="Ship navigation"] a[href]',
    'nav[aria-label="Ship navigation"] [role="button"]', '#bridge-launcher',
  ].join(', ')));
  return [...found].filter(el => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  }).map(el => {
    const r = el.getBoundingClientRect();
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    const inView = x >= 0 && x <= window.innerWidth && y >= 0 && y <= window.innerHeight;
    const top = inView ? document.elementFromPoint(x, y) : null;
    const label = el.getAttribute('aria-label') || (el.textContent ?? '').trim().slice(0, 24) || el.id;
    return {
      label, inView, hit: top !== null && (top === el || el.contains(top)),
      covering: top === null ? 'nothing in view' : (top.closest('[data-testid]')?.getAttribute('data-testid') ?? top.tagName.toLowerCase()),
    };
  });
});

async function expectBandReachable(page: Page): Promise<void> {
  // Below 900 px the band lists three items only while the Navigate list is closed.
  if (!isWide(page)) await expect(navigateToggle(page), 'the Navigate list is closed').toHaveAttribute('aria-expanded', 'false');
  const band = await bandItems(page);
  const expected = isWide(page) ? 6 : 3;
  expect(band, `the band holds ${expected} items (${band.map(item => item.label).join(', ')})`).toHaveLength(expected);
  expect(band.filter(item => !item.inView || !item.hit), 'every band item is in view and reachable by elementFromPoint').toEqual([]);
}

// What scrolls sideways: the document, Personnel's window and its panes. Personnel not being open is reported too: a check over a window
// that is not there proves nothing.
const overflowing = (page: Page): Promise<string[]> => page.evaluate(() => {
  const root = document.documentElement;
  const offenders: string[] = [];
  if (root.scrollWidth > root.clientWidth) offenders.push('document');
  const personnel = document.querySelector('[data-testid="personnel-console"]');
  if (personnel === null || personnel.hasAttribute('inert')) offenders.push('personnel-console is not open');
  for (const id of [
    'personnel-console', 'personnel-roster-pane', 'personnel-record-pane', 'personnel-skills-pane', 'personnel-tools-pane',
    'personnel-roles-pane', 'personnel-clinical-pane',
  ]) {
    const node = document.querySelector(`[data-testid="${id}"]`);
    if (node !== null && node.scrollWidth > node.clientWidth + 1) offenders.push(id);
  }
  return offenders;
});

// Two animation frames before taking a layout sample; this is not a React commit/effect barrier.
const settle = (page: Page): Promise<void> => page.evaluate(
  () => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))),
);

interface Cell { x: number; y: number; w: number; h: number }
const cell = (x: number, y: number, w: number, h: number): Cell => ({ x, y, w, h });
const asCell = (box: Box): Cell => cell(box.left, box.top, box.width, box.height);
const rounded = (value: number): number => Math.round(value * 100) / 100;
const roundedCell = (value: Cell): Cell => cell(rounded(value.x), rounded(value.y), rounded(value.w), rounded(value.h));

// The measurement's section 3 cells (the base before S4, session d5af8105): x, y, width and height of Personnel's boxes. The floating
// default is the same at the three widths; the docked cell is the one at 1440, the only width where the walk presses Dock.
const SECTION_3_FLOATING: Record<string, Cell> = {
  container: cell(120, 80, 880, 660), header: cell(121, 81, 878, 41), tabs: cell(121, 122, 878, 35),
  roster: cell(121, 157, 260, 582), record: cell(381, 157, 618, 582),
  dock: cell(917, 0, 15, 15), maximize: cell(942, 0, 15, 15), close: cell(967, 0, 16, 16),
};
const SECTION_3_DOCKED_1440: Record<string, Cell> = {
  container: cell(920, 40, 520, 860), header: cell(921, 40, 519, 41), tabs: cell(921, 81, 519, 35),
  roster: cell(921, 116, 260, 784), record: cell(1181, 116, 259, 784),
  dock: cell(1383, 0, 15, 15), close: cell(1408, 0, 16, 16),
};

// Where each Personnel box is now, next to the measurement's cell for it. Reported, never asserted. The controls' y is not in the cells.
async function reportPersonnelBoxes(page: Page, testInfo: TestInfo, state: 'floating' | 'docked'): Promise<void> {
  const root = personnelConsole(page);
  const names = state === 'floating'
    ? { dock: 'Dock Crew Personnel Console', maximize: 'Maximize Crew Personnel Console', close: 'Close Crew Personnel Console' }
    : { dock: 'Undock Crew Personnel Console', close: 'Close Crew Personnel Console' };
  const measured: Record<string, Box> = {
    container: await boxOf(root),
    header: await boxOf(root.locator(':scope > div').first()),
    tabs: await boxOf(byId(root, 'personnel-view-tabs')),
    roster: await boxOf(byId(root, 'personnel-roster-pane')),
    record: await boxOf(byId(root, 'personnel-record-pane')),
  };
  for (const [key, name] of Object.entries(names)) measured[key] = await boxOf(headerControl(page, name));
  const section3 = state === 'floating' ? SECTION_3_FLOATING : SECTION_3_DOCKED_1440;
  const rows = Object.fromEntries(Object.entries(measured).map(([key, box]) => {
    const now = roundedCell(asCell(box));
    const was = section3[key];
    const controlRow = key === 'dock' || key === 'maximize' || key === 'close';
    return [key, {
      now: controlRow ? { x: now.x, w: now.w, h: now.h } : now,
      section3: was === undefined ? null : (controlRow ? { x: was.x, w: was.w, h: was.h } : was),
    }];
  }));
  await reportOnly(testInfo, `personnel-boxes-${state}`, JSON.stringify({ project: testInfo.project.name, viewport: page.viewportSize(), rows }));
}

// The two header controls the Captain needs: in view, reachable by the pointer, and at least 24 by 24 (WCAG 2.2 SC 2.5.8).
async function expectHeaderControls(page: Page, dockName: string): Promise<void> {
  for (const name of [dockName, 'Close Crew Personnel Console']) {
    const control = headerControl(page, name);
    await expect(control, `${name} is there`).toHaveCount(1);
    const seen = await reach(control);
    expect(seen.inView, `${name} is in view`).toBe(true);
    expect(seen.hit, `${name} is reachable by elementFromPoint (covered by ${seen.covering})`).toBe(true);
    const box = await boxOf(control);
    expect(box.width, `${name} is at least ${SIZE_FLOOR} wide`).toBeGreaterThanOrEqual(SIZE_FLOOR);
    expect(box.height, `${name} is at least ${SIZE_FLOOR} tall`).toBeGreaterThanOrEqual(SIZE_FLOOR);
  }
}

test('E1 Personnel: the keyboard walk with the Bridge open, then its box, the band, the header controls and the crew pickers with the Bridge closed', async ({ page }, testInfo) => {
  anchor = RECORD;
  const console_ = personnelConsole(page);
  await openApp(page);

  // Part A, the Bridge open: station action, roster row, the restricted skill's opener, then both Escapes.
  await openBridge(page);
  await expandStation(page, 'personnel');
  const personnelAction = stationAction(page, 'personnel-toggle');
  expect(await storeFlag(page, 'personnelConsoleOpen'), 'Personnel is closed before its station action is pressed').toBe(false);
  await pressStationAction(page, personnelAction);
  await expect(console_, 'Personnel is open').not.toHaveAttribute('inert');
  expect(await storeFlag(page, 'personnelConsoleOpen')).toBe(true);
  await expect.poll(() => focusIn(console_), { message: 'focus is inside Personnel' }).toBe(true);

  const ezriRow = byId(console_, 'personnel-roster-row-ezri');
  await tabUntilFocused(page, ezriRow);
  await page.keyboard.press('Enter');
  await expect(ezriRow, "Ezri's row is the current one").toHaveAttribute('aria-current', 'true');
  const opener = byId(console_, 'cap-toggle-skill-forecast');
  await expect(opener, "Ezri's capabilities are read: her restricted skill has its opener").toBeVisible();
  await expect(opener).toHaveAttribute('aria-expanded', 'false');
  await tabUntilFocused(page, opener, { limit: 80 });
  await page.keyboard.press('Enter');
  const strip = byId(console_, 'cap-draft');
  await expect(strip, 'the opener opens the draft strip').toBeVisible();
  await expect(byId(strip, 'cap-draft-cancel'), 'focus is on Discard').toBeFocused();
  await page.keyboard.press('Escape');
  await expect(strip, 'Escape closes the strip').toHaveCount(0);
  await expect(opener, 'focus is on the opener').toBeFocused();
  expect(await storeFlag(page, 'personnelConsoleOpen'), 'Personnel is still open').toBe(true);
  await expect(console_).not.toHaveAttribute('inert');
  await page.keyboard.press('Escape');
  await expect(console_, 'the second Escape closes Personnel').toHaveAttribute('inert', '');
  expect(await storeFlag(page, 'personnelConsoleOpen')).toBe(false);
  await expect(personnelAction, 'focus is on the station action').toBeFocused();

  // Part B, the Bridge closed: Escape with focus on a station action closes the Bridge.
  await page.keyboard.press('Escape');
  await expect.poll(() => storeFlag(page, 'bridgeOpen'), { message: 'Escape closed the Bridge' }).toBe(false);
  await expect(bridge(page)).toHaveAttribute('inert', '');
  await page.evaluate(id => (window as unknown as AppWindow).__store.getState().openPersonnelConsole(id), EZRI.id);
  await expect(console_, 'Personnel is open again').not.toHaveAttribute('inert');
  await expect(ezriRow, "Ezri's row is current").toHaveAttribute('aria-current', 'true');
  await expect(opener, "Ezri's record and capabilities are shown").toBeVisible();
  const width = viewportWidth(page);
  const height = page.viewportSize()?.height ?? 0;
  const recordPane = byId(console_, 'personnel-record-pane');
  const rosterPane = byId(console_, 'personnel-roster-pane');

  // The restricted skill's draft lies inside the record pane horizontally (its opener focused, Enter pressed, Escape to close it).
  const expectStripInsideRecordPane = async (where: string): Promise<void> => {
    await opener.focus();
    await expect(opener).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(strip, `${where}: the strip is open`).toBeVisible();
    await expect(byId(strip, 'cap-draft-cancel'), `${where}: focus is on Discard`).toBeFocused();
    const stripBox = await boxOf(strip);
    const paneBox = await boxOf(recordPane);
    expect(
      stripBox.left >= paneBox.left - 0.5 && stripBox.right <= paneBox.right + 0.5,
      `${where}: the strip lies inside the record pane horizontally ${JSON.stringify({ strip: stripBox, pane: paneBox })}`,
    ).toBe(true);
    await page.keyboard.press('Escape');
    await expect(strip, `${where}: Escape closes the strip`).toHaveCount(0);
    await expect(opener).toBeFocused();
  };

  await settle(page);
  const floating = await boxOf(console_);
  if (width < 768) {
    expect(floating.left, 'at 390 Personnel is full width: its left edge is the window edge').toBeCloseTo(0, 0);
    expect(floating.right, 'at 390 Personnel is full width: its right edge is the window edge').toBeCloseTo(width, 0);
    expect(floating.top, 'at 390 Personnel starts under the band, from top 40').toBeCloseTo(40, 0);
    expect(floating.bottom, 'at 390 Personnel ends at the window bottom').toBeLessThanOrEqual(height + 0.5);
  } else {
    expect(
      floating.left >= -0.5 && floating.right <= width + 0.5 && floating.top >= 40 - 0.5 && floating.bottom <= height + 0.5,
      `at ${width} Personnel lies inside the window below the band ${JSON.stringify(floating)}`,
    ).toBe(true);
  }
  expect(await overflowing(page), 'nothing scrolls sideways').toEqual([]);
  await expectBandReachable(page);
  await expectHeaderControls(page, 'Dock Crew Personnel Console');
  if (width < 640) {
    expect((await boxOf(rosterPane)).bottom, 'at 390 the stacked roster ends above the record').toBeLessThanOrEqual((await boxOf(recordPane)).top + 0.5);
  }
  await reportPersonnelBoxes(page, testInfo, 'floating');
  await expectStripInsideRecordPane('floating');

  if (width >= 1440) {
    await headerControl(page, 'Dock Crew Personnel Console').focus();
    await expect(headerControl(page, 'Dock Crew Personnel Console')).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(console_, 'Dock docks Personnel').toHaveAttribute('data-mode', 'docked');
    await settle(page);
    const docked = await boxOf(console_);
    expect(
      docked.left >= -0.5 && docked.right <= width + 0.5 && docked.top >= 40 - 0.5 && docked.bottom <= height + 0.5,
      `docked, Personnel lies inside the window below the band ${JSON.stringify(docked)}`,
    ).toBe(true);
    expect(await overflowing(page), 'nothing scrolls sideways when docked').toEqual([]);
    await expectBandReachable(page);
    await expectHeaderControls(page, 'Undock Crew Personnel Console');
    expect(
      (await boxOf(rosterPane)).bottom, 'docked, the stacked roster ends above the record',
    ).toBeLessThanOrEqual((await boxOf(recordPane)).top + 0.5);
    await reportPersonnelBoxes(page, testInfo, 'docked');
    await expectStripInsideRecordPane('docked');
  }

  // The two crew pickers keep their minimum widths: Tool Certs' wrapper is 200 px, Roles' field 240 px.
  const pickers: { view: string; select: string; floor: number; reads: string[] }[] = [
    { view: 'tools', select: 'tool-agent-select', floor: 199.5, reads: [TOOLS] },
    { view: 'roles', select: 'role-agent-select', floor: 239.5, reads: [ROLES] },
  ];
  for (const { view, select, floor, reads } of pickers) {
    const tab = byId(console_, `personnel-tab-${view}`);
    await tab.focus();
    await expect(tab).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(tab, `the ${view} view is pressed`).toHaveAttribute('aria-pressed', 'true');
    const picker = byId(console_, select);
    await expect(picker, `the ${view} view shows its crew picker`).toBeVisible();
    // The picker lists the roster once its read was answered; its width is measured after that.
    await expect(picker.locator('option'), `the ${view} picker lists the placeholder and the two crew`).toHaveCount(3);
    for (const read of reads) await expect.poll(() => wasDelivered(read), { message: `${read} was delivered` }).toBe(true);
    await settle(page);
    const pickerBox = await boxOf(picker);
    expect(pickerBox.width, `${select} is at least ${floor} px wide at ${width} (it is ${pickerBox.width})`).toBeGreaterThanOrEqual(floor);
    expect(await overflowing(page), `nothing scrolls sideways in the ${view} view`).toEqual([]);
    await reportOnly(testInfo, `${select}-box`, JSON.stringify({ project: testInfo.project.name, viewport: page.viewportSize(), box: pickerBox }));
  }
});

// The measurement's section 5 cells (the base before S4): the Metrics window (inset 60) and its two controls, and the Locker.
const SECTION_5: Record<string, { metrics: Cell; refreshX: number; closeX: number; locker: Cell; lockerCloseX: number }> = {
  w390: { metrics: cell(60, 60, 270, 724), refreshX: 428.92, closeX: 467.92, locker: cell(0, 0, 390, 844), lockerCloseX: 355.61 },
  w768: { metrics: cell(60, 60, 648, 904), refreshX: 623.39, closeX: 662.39, locker: cell(0, 0, 768, 1024), lockerCloseX: 722 },
  w1440: { metrics: cell(60, 60, 1320, 780), refreshX: 1295.39, closeX: 1334.39, locker: cell(0, 0, 1440, 900), lockerCloseX: 1394 },
};

test("E2 Metrics and the Ship's Locker: opened from their stations by keyboard, Escape returns focus, and with the Bridge closed the band is clear and Metrics' controls are in reach", async ({ page }, testInfo) => {
  anchor = METRICS;
  await openApp(page);

  // Part A, the Bridge open: each opens from its station action and takes focus; Escape closes it and returns focus to the action.
  await openBridge(page);
  await expandStation(page, 'personnel');
  const metricsAction = stationAction(page, 'behavioral-metrics-toggle');
  expect(await storeFlag(page, 'behavioralMetricsOpen'), 'Metrics is closed before its station action is pressed').toBe(false);
  await pressStationAction(page, metricsAction);
  await expect(metricsPanel(page), 'Metrics is open').toBeVisible();
  await expect.poll(() => focusIn(metricsPanel(page)), { message: 'focus is inside Metrics' }).toBe(true);
  await expect(metricsPanel(page).locator('[data-testid="behavioral-metrics-tiles"]'), "Metrics' tiles are drawn from the fixtures").toBeVisible();
  await page.keyboard.press('Escape');
  await expect(metricsPanel(page), 'Escape closes Metrics').toHaveCount(0);
  expect(await storeFlag(page, 'behavioralMetricsOpen')).toBe(false);
  await expect(metricsAction, 'focus returns to the Metrics station action').toBeFocused();
  expect(await storeFlag(page, 'bridgeOpen'), 'the Bridge stays open').toBe(true);

  await expandStation(page, 'engineering');
  const lockerAction = stationAction(page, 'ships-locker-toggle');
  expect(await storeFlag(page, 'shipsLockerOpen'), "the Locker is closed before its station action is pressed").toBe(false);
  await pressStationAction(page, lockerAction);
  await expect(lockerPanel(page), "the Ship's Locker is open").toBeVisible();
  await expect.poll(() => focusIn(lockerPanel(page)), { message: "focus is inside the Ship's Locker" }).toBe(true);
  await expect(lockerPanel(page).locator('[data-testid="locker-tool-file_reader"]'), "the Locker's catalog is drawn from the fixtures").toBeVisible();
  await page.keyboard.press('Escape');
  await expect(lockerPanel(page), "Escape closes the Ship's Locker").toHaveCount(0);
  expect(await storeFlag(page, 'shipsLockerOpen')).toBe(false);
  await expect(lockerAction, "focus returns to the Ship's Locker station action").toBeFocused();
  expect(await storeFlag(page, 'bridgeOpen'), 'the Bridge stays open').toBe(true);

  // Part B, the Bridge closed: Escape with focus on a station action closes the Bridge.
  await page.keyboard.press('Escape');
  await expect.poll(() => storeFlag(page, 'bridgeOpen'), { message: 'Escape closed the Bridge' }).toBe(false);
  await expect(bridge(page)).toHaveAttribute('inert', '');
  const cells = SECTION_5[testInfo.project.name];

  await page.evaluate(() => (window as unknown as AppWindow).__store.setState({ shipsLockerOpen: true }));
  await expect(lockerPanel(page), "the Ship's Locker is open").toBeVisible();
  await expect.poll(() => focusIn(lockerPanel(page)), { message: "focus is inside the Ship's Locker" }).toBe(true);
  await expect(lockerPanel(page).locator('[data-testid="locker-tool-file_reader"]')).toBeVisible();
  await settle(page);
  await expectBandReachable(page);
  await reportOnly(testInfo, 'lockers-boxes', JSON.stringify({
    project: testInfo.project.name, viewport: page.viewportSize(),
    now: { locker: roundedCell(asCell(await boxOf(lockerPanel(page)))), close: roundedCell(asCell(await boxOf(byId(lockerPanel(page), 'ships-locker-close')))) },
    section5: { locker: cells?.locker, closeX: cells?.lockerCloseX },
  }));
  await page.keyboard.press('Escape');
  await expect(lockerPanel(page), "Escape closes the Ship's Locker").toHaveCount(0);
  expect(await storeFlag(page, 'shipsLockerOpen')).toBe(false);
  await expect.poll(() => wasDelivered(CATALOG), { message: `${CATALOG} was delivered` }).toBe(true);
  await expect.poll(() => wasDelivered(PACKS), { message: `${PACKS} was delivered` }).toBe(true);

  await page.evaluate(() => { void (window as unknown as AppWindow).__store.getState().openBehavioralMetrics(); });
  const panel = metricsPanel(page);
  await expect(panel, 'Metrics is open').toBeVisible();
  await expect(byId(panel, 'behavioral-metrics-tiles'), "Metrics' tiles are drawn from the fixtures").toBeVisible();
  await settle(page);
  const windowBox = await boxOf(panel);
  const controls: Record<string, Box> = {};
  for (const [name, id] of [['Refresh', 'behavioral-metrics-refresh'], ['Close', 'behavioral-metrics-close']]) {
    const control = byId(panel, id);
    await expect(control, `${name} is there`).toHaveCount(1);
    const seen = await reach(control);
    expect(seen.inView, `${name} is in view`).toBe(true);
    expect(seen.hit, `${name} is reachable by elementFromPoint (covered by ${seen.covering})`).toBe(true);
    controls[name] = await boxOf(control);
    expect(lies(controls[name], windowBox), `${name} lies inside Metrics' window ${JSON.stringify({ control: controls[name], window: windowBox })}`).toBe(true);
  }
  await reportOnly(testInfo, 'metrics-boxes', JSON.stringify({
    project: testInfo.project.name, viewport: page.viewportSize(),
    now: { window: roundedCell(asCell(windowBox)), refresh: roundedCell(asCell(controls.Refresh)), close: roundedCell(asCell(controls.Close)) },
    section5: { window: cells?.metrics, refreshX: cells?.refreshX, closeX: cells?.closeX },
  }));
});

test('E3 Cooldown: ArrowRight opens the draft with focus kept on the slider and nothing sent, and Escape closes it with the interval unchanged', async ({ page }) => {
  anchor = PROFILE;
  await openApp(page);
  await page.evaluate(id => (window as unknown as AppWindow).__store.getState().openAgentProfile(id), EZRI.id);
  const room = page.getByRole('region', { name: 'Ezri', exact: true });
  await expect(room, "Ezri's room is open").toBeVisible();
  const healthTab = room.getByRole('button', { name: 'Health', exact: true });
  await healthTab.focus();
  await expect(healthTab).toBeFocused();
  await page.keyboard.press('Enter');
  const slider = room.getByRole('slider', { name: 'Proactive think interval', exact: true });
  await expect(slider, 'the Health tab shows the cooldown slider').toBeVisible();
  await expect(slider, 'the profile reports 300 seconds').toHaveValue('300');
  const strip = room.locator('[data-testid="cooldown-draft"]');
  await expect(strip, 'no draft is open before the slider moves').toHaveCount(0);

  await tabUntilFocused(page, slider);
  await page.keyboard.press('ArrowRight');
  await expect(strip, 'ArrowRight opens the draft').toBeVisible();
  await expect(slider, 'focus stays on the slider').toBeFocused();
  await expect(slider, 'the slider moved one step').toHaveValue('330');
  await settle(page);
  const writes = [...isolation.deliveries.map(delivery => delivery.key), ...isolation.deniedHttp.map(entry => entry.key)]
    .filter(key => WRITE_REQUEST.test(key));
  expect(writes, 'moving the slider sent no write: no PUT was delivered or denied').toEqual([]);

  await page.keyboard.press('Escape');
  await expect(strip, 'Escape closes the draft').toHaveCount(0);
  await expect(slider, 'the slider is back at 300 seconds').toHaveValue('300');
  await expect(room.getByText('5 min', { exact: true }), 'the interval reads 5 min').toBeVisible();
  await expect(slider, 'focus stays on the slider').toBeFocused();
  await expect(room, "Escape in the draft did not close Ezri's room").toBeVisible();
});
