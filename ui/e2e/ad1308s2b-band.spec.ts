import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  mkAgent, installIssue1369Isolation,
  type Issue1369IsolationEvidence, type Issue1369IsolationOptions,
} from './_helpers';

/* AD-1308 slice 2b: what only a real browser can show about the navigation band.
 *
 * jsdom has no layout, so the claims the unit tests cannot make are made here, with measured rects: the band, the
 * BRIDGE launcher and the stage tabs never overlap and every band control reaches 24 px (390, 768, 1440 and 1920), the band
 * is reachable and operable by keyboard from the top of the page to a crew room, the band stays clear of the expanded
 * global chat, a real hearing block covers neither the Bridge's first section nor the room's Close, the stage tabs live
 * in the band, and the docked Ward Room starts below it.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2-host.spec.ts): it answers a request
 * from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything
 * else. Each test ends with `escapedHttp`, `escapedSockets` and `browserErrors` empty.
 * Run only with playwright.ad1308s2b.config.ts (port 5199, no proxy).
 *
 * A `beforeAll` warm-up loads the app once, with no backend, and waits for Vite to publish its optimized
 * dependencies: the helper denies a dependency file not yet on disk, which fails a cold tree's first test. */

const generation = '13080000000000000002000000000002';
const alpha = mkAgent('alpha', 'Alpha', 'science');
const beta = mkAgent('beta', 'Beta');
const telemetry: { profile: Record<string, unknown> } = JSON.parse(
  readFileSync(new URL('./fixtures/issue1370-telemetry.json', import.meta.url), 'utf8'),
);
const betaProfile = { ...telemetry.profile, id: beta.id, callsign: 'Beta', displayName: 'Beta' };

const STAGE_LABELS = ['CANVAS', 'KANBAN', 'SYSTEM', 'WORK', 'BILLS'];
const NARROW_BELOW = 900;
const BAND_BOTTOM_MAX = 40;
const MIN_TARGET = 24;

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
  mainViewer: string;
  wardRoomOpen: boolean;
}

interface AppWindow extends Window {
  __store: {
    getState: () => AppState;
    setState: (partial: Record<string, unknown>) => void;
  };
}

