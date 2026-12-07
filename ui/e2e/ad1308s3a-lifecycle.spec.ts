import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  mkAgent, installIssue1369Isolation,
  type Issue1369IsolationEvidence, type Issue1369IsolationOptions,
} from './_helpers';

/* AD-1308 slice 3a: what only a real browser can show about how the four places open, close and give focus back.
 *
 * Conversations, the crew roster, the Ward Room and Ship's Records take focus when they open, close on Escape from inside,
 * and return focus to the control that opened them or, when it is gone, to the band item that names the place (to Navigate
 * below 900 px, to Conversations for the Ward Room). jsdom has no layout and no `inert`, so this spec drives each place from
 * the real band by keyboard at 390, 768, 1440 and 1920 and reads `document.activeElement` after every step: tests 1 and 7 (the
 * band's places, and the place that opens over another), 3 (the Ward Room), 4 (a task form inside the quarters), 2 (Escape
 * aimed at the band leaves Ship's Records open) and 6 (Records can be left by Escape at every width). Test 5 measures the
 * stage tabs (24 px) and the band's clearance. Test 8 asserts the ring: each place's root, which holds focus when the place
 * opens and matches :focus-visible, draws no outline of its own, and the first control Tab reaches does. Report only, never
 * asserted: the rect of Records' Close (F74).
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2-host.spec.ts): it answers a request
 * from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything
 * else. Each test ends with `escapedHttp`, `escapedSockets` and `browserErrors` empty.
 * Run only with playwright.ad1308s3a.config.ts (port 5203, no proxy).
 *
 * A `beforeAll` warm-up loads the app once, with no backend, and waits for Vite to publish its optimized
 * dependencies: the helper denies a dependency file not yet on disk, which fails a cold tree's first test. */

const generation = '13080000000000000004000000000004';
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
const NAVIGATE_ID = 'hxi-nav-more';

type Place = 'crew' | 'conversations' | 'knowledge';
const PLACES: Place[] = ['crew', 'conversations', 'knowledge'];
const ROOT_TEST_ID: Record<Place, string> = {
  crew: 'crew-roster-panel',
  conversations: 'chats-panel',
  knowledge: 'knowledge-browser-panel',
};

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
  mainViewer: string;
  knowledgeBrowserOpen: boolean;
  openWardRoom: () => Promise<void>;
}

