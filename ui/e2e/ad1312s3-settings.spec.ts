import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

import {
  EZRI, KIRA, fixtureStatus, installIssue1369Isolation,
  type Issue1369IsolationEvidence,
} from './_helpers';

/* AD-1312 slice 3: what only a real browser can show about Settings on the shared form family.
 *
 * E1 opens Settings from the band and walks every section of a real config snapshot (14 sections and 107 fields, generated with the
 * router's own get_config): Settings sits below the band and fills the rest of the window, the section list is stacked above the fields
 * at 390 and 280 px wide beside them from 768, nothing scrolls sideways, and every input, select, textarea and button outside the
 * custom panels is at least 24 by 24 (the custom panels' sizes are reported, never asserted). E2 walks Settings by keyboard: Escape with
 * a draft asks, Keep editing returns focus to Close, Discard and close returns it to the band, and DISCARD in the top bar leaves focus on
 * the Settings resource region instead of dropping it to the page. E3 opens Settings while the boot read of /api/config is held: the
 * open joins that read instead of sending a second one, a refused read says so, and Retry (by keyboard) recovers with focus kept on the
 * region. E4 opens Settings on Code Execution from the Work tab's hint. E5 resets the window layout: the pin key is removed, both
 * room-size keys hold the default, and the three seeded non-presentation keys keep their bytes. jsdom has no layout, does not perform
 * native Tab traversal and keeps focus on a button that has become disabled; these journeys run Chromium against Vite's development
 * modules, not a production build.
 * Every test runs at 390 (the section list stacked above the fields), 768 and 1440 (beside them); below 900 px the band's items sit in
 * the Navigate list.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2-host.spec.ts): it answers a request
 * from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything else.
 * Each test ends with `escapedHttp`, `escapedSockets` and `browserErrors` empty, no write request (POST, PUT, PATCH or
 * DELETE) delivered or denied, and the read that anchors the test delivered: these tests write nothing to the server (the reset
 * writes only localStorage, and APPLY is never pressed).
 * Run only with playwright.ad1312s3.config.ts (port 5221, no proxy).
 *
 * The setup below (assetPaths, the warm-up, the first-load fixtures, attachJson, reportOnly, the hooks, the navigation helpers,
 * openApp, openFromBand, tabUntilFocused and reportBox) is a local copy of ad1312s2-knowledge.spec.ts. It differs in four places: the
 * place is Settings, the app state adds the Bridge's pin and open flags and the profile opener, the fixtures after the first 23 keys
 * are Settings' own, and the Knowledge locators, the Notebooks opener and the node marks are not copied. */

const generation = '13120000000000000002000000000002';
const telemetry: { profile: Record<string, unknown> } = JSON.parse(
  readFileSync(new URL('./fixtures/issue1370-telemetry.json', import.meta.url), 'utf8'),
);
const ezriProfile = { ...telemetry.profile, id: EZRI.id, callsign: 'Ezri', displayName: 'Ezri' };

const NARROW_BELOW = 900;

type Place = 'settings';
const ROOT_TEST_ID: Record<Place, string> = { settings: 'settings-panel' };

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
  bridgePinned: boolean;
  bridgeOpen: boolean;
  openAgentProfile: (agentId: string) => void;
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
  if (!baseURL) throw new Error('The isolated ad1312s3 config must supply baseURL');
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

const CONFIG = 'GET /api/config';
const PROACTIVE_STATUS = 'GET /api/proactive/status';
const SCAN_CONFIG = 'GET /api/connectors/scan-config';
const MAIL_FOLDERS = 'GET /api/connectors/m365/mail-folders';
const WORKSPACE = `GET /api/agent/${EZRI.id}/workspace`;