interface Box {
  name: string;
  kind: 'band' | 'stage' | 'launcher';
  left: number;
  top: number;
  right: number;
  bottom: number;
  width: number;
  height: number;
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
  if (!baseURL) throw new Error('The isolated ad1308s2b config must supply baseURL');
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

// Four crew entries, shaped as the vessel's /api/hearing/state answers (src/__tests__/fixtures/ad1378/hearing-state.json).
// Two rows end above the room's Close at 390 px; four reach below it, so a room that ignores the block is caught.
const hearingCallsigns = ['Alpha', 'Beta', 'Gamma', 'Delta'];
const hearingCrew = {
  agents: hearingCallsigns.map(callsign => ({
    agent_id: callsign.toLowerCase(),
    agent_type: 'counselor',
    callsign,
    hearing: 'on',
    muted: false,
    mute_changed_at: null,
    mute_durable: true,
    problem: null,
    listening: false,
    listen_id: null,
    listen_started_at: null,
  })),
  input: { label: 'Analog (3+4) (RME Babyface Pro)', device: 'Analog (3+4) (RME Babyface Pro)', channel: 1 },
};

const wardChannels = [['chan-general', 'General'], ['chan-ops', 'Operations']].map(([id, name]) => ({
  id, name, channel_type: 'ship', department: '', created_by: 'system', created_at: 1_700_000_000, archived: false, description: '',
}));
const emptyWorkPage = { work_items: [], count: 0 };
const emptyHearing = { agents: [], input: null };
// What GET /api/hearing/state answers now: read when the request arrives, so a step can show a real block locally.
let hearingNow: unknown = emptyHearing;

// Exact keys only. An empty hearing state and no active game are valid answers that render nothing; a denied read
// of either would put a problem panel over the page. Test 4 and test 1's report-only step alone show a real hearing
// block. The table holds 24 keys: 8 are 2a's (avatars, the two profiles and histories, hearing, the recreation game
// and the crew manifest) and 16 are added here. Each added key answers a read that the Bridge, the Ward Room or the
// Work Board makes when a test opens it, so none shows an error state; each was a `deniedHttp` entry of this
// spec's first run.
function fixtures(): Issue1369IsolationOptions['fixtures'] {
  const answer = (body: unknown) => () => body;
  return new Map<string, () => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    [`GET /api/agent/${alpha.id}/profile`, answer(telemetry.profile)],
    [`GET /api/agent/${alpha.id}/chat/history`, answer({ memories: [] })],
    [`GET /api/agent/${beta.id}/profile`, answer(betaProfile)],
    [`GET /api/agent/${beta.id}/chat/history`, answer({ memories: [] })],
    ['GET /api/hearing/state', () => hearingNow],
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
    ['GET /api/ontology/crew-manifest', answer({
      manifest: [
        {
          agent_type: 'crew', callsign: 'Alpha', department: 'science', post: 'Science Officer',
          rank: 'ensign', trust_score: 0.5, agent_id: alpha.id,
        },
        {
          agent_type: 'crew', callsign: 'Beta', department: 'bridge', post: 'Officer',
          rank: 'ensign', trust_score: 0.5, agent_id: beta.id,
        },
      ],
    })],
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
test.beforeEach(async ({ page: _page, context, baseURL }, testInfo) => {
  if (!baseURL) throw new Error('The isolated ad1308s2b config must supply baseURL');
  hearingNow = testInfo.title.startsWith('the hearing block') ? hearingCrew : emptyHearing;
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [alpha, beta], generation, assetPaths, fixtures: fixtures(),
  });
  // The welcome card covers the whole window on a first visit; every test starts as a returning user.
  await context.addInitScript(() => localStorage.setItem('hxi_seen_intro', 'true'));
});

test.afterEach(async ({}, testInfo) => {
  await attachJson(testInfo, 'isolation', {
    deniedHttp: isolation.deniedHttp.map(entry => entry.key),
    deniedSockets: isolation.deniedSockets,
    deliveries: isolation.deliveries.map(delivery => delivery.key),
  });
  expect(isolation.escapedHttp).toEqual([]);
  expect(isolation.escapedSockets).toEqual([]);
  expect(isolation.browserErrors).toEqual([]);
});

const rosterHolds = (page: Page, agentId: string) => page.evaluate(
  id => (window as unknown as AppWindow).__store.getState().agents.has(id), agentId,
);
const mainViewer = (page: Page) => page.evaluate(() => (window as unknown as AppWindow).__store.getState().mainViewer);

const room = (page: Page, callsign = 'Alpha'): Locator => page.getByRole('region', { name: callsign, exact: true });
const composer = (page: Page): Locator => page.locator('input[placeholder="Message..."]');
const commandBar = (page: Page): Locator => page.locator('input[placeholder="Ask ProbOS..."]');
const rosterHeading = (page: Page): Locator => page.getByText("SHIP'S COMPLEMENT", { exact: true });
const bridgePanel = (page: Page): Locator => page.locator('#bridge-panel');
const conversations = (page: Page): Locator => page.locator('#hxi-conversations');
const nav = (page: Page): Locator => page.locator('nav[aria-label="Ship navigation"]');
const launcher = (page: Page): Locator => page.locator('#bridge-launcher');
const navigateToggle = (page: Page): Locator => nav(page).getByRole('button', { name: 'Navigate', exact: true });
const hearingBlock = (page: Page): Locator => page.locator('[data-testid="hearing-status"]');
const viewportWidth = (page: Page): number => page.viewportSize()?.width ?? 0;
const isWide = (page: Page): boolean => viewportWidth(page) >= NARROW_BELOW;

async function openApp(page: Page): Promise<void> {
  await page.goto('/#desktop');
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  await expect.poll(() => rosterHolds(page, 'alpha')).toBe(true);
}