interface AppWindow extends Window {
  __store: {
    getState: () => AppState;
  };
  __escapes?: string[];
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
  if (!baseURL) throw new Error('The isolated ad1308s3a config must supply baseURL');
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

// Exact keys only. An empty hearing state and no active game are valid answers that render nothing; a denied read
// of either would put a problem panel over the page. The first 24 keys are 2b's: each answers a read that the app,
// the Bridge, the Ward Room, the Work Board or the quarters make when a test opens them. The last 8 answer the reads of
// the places these tests open (Crew, Conversations, Ship's Records, the quarters' Work tab) with the empty page each
// consumer accepts; each was a `deniedHttp` entry of this spec's first run.
function fixtures(): Issue1369IsolationOptions['fixtures'] {
  const answer = (body: unknown) => () => body;
  return new Map<string, () => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    [`GET /api/agent/${alpha.id}/profile`, answer(telemetry.profile)],
    [`GET /api/agent/${alpha.id}/chat/history`, answer({ memories: [] })],
    [`GET /api/agent/${beta.id}/profile`, answer(betaProfile)],
    [`GET /api/agent/${beta.id}/chat/history`, answer({ memories: [] })],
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
    ['GET /api/crew/presence', answer({ presence: {} })],
    ['GET /api/threads?include_archived=false&limit=100', answer({ threads: [] })],
    ['GET /api/threads/summaries', answer({ summaries: {} })],
    ['GET /api/records/browse', answer({ documents: [], count: 0, filters_applied: {} })],
    ['GET /api/records/graph?include_quality=true&include_suggested=true', answer({
      nodes: [], edges: [], generated_at: 1_700_000_000, node_count: 0, edge_count: 0,
    })],
    ['GET /api/records/timeline?bucket=day', answer({ buckets: [], total: 0, bucket: 'day' })],
    [`GET /api/work-items?assigned_to=${alpha.id}&limit=101`, answer(emptyWorkPage)],
    [`GET /api/work-items?assigned_to=${alpha.id}&status=done&limit=11`, answer(emptyWorkPage)],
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
  if (!baseURL) throw new Error('The isolated ad1308s3a config must supply baseURL');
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
const knowledgeOpen = (page: Page) => page.evaluate(
  () => (window as unknown as AppWindow).__store.getState().knowledgeBrowserOpen,
);

const room = (page: Page): Locator => page.getByRole('region', { name: 'Alpha', exact: true });
const composer = (page: Page): Locator => page.locator('input[placeholder="Message..."]');
const commandBar = (page: Page): Locator => page.locator('input[placeholder="Ask ProbOS..."]');
const conversations = (page: Page): Locator => page.locator('#hxi-conversations');
const nav = (page: Page): Locator => page.locator('nav[aria-label="Ship navigation"]');
const launcher = (page: Page): Locator => page.locator('#bridge-launcher');
const navigateToggle = (page: Page): Locator => nav(page).getByRole('button', { name: 'Navigate', exact: true });
const wardRoomPanel = (page: Page): Locator => page.locator('[data-testid="wardroom-panel"]');
const placeRoot = (page: Page, place: Place): Locator => page.locator(`[data-testid="${ROOT_TEST_ID[place]}"]`);
const viewportWidth = (page: Page): number => page.viewportSize()?.width ?? 0;
const isWide = (page: Page): boolean => viewportWidth(page) >= NARROW_BELOW;

// Conversations keeps its launcher id; every other band item is `hxi-nav-<id>` (components/shell/navAnchors.ts).
const bandItemId = (place: Place): string => (place === 'conversations' ? 'hxi-conversations' : `hxi-nav-${place}`);
// Where focus returns when a place closes with no opener left: its band item, or Navigate below 900 px.
// Conversations is always in the band.
const returnTargetId = (page: Page, place: Place): string => (
  place === 'conversations' || isWide(page) ? bandItemId(place) : NAVIGATE_ID
);

const focusIn = (container: Locator): Promise<boolean> => container.evaluate(el => el.contains(document.activeElement));
const isFocused = (locator: Locator): Promise<boolean> => locator.evaluate(el => el === document.activeElement);

// Waits for two animation frames.
const settle = (page: Page): Promise<void> => page.evaluate(
  () => new Promise<void>(resolve => { requestAnimationFrame(() => requestAnimationFrame(() => resolve())); }),
);

// Every Escape that reaches the page, with the id of its target, seen before React: a test that presses Escape and
// expects nothing to change shows here that the key was delivered, and to which element.
async function recordEscapes(page: Page): Promise<void> {
  await page.evaluate(() => {
    const w = window as unknown as AppWindow;
    w.__escapes = [];
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape') w.__escapes?.push((event.target as HTMLElement).id);
    }, true);
  });
}
const escapesSeen = (page: Page): Promise<string[]> => page.evaluate(
  () => (window as unknown as AppWindow).__escapes ?? [],
);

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

// No two boxes overlap (touching edges are allowed), each is inside the window, and every control in the band, the stage
// tabs included, and the launcher reaches 24 px.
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
    expect(b.width, `${phase}: ${b.name} is at least 24 px wide`).toBeGreaterThanOrEqual(MIN_TARGET);
    expect(b.height, `${phase}: ${b.name} is at least 24 px high`).toBeGreaterThanOrEqual(MIN_TARGET);
  }
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      expect(overlaps(boxes[i], boxes[j]), `${phase}: ${boxes[i].name} and ${boxes[j].name} do not overlap`).toBe(false);
    }
  }
  const navBox = await boxOf(nav(page));
  expect(navBox.height, `${phase}: the band has a height`).toBeGreaterThan(0);
  expect(navBox.bottom, `${phase}: the band's bottom`).toBeLessThanOrEqual(BAND_BOTTOM_MAX);
  const stages = boxes.filter(b => b.kind === 'stage');
  if (stages.length > 0) {
    await reportOnly(testInfo, `stage-tabs ${phase}`,
      stages.map(b => `${b.name} ${b.width.toFixed(1)}x${b.height.toFixed(1)}`).join(', '));
  }
  return boxes;
}