interface FieldFixture { field_id: string; kind: string; enum_values?: string[] }
interface SectionFixture { section_id: string; label: string; fields: FieldFixture[] }
// The router's own answer for a default configuration with the Perception section registered, as generated by `get_config`.
const configSnapshot: { sections: SectionFixture[] } = JSON.parse(
  readFileSync(new URL('./fixtures/ad1312s3-config-snapshot.json', import.meta.url), 'utf8'),
);
// The shapes the Proactive and Connectors panels read (ProactiveStatusSection.tsx, ConnectorsSection.tsx).
const proactiveStatus = {
  next_inbox_scan: '2026-01-01T12:00:00Z',
  next_calendar_scan: '2026-01-01T12:30:00Z',
  work_hours_active: true,
  quiet_hours_active: false,
  last_scan_count: { inbox: 2, calendar: 1 },
};
const scanConfig = {
  inbox: {
    folders: ['Inbox'], lookback_hours: 24, importance_filter: 'any', unread_only: false, sender_allowlist: [], sender_denylist: [],
  },
  calendar: { calendar_ids: ['primary'], lookahead_hours: 24, include_declined: false },
};
const noWorkspace = { enabled: false, persistent: false, root: '', path: null, owner: null, exists: false, files: [], total_bytes: 0 };
// The reads that the first runs showed denied (`evidence.deniedHttp`), in the shapes their consumers take: CommercialOverlayBadge.tsx,
// VisionBudgetBadge.tsx, ProfileChatTab.tsx, lessonsApi.ts and useStore.ts. A vessel with no overlay, no vision calls, browser speech
// input, lessons off and no templates.
const noOverlay = { commercial_loaded: false, providers: [], hooks: [], pre_intent_auth_hooks: [] };
const noVisionCalls = {
  session_id: 'fixture', calls_this_session: {}, calls_today: {}, total_session: 0, total_today: 0,
  session_ceiling_estimate: 0, next_allowed_in_seconds: 0, consumer_wired: false,
};
const browserVoice = { primary_stt: 'browser', engine: 'browser', backend_available: false, healthy: false };
const lessonsOff = { enabled: false, agents: [], timeline_id: null, lesson: null };

// Exact keys only. The first 23 keys are 3a's first-load entries (ad1308s3a-lifecycle.spec.ts), with Ezri for its Alpha and
// without its Beta: each answers a read that the app, the Bridge, the Ward Room, the Work Board or the quarters make when a
// test opens them. The rest are this spec's own: Settings' config read, the reads of its Proactive and Connectors panels, and the
// reads the first runs showed denied: the two badges every test mounts and the profile room that E4 opens.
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
    [CONFIG, answer(configSnapshot)],
    [PROACTIVE_STATUS, answer(proactiveStatus)],
    [SCAN_CONFIG, answer(scanConfig)],
    [MAIL_FOLDERS, () => fixtureStatus(401, { detail: 'Not signed in to Microsoft 365' })],
    ['GET /api/system/extensions', answer(noOverlay)],
    ['GET /api/perception/budget', answer(noVisionCalls)],
    ['GET /api/voice/health', answer(browserVoice)],
    ['GET /api/lessons/status', answer(lessonsOff)],
    ['GET /api/templates', answer({ templates: [] })],
    [`GET /api/work-items?assigned_to=${EZRI.id}&limit=101`, answer(emptyWorkPage)],
    [`GET /api/work-items?assigned_to=${EZRI.id}&status=done&limit=11`, answer(emptyWorkPage)],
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
  if (!baseURL) throw new Error('The isolated ad1312s3 config must supply baseURL');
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

// Where a region is in the viewport. Reported, never asserted.
async function reportBox(page: Page, testInfo: TestInfo, type: string, region: Locator): Promise<void> {
  const box = await region.evaluate(el => {
    const r = el.getBoundingClientRect();
    return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
  });
  await reportOnly(testInfo, type, JSON.stringify({ project: testInfo.project.name, viewport: page.viewportSize(), box }));
}