// The palette lists crew only from the roster, so the roster must have arrived before it is opened.
async function runPalette(page: Page, text: string): Promise<void> {
  // The bar stays open after a room closes, so it is opened only when it is not there.
  if (await commandBar(page).isVisible()) await commandBar(page).click();
  else await page.getByText('Ask ProbOS...', { exact: true }).click();
  await expect(commandBar(page)).toBeFocused();
  await expect(commandBar(page)).toHaveValue('');
  await commandBar(page).pressSequentially(text);
  await expect(commandBar(page)).toHaveValue(text);
  await commandBar(page).press('Enter');
}

async function openAlphaByPalette(page: Page): Promise<void> {
  await expect(room(page)).toHaveCount(0);
  await runPalette(page, '>alp');
  await expect(room(page)).toBeVisible();
  await expect(composer(page)).toBeFocused();
}

const screenshotPath = (testInfo: TestInfo, name: string) =>
  fileURLToPath(new URL(`../test-results/ad1308s2b/${name}-${testInfo.project.name}.png`, import.meta.url));

const overlaps = (a: Box, b: Box): boolean => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;

// The rect of every button in the band (the stage tabs marked apart) and of the BRIDGE launcher.
async function bandBoxes(page: Page): Promise<Box[]> {
  return page.evaluate(stageLabels => {
    const box = (el: Element, kind: 'band' | 'stage' | 'launcher') => {
      const r = el.getBoundingClientRect();
      return {
        name: (el.textContent ?? '').trim(), kind,
        left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height,
      };
    };
    const navEl = document.querySelector('nav[aria-label="Ship navigation"]');
    const out = Array.from(navEl?.querySelectorAll('button') ?? []).map(button => {
      const name = (button.textContent ?? '').trim();
      return box(button, stageLabels.includes(name) ? 'stage' : 'band');
    });
    const bridge = document.getElementById('bridge-launcher');
    if (bridge) out.push(box(bridge, 'launcher'));
    return out;
  }, STAGE_LABELS);
}

async function boxOf(locator: Locator): Promise<Box> {
  return locator.evaluate(el => {
    const r = el.getBoundingClientRect();
    return {
      name: (el.textContent ?? '').trim(), kind: 'band' as const,
      left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height,
    };
  });
}

// No two boxes overlap (touching edges are allowed), each is inside the window, and each band control and the launcher reaches 24 px.
async function expectBandClear(page: Page, testInfo: TestInfo, phase: string): Promise<Box[]> {
  const viewport = page.viewportSize();
  expect(viewport).not.toBeNull();
  const boxes = await bandBoxes(page);
  expect(boxes.map(b => b.kind), `${phase}: the band's controls and the launcher were found`).toContain('launcher');
  expect(boxes.filter(b => b.kind === 'band').length, `${phase}: band controls`).toBeGreaterThan(0);
  for (const b of boxes) {
    expect(b.width, `${phase}: ${b.name} has a width`).toBeGreaterThan(0);
    expect(b.height, `${phase}: ${b.name} has a height`).toBeGreaterThan(0);
    expect(b.left, `${phase}: ${b.name} inside the window (left)`).toBeGreaterThanOrEqual(0);
    expect(b.top, `${phase}: ${b.name} inside the window (top)`).toBeGreaterThanOrEqual(0);
    expect(b.right, `${phase}: ${b.name} inside the window (right)`).toBeLessThanOrEqual(viewport!.width);
    expect(b.bottom, `${phase}: ${b.name} inside the window (bottom)`).toBeLessThanOrEqual(viewport!.height);
    if (b.kind !== 'stage') {
      expect(b.width, `${phase}: ${b.name} is at least 24 px wide`).toBeGreaterThanOrEqual(MIN_TARGET);
      expect(b.height, `${phase}: ${b.name} is at least 24 px high`).toBeGreaterThanOrEqual(MIN_TARGET);
    }
  }
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      expect(overlaps(boxes[i], boxes[j]), `${phase}: ${boxes[i].name} and ${boxes[j].name} do not overlap`).toBe(false);
    }
  }
  const navBox = await boxOf(nav(page));
  expect(navBox.height, `${phase}: the band has a height`).toBeGreaterThan(0);
  expect(navBox.bottom, `${phase}: the band's bottom`).toBeLessThanOrEqual(BAND_BOTTOM_MAX);
  // Report only (F67): the stage tabs keep ViewSwitcher's own sizes.
  const stages = boxes.filter(b => b.kind === 'stage');
  if (stages.length > 0) {
    await reportOnly(testInfo, `stage-tabs ${phase}`,
      stages.map(b => `${b.name} ${b.width.toFixed(1)}x${b.height.toFixed(1)}`).join(', '));
  }
  return boxes;
}