// Opens Navigate, by click or by keyboard (focus the toggle, press Enter), and returns its list.
async function openNavigate(page: Page, viaKeyboard = false): Promise<Locator> {
  await expect(navigateToggle(page)).toHaveAttribute('aria-expanded', 'false');
  if (viaKeyboard) {
    await navigateToggle(page).focus();
    await expect(navigateToggle(page)).toBeFocused();
    await page.keyboard.press('Enter');
  } else {
    await navigateToggle(page).click();
  }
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

// Closes the open Ward Room by keyboard: Tab to Close Ward Room (at most 12 presses), then Enter.
async function closeWardRoomByKeyboard(page: Page, wardRoom: Locator): Promise<void> {
  const close = wardRoom.getByRole('button', { name: 'Close Ward Room', exact: true });
  await expect(close, 'Close Ward Room is there').toBeVisible();
  let presses = 0;
  while (!(await isFocused(close)) && presses < 12) {
    await page.keyboard.press('Tab');
    presses += 1;
  }
  expect(await isFocused(close), `Tab reaches Close Ward Room within 12 presses (took ${presses})`).toBe(true);
  await page.keyboard.press('Enter');
  await expect(wardRoom, 'Enter closed the Ward Room').toHaveAttribute('inert', '');
}

// Activates a place's band item by keyboard: focus the item, press Enter. Below 900 px every item but Conversations sits in
// the Navigate list, which is opened by keyboard first. Asserts its own premises: the place was closed, the item is there,
// the place is open, and focus is inside it.
async function openFromBand(page: Page, place: Place): Promise<void> {
  const root = placeRoot(page, place);
  await expect(root, `${place} is closed before its band item is activated`).toHaveCount(0);
  if (place !== 'conversations' && !isWide(page)) await openNavigate(page, true);
  const item = page.locator(`#${bandItemId(place)}`);
  await expect(item, `the ${place} band item is there`).toBeVisible();
  await item.focus();
  await expect(item).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(root, `${place} is open`).toBeVisible();
  await expect.poll(() => focusIn(root), { message: `focus is inside ${place}` }).toBe(true);
}

// How the element that holds focus shows it: its computed outline and shadow, and whether the browser matches :focus-visible.
const focusIndication = (page: Page) => page.evaluate(() => {
  const el = document.activeElement as HTMLElement;
  const style = getComputedStyle(el);
  return {
    tag: el.tagName.toLowerCase(), id: el.id, testId: el.getAttribute('data-testid') ?? '',
    name: el.getAttribute('aria-label') ?? (el.textContent ?? '').trim().slice(0, 40),
    outlineStyle: style.outlineStyle, outlineWidth: style.outlineWidth, outlineColor: style.outlineColor,
    boxShadow: style.boxShadow, focusVisible: el.matches(':focus-visible'),
  };
});

// A place that has just opened: its root holds focus and draws no ring of its own; the first Tab lands on a control
// inside it that does, and Escape from there closes the place (the caller asserts the close).
async function expectRootRinglessAndControlRinged(page: Page, testInfo: TestInfo, place: string, root: Locator): Promise<void> {
  await expect(root, `${place}: the root is visible`).toBeVisible();
  await expect(root, `${place}: the root holds focus`).toBeFocused();
  const rootRing = await focusIndication(page);
  expect(rootRing.focusVisible, `${place}: the root matches :focus-visible, so a missing ring is a real absence`).toBe(true);
  await reportOnly(testInfo, `root ${place}`, JSON.stringify({ project: testInfo.project.name, place, ...rootRing }));
  expect(rootRing.outlineStyle, `${place}: the root draws no outline of its own`).toBe('none');

  await page.keyboard.press('Tab');
  await expect.poll(
    () => root.evaluate(el => el !== document.activeElement && el.contains(document.activeElement)),
    { message: `${place}: Tab moved focus to a control inside the root` },
  ).toBe(true);
  const controlRing = await focusIndication(page);
  await reportOnly(testInfo, `first control ${place}`, JSON.stringify({ project: testInfo.project.name, place, ...controlRing }));
  expect(controlRing.outlineStyle, `${place}: the first control (${controlRing.tag} ${controlRing.name}) keeps its ring`).not.toBe('none');
}

test('each place opened from the band takes focus, closes on Escape and returns focus to the band', async ({ page }) => {
  await openApp(page);
  await expect(nav(page)).toBeVisible();

  for (const place of PLACES) {
    const root = placeRoot(page, place);
    await openFromBand(page, place);
    await page.keyboard.press('Escape');
    await expect(root, `Escape closed ${place}`).toHaveCount(0);
    await expect(page.locator(`#${returnTargetId(page, place)}`), `focus is back on the band after ${place}`).toBeFocused();
  }
});

test("Escape aimed at the band leaves Ship's Records open", async ({ page }) => {
  await openApp(page);
  await openFromBand(page, 'knowledge');
  const records = placeRoot(page, 'knowledge');
  expect(await knowledgeOpen(page), "Ship's Records is open before Escape").toBe(true);

  if (isWide(page)) {
    const crew = page.locator(`#${bandItemId('crew')}`);
    await expect(crew, 'the Crew band item is there').toBeVisible();
    await crew.focus();
    await expect(crew).toBeFocused();
    await recordEscapes(page);
    await page.keyboard.press('Escape');
    await settle(page);
    expect(await escapesSeen(page), 'the Escape reached the Crew item').toEqual([bandItemId('crew')]);
  } else {
    // Focus Navigate and open its list: that Escape belongs to the band, whose list it closes.
    await openNavigate(page, true);
    await recordEscapes(page);
    await page.keyboard.press('Escape');
    await expect(navigateToggle(page), 'the Escape closed the Navigate list').toHaveAttribute('aria-expanded', 'false');
    await settle(page);
    expect(await escapesSeen(page), 'the Escape reached Navigate').toEqual([NAVIGATE_ID]);
    await expect(navigateToggle(page)).toBeFocused();
  }
  await expect(records, "Ship's Records is still open").toBeVisible();
  expect(await knowledgeOpen(page)).toBe(true);
});

test('the Ward Room closes by keyboard', async ({ page }) => {
  await openApp(page);
  const wardRoom = wardRoomPanel(page);
  await expect(wardRoom, 'the Ward Room is closed before the palette opens it').toHaveAttribute('inert', '');

  await runPalette(page, '>ward room');
  await expect(wardRoom, 'the Ward Room is open').not.toHaveAttribute('inert');
  await expect(wardRoom).toBeVisible();
  await expect.poll(() => focusIn(wardRoom), { message: 'focus is inside the Ward Room' }).toBe(true);

  await closeWardRoomByKeyboard(page, wardRoom);
  // The palette input opened the Ward Room and is still mounted, so focus returns to it.
  await expect(commandBar(page), 'focus is back on the palette input that opened the Ward Room').toBeFocused();

  // Opened with nothing focused (a deep link opens it so), the Ward Room has no opener to return to: Conversations, where
  // its group threads are listed, takes focus.
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
  expect(await page.evaluate(() => document.activeElement === document.body), 'nothing holds focus').toBe(true);
  await page.evaluate(() => { void (window as unknown as AppWindow).__store.getState().openWardRoom(); });
  await expect(wardRoom, 'the Ward Room is open again').not.toHaveAttribute('inert');
  await expect.poll(() => focusIn(wardRoom), { message: 'focus is inside the reopened Ward Room' }).toBe(true);
  await closeWardRoomByKeyboard(page, wardRoom);
  await expect(conversations(page), 'focus is on Conversations').toBeFocused();
});

test('a closed task form returns focus, and the next Escape closes the quarters', async ({ page }) => {
  await openApp(page);
  await openAlphaByPalette(page);

  // The bar collapses on a mousedown outside it, a listener registered 100 ms after the bar opens: the idempotent Work tab
  // click is retried until the bar's input is gone, so its quarters' opener cannot take the focus the next Escape returns.
  const work = room(page).getByRole('button', { name: 'Work', exact: true });
  await expect(commandBar(page), 'the palette bar is open before it is dismissed').toBeVisible();
  await expect(async () => {
    await work.click();
    await expect(commandBar(page)).toHaveCount(0, { timeout: 1000 });
  }, 'a mousedown outside the palette bar collapsed it').toPass({ timeout: 10_000 });
  await expect(room(page), 'the quarters are open after the bar collapsed').toBeVisible();
  const create = room(page).getByRole('button', { name: '+ Create Task', exact: true });
  await expect(create, 'the Work tab shows + Create Task').toBeVisible();
  await create.focus();
  await expect(create).toBeFocused();
  await page.keyboard.press('Enter');

  const title = room(page).getByPlaceholder('Task title...');
  await expect(title, 'the form is open with its title field focused').toBeFocused();
  await page.keyboard.type('x');
  await expect(title).toHaveValue('x');

  await page.keyboard.press('Escape');
  await expect(title, 'Escape closed the form').toHaveCount(0);
  await expect(room(page), 'the quarters stay open').toBeVisible();
  await expect(create, '+ Create Task has focus again').toBeFocused();

  await page.keyboard.press('Escape');
  await expect(room(page), 'the next Escape closed the quarters').toHaveCount(0);
  await expect(conversations(page), 'focus is on Conversations').toBeFocused();
});

test('the stage tabs are 24 px and the band still has no overlap', async ({ page }, testInfo) => {
  await openApp(page);
  await expect(nav(page)).toBeVisible();
  await expect(launcher(page)).toBeVisible();

  await chooseWork(page);
  // Below 900 px the stage tabs are in the Navigate list.
  if (!isWide(page)) await openNavigate(page);
  const boxes = await expectBandClear(page, testInfo, 'work');
  const stages = boxes.filter(b => b.kind === 'stage');
  expect(stages.map(b => b.name), 'the stage tabs were found').toEqual(expect.arrayContaining(['CANVAS', 'SYSTEM', 'WORK', 'BILLS']));
});

test("Ship's Records can be left by Escape at every width", async ({ page }, testInfo) => {
  await openApp(page);
  await openFromBand(page, 'knowledge');

  // Report only (F74): below 900 px Records' own Close can lie outside the window. Escape is the way out there.
  const close = page.locator('[data-testid="knowledge-close"]');
  await expect(close, "Records' Close is there").toBeVisible();
  const rect = await boxOf(close);
  expect(rect.width).toBeGreaterThan(0);
  expect(rect.height).toBeGreaterThan(0);
  const viewport = page.viewportSize();
  expect(viewport).not.toBeNull();
  const inside = rect.left >= 0 && rect.top >= 0 && rect.right <= viewport!.width && rect.bottom <= viewport!.height;
  await reportOnly(testInfo, 'knowledge-close',
    `${testInfo.project.name}: rect ${rect.left.toFixed(0)},${rect.top.toFixed(0)}-${rect.right.toFixed(0)},${rect.bottom.toFixed(0)} `
    + `(${rect.width.toFixed(1)}x${rect.height.toFixed(1)}); viewport ${viewport!.width}x${viewport!.height}; inside the viewport: ${inside}`);

  await page.keyboard.press('Escape');
  await expect(placeRoot(page, 'knowledge'), "Escape closed Ship's Records").toHaveCount(0);
  expect(await knowledgeOpen(page)).toBe(false);
});

test('with Conversations open, Knowledge chosen from the band: Escape returns focus to the control that opened Knowledge', async ({ page }) => {
  await openApp(page);
  await openFromBand(page, 'conversations');
  const chats = placeRoot(page, 'conversations');
  await expect(chats, 'Conversations is open').toBeVisible();

  // Knowledge is chosen from the band while Conversations is open: at 1440 its band item, below 900 px its item in Navigate.
  await openFromBand(page, 'knowledge');
  await expect(chats, 'the host closed Conversations when Knowledge opened').toHaveCount(0);
  const records = placeRoot(page, 'knowledge');
  await expect(records, "Ship's Records is open").toBeVisible();
  await expect.poll(() => focusIn(records), { message: "focus is inside Ship's Records" }).toBe(true);

  await page.keyboard.press('Escape');
  await expect(records, "Escape closed Ship's Records").toHaveCount(0);
  await expect(page.locator(`#${returnTargetId(page, 'knowledge')}`), 'focus is on the control that opened Knowledge').toBeFocused();
  await expect(conversations(page), 'focus is not on the Conversations item').not.toBeFocused();
});

test("each place's root shows no focus ring of its own and its first control does", async ({ page }, testInfo) => {
  await openApp(page);
  await expect(nav(page)).toBeVisible();

  for (const place of PLACES) {
    const root = placeRoot(page, place);
    await openFromBand(page, place);
    await expectRootRinglessAndControlRinged(page, testInfo, place, root);
    await page.keyboard.press('Escape');
    await expect(root, `Escape from the first control closed ${place}`).toHaveCount(0);
  }

  const wardRoom = wardRoomPanel(page);
  await expect(wardRoom, 'the Ward Room is closed before the palette opens it').toHaveAttribute('inert', '');
  await runPalette(page, '>ward room');
  await expect(wardRoom, 'the Ward Room is open').not.toHaveAttribute('inert');
  await expectRootRinglessAndControlRinged(page, testInfo, 'wardroom', wardRoom);
  await page.keyboard.press('Escape');
  await expect(wardRoom, 'Escape from the first control closed the Ward Room').toHaveAttribute('inert', '');
});