const SIZE_FLOOR = 24;
const SECTION_LIST_WIDTH = 280;
// Below this the section list sits above the fields (settingsLayout.ts).
const STACK_BELOW = 768;
const PRIMARY_PREFIXES = ['field-text-', 'field-number-', 'field-bool-', 'field-enum-'];
// A section whose custom panel reads on mount: its layout is measured after the read was answered.
const SECTION_READS: Record<string, string> = { proactive: PROACTIVE_STATUS, connectors: MAIL_FOLDERS };

const byId = (scope: Locator, id: string): Locator => scope.locator(`[data-testid="${id}"]`);
const settingsPanel = (page: Page): Locator => placeRoot(page, 'settings');
const resourceRegion = (page: Page): Locator => settingsPanel(page).locator('[aria-label="Settings resource"]');
const statusView = (page: Page): Locator => settingsPanel(page).locator('[aria-label="Settings status"]');
// The status bar has no test id: its sync text is its handle.
const syncText = (page: Page, text: string): Locator => settingsPanel(page).getByText(text, { exact: true });
// The band control that opens Settings: its item at 900 px and up, the Navigate toggle below.
const bandOpener = (page: Page): Locator => (isWide(page) ? page.locator(`#${bandItemId('settings')}`) : navigateToggle(page));
const bridgeOpen = (page: Page) => page.evaluate(() => (window as unknown as AppWindow).__store.getState().bridgeOpen);
const bridgePinned = (page: Page) => page.evaluate(() => (window as unknown as AppWindow).__store.getState().bridgePinned);

interface Box { left: number; top: number; right: number; bottom: number; width: number; height: number }
const boxOf = (target: Locator): Promise<Box> => target.evaluate(el => {
  const r = el.getBoundingClientRect();
  return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
});

// What scrolls sideways: the document, the panel and the main pane. A pane that is not there is reported too.
const overflowing = (page: Page): Promise<string[]> => page.evaluate(() => {
  const root = document.documentElement;
  const panel = document.querySelector('[data-testid="settings-panel"]');
  const main = document.querySelector('[data-testid="settings-main"]');
  const offenders: string[] = [];
  if (root.scrollWidth > root.clientWidth) offenders.push('document');
  if (panel === null || panel.scrollWidth > panel.clientWidth + 1) offenders.push('panel');
  if (main === null || main.scrollWidth > main.clientWidth + 1) offenders.push('main');
  return offenders;
});

interface ControlSize { tag: string; label: string; area: 'main' | 'chrome' | 'custom'; width: number; height: number }
// Every input, select, textarea and button in the panel, with where it is: the main pane's field rows, the custom panels, or the rest.
const scanControls = (page: Page): Promise<ControlSize[]> => page.evaluate(() => {
  const panel = document.querySelector('[data-testid="settings-panel"]');
  if (panel === null) throw new Error('Settings is not open');
  const main = panel.querySelector('[data-testid="settings-main"]');
  const custom = panel.querySelector('[data-testid="settings-custom-section"]');
  return [...panel.querySelectorAll('input, select, textarea, button')].map(control => {
    const rect = control.getBoundingClientRect();
    const area: ControlSize['area'] = custom?.contains(control) ? 'custom' : main?.contains(control) ? 'main' : 'chrome';
    const label = control.getAttribute('data-testid') || control.getAttribute('aria-label')
      || (control.textContent ?? '').trim().slice(0, 24) || control.tagName.toLowerCase();
    return { tag: control.tagName.toLowerCase(), label, area, width: rect.width, height: rect.height };
  });
});

const undersized = (controls: ControlSize[]): ControlSize[] => (
  controls.filter(control => control.area !== 'custom' && (control.width < SIZE_FLOOR || control.height < SIZE_FLOOR))
);

// The control each field kind renders, by test-id prefix (SettingsMain.tsx).
function controlPrefix(kind: string): string {
  if (kind === 'readonly') return 'field-readonly-';
  if (kind === 'secret_present_only') return 'field-secret-';
  if (kind === 'bool') return 'field-bool-';
  if (kind === 'enum') return 'field-enum-';
  if (kind === 'int' || kind === 'float') return 'field-number-';
  return 'field-text-';
}