async function openNavigate(page: Page): Promise<Locator> {
  await expect(navigateToggle(page)).toHaveAttribute('aria-expanded', 'false');
  await navigateToggle(page).click();
  await expect(navigateToggle(page)).toHaveAttribute('aria-expanded', 'true');
  const controls = await navigateToggle(page).getAttribute('aria-controls');
  expect(controls).toBeTruthy();
  const list = page.locator(`[id="${controls}"]`);
  await expect(list).toBeVisible();
  return list;
}

async function chooseWork(page: Page): Promise<void> {
  expect(await mainViewer(page)).toBe('canvas');
  if (isWide(page)) {
    await nav(page).getByRole('button', { name: 'Work', exact: true }).click();
  } else {
    const list = await openNavigate(page);
    await list.getByRole('button', { name: 'Work', exact: true }).click();
    await expect(navigateToggle(page)).toHaveAttribute('aria-expanded', 'false');
  }
  await expect.poll(() => mainViewer(page)).toBe('work');
  await expect(page.getByText('CREW WORK BOARD', { exact: true })).toBeVisible();
}

test('the band, the launcher and the stage tabs never overlap, and every band control is at least 24 px', async ({ page }, testInfo) => {
  await openApp(page);
  expect(await mainViewer(page)).toBe('canvas');
  await expect(nav(page)).toBeVisible();
  await expect(launcher(page)).toBeVisible();

  const names = (boxes: Box[]) => boxes.filter(b => b.kind === 'band').map(b => b.name);
  const canvasBoxes = await expectBandClear(page, testInfo, 'canvas');
  if (isWide(page)) {
    expect(names(canvasBoxes)).toEqual(['Crew', 'Conversations', 'Work', 'Knowledge', 'Settings']);
    expect(canvasBoxes.filter(b => b.kind === 'stage')).toEqual([]);
  } else {
    expect(names(canvasBoxes)).toEqual(['Conversations', 'Navigate']);
    const list = await openNavigate(page);
    const open = await expectBandClear(page, testInfo, 'canvas, Navigate open');
    expect(names(open)).toEqual(['Conversations', 'Navigate', 'Crew', 'Work', 'Knowledge', 'Settings']);
    await expect(list.getByRole('button')).toHaveCount(4);
    await page.screenshot({ path: screenshotPath(testInfo, 'band-canvas-navigate') });
    await page.keyboard.press('Escape');
    await expect(navigateToggle(page)).toHaveAttribute('aria-expanded', 'false');
  }
  await page.screenshot({ path: screenshotPath(testInfo, 'band-canvas') });

  await chooseWork(page);
  const workBoxes = await expectBandClear(page, testInfo, 'work');
  if (isWide(page)) {
    expect(names(workBoxes)).toEqual(['Crew', 'Conversations', 'Work', 'Knowledge', 'Settings']);
    const stageNames = workBoxes.filter(b => b.kind === 'stage').map(b => b.name);
    expect(stageNames).toEqual(expect.arrayContaining(['CANVAS', 'WORK']));
  } else {
    expect(names(workBoxes)).toEqual(['Conversations', 'Navigate']);
    await openNavigate(page);
    const open = await expectBandClear(page, testInfo, 'work, Navigate open');
    expect(open.filter(b => b.kind === 'stage').map(b => b.name)).toEqual(expect.arrayContaining(['CANVAS', 'WORK']));
    await page.screenshot({ path: screenshotPath(testInfo, 'band-work-navigate') });
    await page.keyboard.press('Escape');
    await expect(navigateToggle(page)).toHaveAttribute('aria-expanded', 'false');
  }
  await page.screenshot({ path: screenshotPath(testInfo, 'band-work') });

  const header = page.getByText('CREW WORK BOARD', { exact: true });
  const first = await boxOf(header);
  expect(first.height).toBeGreaterThan(0);
  expect(first.top, "the Work Board's first header child starts at or below the band").toBeGreaterThanOrEqual(BAND_BOTTOM_MAX);

  // Report only (R3): with the indicator in the top left and a hearing block shown, the open Navigate list (the band at
  // 1440). useCameraStore reads the raw string `tl`, and the hearing state answers four entries from here on.
  hearingNow = hearingCrew;
  await page.evaluate(() => localStorage.setItem('probos.camera.indicator_corner', 'tl'));
  await page.reload();
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  await expect(nav(page)).toBeVisible();
  await expect(hearingBlock(page)).toBeVisible();
  const tlBlock = await boxOf(hearingBlock(page));
  expect(tlBlock.width).toBeGreaterThan(0);
  expect(tlBlock.height).toBeGreaterThan(0);
  expect(tlBlock.left, 'the hearing block is in the left half: the camera store read tl').toBeLessThan(viewportWidth(page) / 2);
  const tlTarget = isWide(page) ? nav(page) : await openNavigate(page);
  const tlTargetBox = await boxOf(tlTarget);
  await page.screenshot({ path: screenshotPath(testInfo, 'tl-corner-navigate') });
  const rect = (b: Box) => `${b.left.toFixed(0)},${b.top.toFixed(0)}-${b.right.toFixed(0)},${b.bottom.toFixed(0)}`;
  await reportOnly(testInfo, 'tl corner',
    `block ${rect(tlBlock)}; ${isWide(page) ? 'band' : 'Navigate list'} ${rect(tlTargetBox)}; `
    + `intersect ${overlaps(tlBlock, tlTargetBox)}; screenshot tl-corner-navigate-${testInfo.project.name}.png`);
});