// The test ids of the field rows' controls, in order, outside the custom panels.
const renderedFields = (main: Locator): Promise<string[]> => main.evaluate(pane => (
  [...pane.querySelectorAll('[data-testid^="field-"]')]
    .filter(node => !node.closest('[data-testid="settings-custom-section"]'))
    .map(node => node.getAttribute('data-testid') ?? '')
    .filter(id => !id.startsWith('field-error-'))
));

// Two animation frames before taking a layout sample; this is not a React commit/effect barrier.
const settle = (page: Page): Promise<void> => page.evaluate(
  () => new Promise<void>(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))),
);

test('Settings sits below the band, fits the window, and every control outside the custom panels is at least 24 by 24', async ({ page }, testInfo) => {
  anchor = CONFIG;
  const sections = configSnapshot.sections;
  expect(
    { sections: sections.length, fields: sections.reduce((count, section) => count + section.fields.length, 0) },
    'the fixture holds the 14 sections and 107 fields of a running vessel',
  ).toEqual({ sections: 14, fields: 107 });
  await openApp(page);
  await openFromBand(page, 'settings');
  const panel = settingsPanel(page);
  const sidebar = byId(panel, 'settings-sidebar');
  const main = byId(panel, 'settings-main');
  await expect(sidebar, 'the snapshot is read: the section list is there').toBeVisible();
  await expect(main, 'the first section is shown').toBeVisible();
  await expect(byId(panel, 'settings-section-system'), 'System is the first section').toHaveAttribute('aria-current', 'true');
  expect(await bridgeOpen(page), 'the Bridge is closed, so Settings has the whole window below the band').toBe(false);

  // Stacking.
  const panelBox = await boxOf(panel);
  const sidebarBox = await boxOf(sidebar);
  const mainBox = await boxOf(main);
  if (viewportWidth(page) < STACK_BELOW) {
    expect(Math.abs(sidebarBox.width - panelBox.width), `the stacked section list (${sidebarBox.width}) is as wide as the panel (${panelBox.width})`)
      .toBeLessThanOrEqual(1);
    expect(sidebarBox.top, 'the section list is above the fields').toBeLessThan(mainBox.top);
  } else {
    expect(Math.abs(sidebarBox.width - SECTION_LIST_WIDTH), `the section list is 280 px wide (it is ${sidebarBox.width})`).toBeLessThanOrEqual(1);
    expect(sidebarBox.right, 'the section list is beside the fields').toBeLessThanOrEqual(mainBox.left + 1);
    expect(sidebarBox.top < mainBox.bottom && mainBox.top < sidebarBox.bottom, 'the section list and the fields share rows').toBe(true);
  }

  // The band.
  const inner = await page.evaluate(() => ({ width: window.innerWidth, height: window.innerHeight }));
  expect(
    { top: panelBox.top, left: panelBox.left, right: panelBox.right, bottom: panelBox.bottom },
    'the panel sits below the 40 px band and fills the rest of the window',
  ).toEqual({ top: 40, left: 0, right: inner.width, bottom: inner.height });
  const opener = bandOpener(page);
  await expect(opener, 'the band control that opened Settings is there').toBeVisible();
  const hit = await opener.evaluate(control => {
    const r = control.getBoundingClientRect();
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    const found = document.elementFromPoint(x, y);
    return { x, y, inWindow: x >= 0 && y >= 0 && x < window.innerWidth && y < window.innerHeight, onControl: found !== null && control.contains(found) };
  });
  expect(hit.inWindow, `the centre of the band control (${hit.x}, ${hit.y}) is in the window`).toBe(true);
  expect(hit.onControl, 'the band control is not covered by Settings').toBe(true);
  await expect(byId(panel, 'settings-topbar-close'), 'Close is in the viewport').toBeInViewport();

  const regions: [string, Locator][] = [
    ['settings panel', panel], ['section list', sidebar], ['main pane', main],
    ['top bar', byId(panel, 'settings-topbar-close').locator('..')], ['status bar', syncText(page, 'in sync').locator('..')],
  ];
  for (const [type, region] of regions) await reportBox(page, testInfo, `${type} rect`, region);

  // Reported: the Tab presses from the panel root to the first field.
  await expect(panel, 'the panel root holds focus when the walk starts').toBeFocused();
  await tabUntilFocused(page, byId(main, 'field-text-system.name'));

  if (!isWide(page)) {
    const list = await openNavigate(page);
    await expect(panel, 'Settings stays open while Navigate is open').toBeVisible();
    await page.keyboard.press('Escape');
    await expect(navigateToggle(page), 'Escape closes the Navigate list').toHaveAttribute('aria-expanded', 'false');
    await expect(list).toBeHidden();
    await expect(panel, 'Settings stays open after Escape closed the list').toBeVisible();
  }

  // Premises: a div 100 px wider than the main pane makes the overflow check report that pane, and a 20 by 20 button in the panel
  // is reported by the size check. Both are removed afterwards.
  await main.evaluate(pane => {
    const wide = document.createElement('div');
    wide.setAttribute('data-testid', 'premise-wide');
    wide.style.width = `${pane.clientWidth + 100}px`;
    wide.style.height = '1px';
    pane.appendChild(wide);
  });
  expect(await overflowing(page), 'the overflow check reports a main pane that is 100 px too wide').toContain('main');
  await byId(main, 'premise-wide').evaluate(wide => wide.remove());
  expect(await overflowing(page), 'the overflow check is clean again once the div is removed').toEqual([]);
  await panel.evaluate(root => {
    const small = document.createElement('button');
    small.setAttribute('data-testid', 'premise-small');
    small.style.cssText = 'width: 20px; height: 20px; flex: none;';
    root.appendChild(small);
  });
  expect(undersized(await scanControls(page)).map(control => control.label), 'the size check reports a 20 by 20 button').toEqual(['premise-small']);
  await byId(panel, 'premise-small').evaluate(small => small.remove());

  const perSection: Record<string, { rows: number; primary: number; scanned: number; inMain: number }> = {};
  const customControls: Record<string, ControlSize[]> = {};
  for (const section of sections) {
    const row = byId(panel, `settings-section-${section.section_id}`);
    await row.focus();
    await expect(row, `the ${section.section_id} row holds focus before Enter`).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(row, `${section.section_id} is the current section`).toHaveAttribute('aria-current', 'true');
    await expect(main.getByRole('heading', { level: 2, name: section.label, exact: true }), `${section.label} is shown`).toBeVisible();
    const read = SECTION_READS[section.section_id];
    if (read !== undefined) {
      await expect.poll(() => deliveredTo(read).length, { message: `${section.section_id} read what its panel shows` }).toBeGreaterThan(0);
    }
    await settle(page);

    expect(await overflowing(page), `${section.section_id}: nothing scrolls sideways`).toEqual([]);

    const rendered = await renderedFields(main);
    expect(rendered, `${section.section_id}: the field rows are the fixture's fields`).toEqual(
      section.fields.map(field => `${controlPrefix(field.kind)}${field.field_id}`),
    );
    const interactive = section.fields.filter(field => field.kind !== 'readonly' && field.kind !== 'secret_present_only');
    const primary = rendered.filter(id => PRIMARY_PREFIXES.some(prefix => id.startsWith(prefix)));
    expect(primary.length, `${section.section_id}: one primary control per interactive field`).toBe(interactive.length);
    for (const field of section.fields.filter(candidate => candidate.kind === 'enum')) {
      expect(
        await main.locator(`[data-testid="field-enum-${field.field_id}"] button`).count(),
        `${field.field_id}: one button per option`,
      ).toBe((field.enum_values ?? []).length);
    }

    const controls = await scanControls(page);
    expect(undersized(controls), `${section.section_id}: every control outside the custom panels is at least 24 by 24`).toEqual([]);
    if (section.section_id === 'system') {
      expect(rendered, 'System: a text field, a readonly row and a log level group').toEqual(
        ['field-text-system.name', 'field-readonly-system.version', 'field-enum-system.log_level'],
      );
      expect(controls.filter(control => control.area === 'main').length, 'System: 1 input and 6 options in the field rows').toBe(7);
    }
    perSection[section.section_id] = {
      rows: rendered.length,
      primary: primary.length,
      scanned: controls.filter(control => control.area !== 'custom').length,
      inMain: controls.filter(control => control.area === 'main').length,
    };
    const custom = controls.filter(control => control.area === 'custom');
    if (custom.length > 0) customControls[section.section_id] = custom;
  }
  await reportOnly(testInfo, 'controls scanned per section', JSON.stringify({ project: testInfo.project.name, perSection }));
  await reportOnly(testInfo, 'custom panel control sizes', JSON.stringify({ project: testInfo.project.name, customControls }));
});

test('the keyboard walk: Escape asks, Keep editing returns to Close, Discard and close returns to the band', async ({ page }) => {
  anchor = CONFIG;
  await openApp(page);
  await openFromBand(page, 'settings');
  const panel = settingsPanel(page);
  await expect(panel, 'the panel root holds focus after the open').toBeFocused();
  await expect(byId(panel, 'settings-sidebar'), 'the snapshot is read: the section list is there').toBeVisible();
  const memoryRow = byId(panel, 'settings-section-memory');
  const firstText = byId(panel, 'settings-main').locator('[data-testid^="field-text-"]').first();
  const strip = byId(panel, 'settings-close-confirm');
  const keepEditing = strip.getByRole('button', { name: 'Keep editing', exact: true });
  const discardAndClose = strip.getByRole('button', { name: 'Discard and close', exact: true });
  const closeButton = byId(panel, 'settings-topbar-close');
  const apply = byId(panel, 'settings-topbar-apply');
  const discard = byId(panel, 'settings-topbar-discard');

  await tabUntilFocused(page, memoryRow);
  await page.keyboard.press('Enter');
  await expect(memoryRow, 'Memory is the current section').toHaveAttribute('aria-current', 'true');
  await tabUntilFocused(page, firstText);
  await page.keyboard.type('X');
  await expect(firstText, 'the first text field holds the typed character').toHaveValue(/X/);
  await expect(syncText(page, 'unsynced (1 drafts)'), 'the edit is one draft').toBeVisible();
  await expect(apply, 'the draft enables APPLY').toBeEnabled();

  await page.keyboard.press('Escape');
  await expect(strip, 'Escape with a draft asks').toBeVisible();
  await expect(strip).toContainText('Discard 1 unsaved change?');
  await expect(keepEditing, 'Keep editing holds focus when the strip appears').toBeFocused();
  await page.keyboard.press('Enter');
  await expect(strip, 'Keep editing dismissed the strip').toHaveCount(0);
  await expect(closeButton, 'focus is on Close after Keep editing').toBeFocused();

  await page.keyboard.press('Escape');
  await expect(strip, 'Escape asks again').toBeVisible();
  await expect(keepEditing, 'Keep editing holds focus when the strip appears again').toBeFocused();
  await tabUntilFocused(page, discardAndClose);
  await page.keyboard.press('Enter');
  await expect(panel, 'Discard and close closed Settings').toHaveCount(0);
  await expect(bandOpener(page), 'focus returned to the band').toBeFocused();

  await openFromBand(page, 'settings');
  await expect(apply, 'the discarded draft left APPLY disabled').toBeDisabled();
  await expect(syncText(page, 'in sync'), 'the status bar reads in sync').toBeVisible();

  await tabUntilFocused(page, memoryRow);
  await page.keyboard.press('Enter');
  await expect(memoryRow, 'Memory is the current section again').toHaveAttribute('aria-current', 'true');
  await tabUntilFocused(page, firstText);
  await page.keyboard.type('Y');
  await expect(firstText, 'the first text field holds the typed character again').toHaveValue(/Y/);
  await expect(syncText(page, 'unsynced (1 drafts)'), 'the edit is one draft again').toBeVisible();
  await expect(discard, 'the draft enables DISCARD').toBeEnabled();
  await tabUntilFocused(page, discard, { backwards: true });
  await page.keyboard.press('Enter');
  await expect(discard, 'DISCARD disabled itself').toBeDisabled();
  await expect(syncText(page, 'in sync'), 'the status bar reads in sync after DISCARD').toBeVisible();
  await expect(resourceRegion(page), 'DISCARD leaves focus on the Settings resource region').toBeFocused();
});