test('keyboard: from the top of the page to a crew room through Crew', async ({ page }) => {
  await openApp(page);
  await expect(nav(page)).toBeVisible();
  await expect(rosterHeading(page)).toHaveCount(0);
  await expect(room(page)).toHaveCount(0);

  const focusIn = (container: Locator) => container.evaluate(el => el.contains(document.activeElement));
  const focusedName = () => page.evaluate(() => {
    const el = document.activeElement;
    return el === document.body ? '' : (el?.textContent ?? '').trim();
  });

  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
  expect(await focusedName(), 'focus starts on the page body').toBe('');
  let presses = 0;
  while (!(await focusIn(nav(page))) && presses < 3) {
    await page.keyboard.press('Tab');
    presses += 1;
  }
  expect(await focusIn(nav(page)), 'Tab reaches the band within three presses').toBe(true);

  if (isWide(page)) {
    expect(await focusedName(), 'the first stop in the band is Crew').toBe('Crew');
  } else {
    expect(await focusedName(), 'the first stop in the band is Conversations').toBe('Conversations');
    await page.keyboard.press('Tab');
    expect(await focusedName()).toBe('Navigate');
    await page.keyboard.press('Enter');
    await expect(navigateToggle(page)).toHaveAttribute('aria-expanded', 'true');
    await page.keyboard.press('Tab');
    expect(await focusedName(), 'the first item of the list is Crew').toBe('Crew');
  }
  await page.keyboard.press('Enter');
  await expect(rosterHeading(page)).toBeVisible();

  const roster = rosterHeading(page).locator('../..');
  const alphaRow = roster.getByRole('button', { name: /Alpha/ });
  await expect(alphaRow).toHaveCount(1);
  await expect(alphaRow).toBeEnabled();
  let reached = false;
  for (let press = 0; press < 20 && !reached; press++) {
    await page.keyboard.press('Tab');
    reached = await alphaRow.evaluate(el => el === document.activeElement);
  }
  expect(reached, 'Tab reaches the Alpha row of the roster').toBe(true);
  expect(await focusIn(roster)).toBe(true);
  await page.keyboard.press('Enter');
  await expect(room(page)).toBeVisible();
  await expect(rosterHeading(page)).toHaveCount(0);

  await page.keyboard.press('Escape');
  await expect(room(page)).toHaveCount(0);
  await expect(conversations(page)).toBeFocused();
});