// Counts the page's own fetch calls by `METHOD path?search` when each call is made, so a count does not depend on how soon a request
// reaches the route.
async function countFetches(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const issued: string[] = [];
    const original = window.fetch.bind(window);
    window.fetch = (input, init) => {
      const request = input instanceof Request ? input : null;
      const url = new URL(request ? request.url : String(input), location.href);
      issued.push(`${(init?.method ?? request?.method ?? 'GET').toUpperCase()} ${url.pathname}${url.search}`);
      return original(input, init);
    };
    Object.defineProperty(window, '__fetchesIssued', { value: issued });
  });
}

const fetchesIssued = (page: Page, key: string): Promise<number> => page.evaluate(
  wanted => (window as unknown as { __fetchesIssued: string[] }).__fetchesIssued.filter(issued => issued === wanted).length, key,
);

test('an open joins the held boot read, a refused read says so, and Retry recovers with focus kept', async ({ page }) => {
  anchor = CONFIG;
  let release!: () => void;
  const gate = new Promise<void>(resolve => { release = resolve; });
  let arrivals = 0;
  answers.set(CONFIG, async () => {
    arrivals += 1;
    await gate;
    return fixtureStatus(503, { error: 'unavailable' });
  });
  await countFetches(page);
  await openApp(page);
  await expect.poll(() => arrivals, { message: 'the boot read has arrived and is held' }).toBe(1);
  expect(await fetchesIssued(page, CONFIG), 'the page issued the boot read once').toBe(1);
  await openFromBand(page, 'settings');
  const panel = settingsPanel(page);
  await expect(statusView(page), 'the held read shows as loading').toContainText('Settings: Loading.');
  // On this held-read path, the band handler calls readConfig before its first await; openFromBand has observed the resulting open and focus.
  await settle(page);
  expect(await fetchesIssued(page, CONFIG), 'the open joined the read in flight instead of sending a second GET').toBe(1);
  expect(arrivals, 'no second read reached the fixtured server').toBe(1);
  expect(deliveredTo(CONFIG), 'nothing is delivered while the read is held').toHaveLength(0);

  release();
  await expect(statusView(page), 'the refused read says so').toContainText('Settings: Unavailable. Retry the request.');
  const retry = panel.getByRole('button', { name: 'Retry Settings', exact: true });
  await expect(retry, 'the refused read offers Retry').toBeVisible();
  await expect(panel, 'the panel no longer says loading').not.toContainText('Loading');
  await expect.poll(() => deliveredTo(CONFIG), { message: 'the one delivery is the refusal' }).toEqual([{ status: 503, json: { error: 'unavailable' } }]);
  expect(await fetchesIssued(page, CONFIG), 'no second GET was sent while the read was held').toBe(1);

  answers.set(CONFIG, () => configSnapshot);
  await retry.focus();
  await expect(retry).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(byId(panel, 'settings-sidebar'), 'the retry loaded the snapshot').toBeVisible();
  await expect(resourceRegion(page), 'focus is kept on the Settings resource region').toBeFocused();
  await expect.poll(() => deliveredTo(CONFIG).length, { message: 'the boot read and the retry' }).toBe(2);
  expect(await fetchesIssued(page, CONFIG), 'the boot read and the retry are the only GETs of the config').toBe(2);
});