test('the band stays clear of the global chat', async ({ page }, testInfo) => {
  await openApp(page);
  await expect(commandBar(page)).toHaveCount(0);
  await expect(nav(page)).toBeVisible();
  await page.getByText('Ask ProbOS...', { exact: true }).click();
  await expect(commandBar(page)).toBeFocused();
  await commandBar(page).fill('a long line for the global chat '.repeat(12));
  await expect(commandBar(page)).toBeFocused();

  // The fixed container that holds the expanded input.
  const surface = await commandBar(page).evaluate(input => {
    let el: HTMLElement | null = input.parentElement;
    while (el && getComputedStyle(el).position !== 'fixed') el = el.parentElement;
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
  });
  expect(surface, 'the input has a fixed container').not.toBeNull();
  expect(surface!.width).toBeGreaterThan(0);
  expect(surface!.height).toBeGreaterThan(0);

  await expect(nav(page)).toBeVisible();
  const band = await boxOf(nav(page));
  expect(band.width).toBeGreaterThan(0);
  expect(band.height).toBeGreaterThan(0);
  const surfaceBox: Box = { name: 'global chat', kind: 'band', ...surface! };
  expect(overlaps(band, surfaceBox), 'the band does not meet the expanded global chat').toBe(false);
  await page.screenshot({ path: screenshotPath(testInfo, 'band-global-chat') });
});

test("the hearing block covers neither the Bridge's first section nor the room's Close", async ({ page }, testInfo) => {
  await openApp(page);
  await expect(hearingBlock(page)).toBeVisible();
  for (const callsign of hearingCallsigns) {
    await expect(hearingBlock(page).getByText(callsign, { exact: true })).toBeVisible();
  }
  const block = await boxOf(hearingBlock(page));
  expect(block.width).toBeGreaterThan(0);
  expect(block.height).toBeGreaterThan(0);

  await launcher(page).click();
  await expect(launcher(page)).toHaveAttribute('aria-expanded', 'true');
  await expect(bridgePanel(page)).not.toHaveAttribute('inert');
  const firstSection = page.locator('#bridge-panel button[aria-expanded]').first();
  await expect(firstSection).toBeVisible();
  // The premise: the block is over the Bridge's horizontal span, so clearing it is the Bridge's work.
  // The panel slides in: it is measured once it has settled at its own width against the right edge.
  const settledLeft = viewportWidth(page) - Math.min(380, viewportWidth(page));
  await expect.poll(async () => (await boxOf(bridgePanel(page))).left).toBe(settledLeft);
  const panel = await boxOf(bridgePanel(page));
  expect(block.left < panel.right && block.right > panel.left, 'the block is over the Bridge').toBe(true);
  const section = await boxOf(firstSection);
  expect(section.width).toBeGreaterThan(0);
  expect(section.height).toBeGreaterThan(0);
  expect(overlaps(section, block), "the block does not cover the Bridge's first section").toBe(false);
  await page.screenshot({ path: screenshotPath(testInfo, 'hearing-bridge') });

  await page.getByRole('button', { name: 'Close Bridge', exact: true }).click();
  await expect(launcher(page)).toHaveAttribute('aria-expanded', 'false');
  await expect(bridgePanel(page)).toHaveAttribute('inert', '');
  await expect(hearingBlock(page)).toBeVisible();

  await openAlphaByPalette(page);
  const close = room(page).getByRole('button', { name: 'Close profile', exact: true });
  await expect(close).toBeVisible();
  const closeBox = await boxOf(close);
  expect(closeBox.width, "the room's Close is at least 24 px wide").toBeGreaterThanOrEqual(MIN_TARGET);
  expect(closeBox.height, "the room's Close is at least 24 px high").toBeGreaterThanOrEqual(MIN_TARGET);
  const centre = { x: (closeBox.left + closeBox.right) / 2, y: (closeBox.top + closeBox.bottom) / 2 };
  const hit = await close.evaluate((button, point) => {
    const el = document.elementFromPoint(point.x, point.y);
    return el !== null && button.contains(el);
  }, centre);
  expect(hit, "the room's Close is the element at its own centre").toBe(true);
  const blockNow = await boxOf(hearingBlock(page));
  const roomBox = await boxOf(room(page));
  await reportOnly(testInfo, 'room and block',
    `block ${blockNow.left.toFixed(0)},${blockNow.top.toFixed(0)}-${blockNow.right.toFixed(0)},${blockNow.bottom.toFixed(0)}; `
    + `room ${roomBox.left.toFixed(0)},${roomBox.top.toFixed(0)}-${roomBox.right.toFixed(0)},${roomBox.bottom.toFixed(0)}`);
  await page.screenshot({ path: screenshotPath(testInfo, 'hearing-room') });
});