test("the Work tab's hint opens Settings on Code Execution", async ({ page }) => {
  anchor = WORKSPACE;
  answers.set(WORKSPACE, () => noWorkspace);
  await openApp(page);
  await page.evaluate(id => (window as unknown as AppWindow).__store.getState().openAgentProfile(id), EZRI.id);
  const room = page.getByRole('region', { name: 'Ezri', exact: true });
  await expect(room, "Ezri's room is open").toBeVisible();
  const workTab = room.getByRole('button', { name: 'Work', exact: true });
  await workTab.focus();
  await expect(workTab).toBeFocused();
  await page.keyboard.press('Enter');
  const link = room.getByRole('button', { name: 'Settings \u2192 Code Execution', exact: true });
  await expect(link, 'the Work tab offers the link while code execution is off').toBeVisible();
  await expect(link).toHaveAttribute('data-testid', 'workspace-settings-link');
  await link.focus();
  await expect(link).toBeFocused();
  await page.keyboard.press('Enter');

  const panel = settingsPanel(page);
  await expect(panel, 'the link opened Settings').toBeVisible();
  await expect(panel.getByRole('heading', { level: 2, name: 'Code Execution', exact: true }), 'Code Execution is shown').toBeVisible();
  await expect(byId(panel, 'settings-section-execution'), 'Code Execution is the current section').toHaveAttribute('aria-current', 'true');
  await expect.poll(() => focusIn(panel), { message: 'focus is inside Settings' }).toBe(true);
});

test('Reset window layout clears the two presentation preferences and nothing else', async ({ page }) => {
  anchor = CONFIG;
  const roomSize = '{"w":600,"h":700}';
  const seeds: Record<string, string> = {
    'probos.room.size.v1': roomSize,
    hxi_profile_panel_size: roomSize,
    'probos.bridge.pinned.v1': 'true',
    hxi_chat_history: '[]',
    'probos.proactive.softDisable': '1',
    'probos.wardroom.mode': 'docked',
  };
  await page.addInitScript(entries => {
    for (const [key, value] of Object.entries(entries)) localStorage.setItem(key, value);
  }, seeds);
  await openApp(page);
  const stored = (): Promise<Record<string, string | null>> => page.evaluate(
    keys => Object.fromEntries(keys.map(key => [key, localStorage.getItem(key)])), Object.keys(seeds),
  );
  expect(await bridgePinned(page), 'the seeded pin was read').toBe(true);
  expect(await stored(), 'the six keys hold their seeds before the reset').toEqual(seeds);

  await openFromBand(page, 'settings');
  const panel = settingsPanel(page);
  const reset = byId(panel, 'settings-reset-layout');
  await reset.focus();
  await expect(reset).toBeFocused();
  await page.keyboard.press('Enter');
  const strip = byId(panel, 'settings-reset-confirm');
  await expect(strip, 'the strip says what the reset covers').toContainText(
    'Resets the crew room size and the Bridge pin. Chat history, drafts and other settings are not changed.',
  );
  await expect(strip.getByRole('button', { name: 'Keep layout', exact: true }), 'Keep layout holds focus when the strip appears').toBeFocused();
  await tabUntilFocused(page, strip.getByRole('button', { name: 'Reset', exact: true }));
  await page.keyboard.press('Enter');
  await expect(byId(panel, 'settings-reset-note'), 'the reset says it ran').toHaveText('Window layout reset.');
  await expect(strip, 'the strip is gone').toHaveCount(0);
  await expect(reset, 'focus is back on Reset window layout').toBeFocused();

  await expect.poll(() => bridgePinned(page), { message: 'the Bridge is unpinned' }).toBe(false);
  await expect.poll(stored, { message: 'the pin is gone, both room keys hold the default and the other three are untouched' }).toEqual({
    'probos.room.size.v1': '{"w":420,"h":580}',
    hxi_profile_panel_size: '{"w":420,"h":580}',
    'probos.bridge.pinned.v1': null,
    hxi_chat_history: '[]',
    'probos.proactive.softDisable': '1',
    'probos.wardroom.mode': 'docked',
  });
});