test('the stage tabs live in the band', async ({ page }) => {
  await openApp(page);
  await expect(nav(page)).toBeVisible();
  expect(await mainViewer(page)).toBe('canvas');
  // On the canvas the tabs are not shown at all.
  await expect(nav(page).getByRole('button', { name: 'CANVAS', exact: true })).toHaveCount(0);

  await chooseWork(page);
  if (isWide(page)) {
    const tab = nav(page).getByRole('button', { name: 'CANVAS', exact: true });
    await expect(tab).toBeVisible();
    const fixedAncestors = await tab.evaluate(el => {
      const out: string[] = [];
      for (let node = el.parentElement; node && node.tagName !== 'NAV'; node = node.parentElement) {
        if (getComputedStyle(node).position === 'fixed') out.push(node.tagName);
      }
      return { inNav: el.closest('nav[aria-label="Ship navigation"]') !== null, fixed: out };
    });
    expect(fixedAncestors.inNav).toBe(true);
    expect(fixedAncestors.fixed, 'no stage-tab container is fixed').toEqual([]);
    expect(await tab.evaluate(el => getComputedStyle(el).position)).not.toBe('fixed');
  } else {
    const list = await openNavigate(page);
    await expect(list.getByText('View', { exact: true })).toBeVisible();
    await expect(list.getByRole('button', { name: 'CANVAS', exact: true })).toBeVisible();
  }
});

test('the docked Ward Room starts below the band', async ({ page }) => {
  await openApp(page);
  await page.evaluate(() => (window as unknown as AppWindow).__store.setState({ wardRoomDisplayMode: 'docked' }));
  const wardRoom = page.locator('[data-testid="wardroom-panel"]');
  await expect(wardRoom).toHaveAttribute('data-mode', 'docked');
  expect(await page.evaluate(() => (window as unknown as AppWindow).__store.getState().wardRoomOpen)).toBe(false);
  await expect(nav(page)).toBeVisible();

  await runPalette(page, '>ward room');
  const opened = page.locator('[data-testid="wardroom-panel"]:not([inert])');
  await expect(opened).toBeVisible();
  await expect(opened).toHaveAttribute('data-mode', 'docked');
  const panel = await boxOf(opened);
  expect(panel.width).toBeGreaterThan(0);
  expect(panel.height).toBeGreaterThan(0);
  expect(panel.top, 'the docked Ward Room starts at the band bottom').toBe(BAND_BOTTOM_MAX);
  const buttons = await bandBoxes(page);
  expect(buttons.filter(b => b.kind === 'band').length).toBeGreaterThan(0);
  for (const b of buttons.filter(button => button.kind !== 'launcher')) {
    expect(overlaps(panel, b), `the docked Ward Room does not cover ${b.name}`).toBe(false);
  }
});
