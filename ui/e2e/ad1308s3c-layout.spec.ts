import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  mkAgent, installIssue1369Isolation,
  type Issue1369IsolationEvidence, type Issue1369IsolationOptions,
} from './_helpers';

/* AD-1308 slice 3c, the browser spec: what the layout does in a real window (#1990 UH-F6, F32, F68, F71)
 *
 * L0 measures, report-only, whether a live camera or screen indicator covers BRIDGE or a band control (F32).
 * L1 checks that an oversized stored room starts below the band and BRIDGE, and that every band control and Navigate item passes a hit test.
 * L2 checks that a legacy room size migrates to the versioned key, survives reloads, and that the legacy key keeps the latest size.
 * L3 checks that Ship's Records' Close is on screen at every width.
 * L4 checks that a hearing block in a bottom corner covers neither the Bridge's last row and SHUTDOWN footer nor the room's composer (F68).
 * L5 checks that a hearing block in the top-left corner does not cover the open Navigate list, and that the list stays on screen in a short window and after a height-only resize (F71).
 * L6 checks that a live camera and screen indicator cover neither BRIDGE nor the band in either top corner, and that the hearing block sits below them (F32).
 *
 * L0 in detail: a measurement, taken at the base `ui/src` before any indicator changes (S3c-D11). For the corner `tr` and then `tl` it turns
 * the camera live and then the screen, through their stores, and reports the two indicators' rects, the rects of BRIDGE and of
 * every band control, every intersection between them, and what `document.elementFromPoint` returns at each control's centre.
 * It asserts only that its own fixtures took effect (each indicator is visible, the camera's `data-corner` is the corner under
 * test, no hearing block renders, the controls were found), never the verdict, which is applied from the report: F32 is
 * confirmed if, at any width, BRIDGE's centre or any band control's centre hits an indicator.
 *
 * The harness denies getUserMedia and getDisplayMedia on purpose, so no stream can start (S3c-D12): the stores the
 * indicators render from are the fixture, and the indicators being visible shows that the page's store is the app's own.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2-host.spec.ts): it answers a request
 * from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything
 * else. Each test ends with `escapedHttp`, `escapedSockets` and `browserErrors` empty.
 * Run only with playwright.ad1308s3c.config.ts (port 5209, no proxy).
 *
 * A `beforeAll` warm-up loads the app once, with no backend, and waits for Vite to publish its optimized
 * dependencies: the helper denies a dependency file not yet on disk, which fails a cold tree's first test. */

const generation = '13080000000000000005000000000005';
const alpha = mkAgent('alpha', 'Alpha', 'science');
const beta = mkAgent('beta', 'Beta');
const telemetry: { profile: Record<string, unknown> } = JSON.parse(
  readFileSync(new URL('./fixtures/issue1370-telemetry.json', import.meta.url), 'utf8'),
);
const betaProfile = { ...telemetry.profile, id: beta.id, callsign: 'Beta', displayName: 'Beta' };

const STAGE_LABELS = ['CANVAS', 'KANBAN', 'SYSTEM', 'WORK', 'BILLS'];
const CORNER_KEY = 'probos.camera.indicator_corner';
const CORNERS = ['tr', 'tl'] as const;
type Corner = (typeof CORNERS)[number];
// L4 seeds the bottom corners, which L0 does not measure.
const BOTTOM_CORNERS = ['bl', 'br'] as const;
type BottomCorner = (typeof BOTTOM_CORNERS)[number];
type AnyCorner = Corner | BottomCorner;
type Indicator = 'camera' | 'screen';

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
}

interface AppWindow extends Window {
  __store: {
    getState: () => AppState;
  };
}

interface Rect {
  left: number;
  top: number;
  right: number;
  bottom: number;
  width: number;
  height: number;
}

interface Box extends Rect {
  name: string;
  kind: 'band' | 'stage' | 'launcher';
}

interface Overlap {
  area: number;
  intersects: boolean;
}

// What `document.elementFromPoint` returns at a control's centre: the control or a descendant of it (`onControl`), else
// `what` is the data-testid or tag of the element returned, and `indicator` names the indicator that contains it, if any.
interface CentreHit {
  name: string;
  x: number;
  y: number;
  onControl: boolean;
  what: string | null;
  indicator: Indicator | null;
}

interface ControlMeasure {
  name: string;
  kind: Box['kind'];
  rect: Rect;
  camera: Overlap;
  screen: Overlap;
  centre: { x: number; y: number };
  centreHit: { onControl: boolean; what: string | null; indicator: Indicator | null };
}

interface CornerMeasure {
  corner: Corner;
  camera: Rect;
  screen: Rect;
  controls: ControlMeasure[];
  centresOnAnIndicator: string[];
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
  if (!baseURL) throw new Error('The isolated ad1308s3c config must supply baseURL');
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
// Four crew entries, shaped as the vessel's /api/hearing/state answers: the `hearingCrew` of ad1308s2b-band.spec.ts, copied.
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
// What GET /api/hearing/state answers now: read when the request arrives, as in 2b's spec. Only L4, L5 and L6 show a hearing block.
let hearingNow: unknown = emptyHearing;

// Exact keys only, the table of 3a's spec unchanged. Each key answers a read that the app, the Bridge, the Ward Room, the
// Work Board, Crew, Conversations, Ship's Records or the quarters make, and each was a `deniedHttp` entry of an earlier run.
// An empty hearing state and no active game are valid answers that render nothing; a denied read of either would put a
// problem panel over the page. L0 opens no place: the isolation file of its first run lists the keys it asked for.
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
  if (!baseURL) throw new Error('The isolated ad1308s3c config must supply baseURL');
  hearingNow = emptyHearing;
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

const cameraIndicator = (page: Page): Locator => page.locator('[data-testid="camera-live-indicator"]');
const screenIndicator = (page: Page): Locator => page.locator('[data-testid="screen-live-indicator"]');
const hearingBlock = (page: Page): Locator => page.locator('[data-testid="hearing-status"]');

// Waits for two animation frames.
const settle = (page: Page): Promise<void> => page.evaluate(
  () => new Promise<void>(resolve => { requestAnimationFrame(() => requestAnimationFrame(() => resolve())); }),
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

// useCameraStore reads the corner once, when its module is evaluated, so the key is set before the reload that evaluates it
// (as 2b's spec does).
async function seedCornerAndReload(page: Page, corner: AnyCorner): Promise<void> {
  await page.evaluate(([key, value]) => localStorage.setItem(key, value), [CORNER_KEY, corner]);
  await page.reload();
  await waitForApp(page);
}

// The stores the indicators render from, imported as the app does (the precedent: consulted-evidence.spec.ts).
async function goLive(page: Page, indicator: Indicator): Promise<void> {
  await page.evaluate(async which => {
    if (which === 'camera') {
      const { useCameraStore } = await import('/src/store/useCameraStore.ts');
      useCameraStore.getState().setActive(true, 'ad1308s3c-l0-camera');
    } else {
      const { useScreenStore } = await import('/src/store/useScreenStore.ts');
      useScreenStore.getState().setActive(true, 'ad1308s3c-l0-screen');
    }
  }, indicator);
}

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

// The same controls as bandBoxes, in the same order.
async function centreHits(page: Page): Promise<CentreHit[]> {
  return page.evaluate(() => {
    const navEl = document.querySelector('nav[aria-label="Ship navigation"]');
    const controls: Element[] = Array.from(navEl?.querySelectorAll('button') ?? []);
    const bridge = document.getElementById('bridge-launcher');
    if (bridge) controls.push(bridge);
    return controls.map(control => {
      const r = control.getBoundingClientRect();
      const x = r.left + r.width / 2;
      const y = r.top + r.height / 2;
      const hit = document.elementFromPoint(x, y);
      const onControl = hit !== null && control.contains(hit);
      const indicator: 'camera' | 'screen' | null = hit?.closest('[data-testid="camera-live-indicator"]') ? 'camera'
        : hit?.closest('[data-testid="screen-live-indicator"]') ? 'screen' : null;
      const what = onControl ? null
        : hit === null ? 'none (the centre is outside the window)'
          : hit.getAttribute('data-testid') ?? hit.tagName.toLowerCase();
      return { name: (control.textContent ?? '').trim(), x, y, onControl, what, indicator };
    });
  });
}

const rectOf = (locator: Locator): Promise<Rect> => locator.evaluate(el => {
  const r = el.getBoundingClientRect();
  return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
});

// Touching edges overlap nothing.
function overlap(a: Rect, b: Rect): Overlap {
  const width = Math.min(a.right, b.right) - Math.max(a.left, b.left);
  const height = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
  const area = width > 0 && height > 0 ? width * height : 0;
  return { area, intersects: area > 0 };
}

async function measureCorner(page: Page, corner: Corner): Promise<CornerMeasure> {
  const camera = await rectOf(cameraIndicator(page));
  const screen = await rectOf(screenIndicator(page));
  const boxes = await bandBoxes(page);
  const hits = await centreHits(page);
  expect(boxes.map(b => b.kind), `${corner}: BRIDGE was found`).toContain('launcher');
  expect(boxes.filter(b => b.kind !== 'launcher').length, `${corner}: band controls were found`).toBeGreaterThan(0);
  expect(boxes.filter(b => b.width <= 0 || b.height <= 0).map(b => b.name), `${corner}: every control has a size`).toEqual([]);
  expect(hits.map(h => h.name), `${corner}: the hit test reads the controls bandBoxes lists`).toEqual(boxes.map(b => b.name));
  const controls = boxes.map((box, i): ControlMeasure => {
    const { name, kind, ...rect } = box;
    const hit = hits[i];
    return {
      name, kind, rect,
      camera: overlap(rect, camera),
      screen: overlap(rect, screen),
      centre: { x: hit.x, y: hit.y },
      centreHit: { onControl: hit.onControl, what: hit.what, indicator: hit.indicator },
    };
  });
  return {
    corner, camera, screen, controls,
    centresOnAnIndicator: controls.filter(c => c.centreHit.indicator !== null).map(c => c.name),
  };
}

const spot = (r: Rect): string => `${r.left.toFixed(0)},${r.top.toFixed(0)}-${r.right.toFixed(0)},${r.bottom.toFixed(0)}`;

function summarise(m: CornerMeasure): string {
  const controls = m.controls.map(c => {
    const hit = c.centreHit.onControl ? 'centre on it' : `centre hit: ${c.centreHit.indicator ?? c.centreHit.what}`;
    return `${c.name} ${spot(c.rect)} camera ${c.camera.area.toFixed(0)} px2, screen ${c.screen.area.toFixed(0)} px2, ${hit}`;
  });
  return [
    `camera ${spot(m.camera)}`, `screen ${spot(m.screen)}`, ...controls,
    `centres on an indicator: ${m.centresOnAnIndicator.join(', ') || 'none'}`,
  ].join('; ');
}

test('F32 measure: a live camera indicator in each top corner, against BRIDGE and the band (report-only)', async ({ page }, testInfo) => {
  const viewport = page.viewportSize();
  const corners: CornerMeasure[] = [];
  try {
    await openApp(page);
    for (const corner of CORNERS) {
      await seedCornerAndReload(page, corner);
      await goLive(page, 'camera');
      await expect(cameraIndicator(page), 'the camera indicator renders: a second store instance would leave it hidden').toBeVisible();
      await expect(cameraIndicator(page), `the camera indicator is in the ${corner} corner`).toHaveAttribute('data-corner', corner);
      await goLive(page, 'screen');
      await expect(screenIndicator(page), 'the screen indicator renders: a second store instance would leave it hidden').toBeVisible();
      await expect(hearingBlock(page), 'no hearing block renders: only the two indicators are measured').toHaveCount(0);
      await settle(page);
      const measure = await measureCorner(page, corner);
      corners.push(measure);
      await reportOnly(testInfo, `f32 ${corner}`, summarise(measure));
    }
  } finally {
    await attachJson(testInfo, 'f32-measure', { project: testInfo.project.name, viewport, corners });
  }
});

/* L1 to L3 (M5a): the room, its stored size and Ship's Records, as the browser lays them out. Each test asserts its premises
 * before it acts, and attaches every measurement beside the test's output, passing or failing. */

const LEGACY_SIZE_KEY = 'hxi_profile_panel_size';
const VERSIONED_SIZE_KEY = 'probos.room.size.v1';
// The band folds its places into Navigate below this width (SHIP_NAV_WIDE_MIN in ShipNav.tsx).
const NARROW_BELOW = 900;
// What the room keeps clear below the band and BRIDGE (S3c-D5).
const CLEARANCE_GAP = 8;
// A measured rect against a computed one: layout rounds to 1/64 px.
const TOLERANCE = 1;

interface Size {
  width: number;
  height: number;
}

type Hit = Pick<CentreHit, 'name' | 'x' | 'y' | 'onControl' | 'what'>;

// The window of each desktop project that checks Ship's Records' rect against recordsRect's own numbers.
const RECORDS_AT: Record<string, Size> = {
  w1440: { width: 1440, height: 1000 },
  w1920: { width: 1920, height: 1080 },
};

const room = (page: Page): Locator => page.getByRole('region', { name: 'Alpha', exact: true });
const composer = (page: Page): Locator => page.locator('input[placeholder="Message..."]');
const commandBar = (page: Page): Locator => page.locator('input[placeholder="Ask ProbOS..."]');
const nav = (page: Page): Locator => page.locator('nav[aria-label="Ship navigation"]');
const launcher = (page: Page): Locator => page.locator('#bridge-launcher');
const bridgePanel = (page: Page): Locator => page.locator('#bridge-panel');
const navigateToggle = (page: Page): Locator => nav(page).getByRole('button', { name: 'Navigate', exact: true });
const records = (page: Page): Locator => page.locator('[data-testid="knowledge-browser-panel"]');
const recordsClose = (page: Page): Locator => page.locator('[data-testid="knowledge-close"]');
const resizeHandle = (page: Page): Locator => page.getByLabel('Resize panel', { exact: true });
const isWide = (page: Page): boolean => (page.viewportSize()?.width ?? 0) >= NARROW_BELOW;
const focusIn = (container: Locator): Promise<boolean> => container.evaluate(el => el.contains(document.activeElement));
const windowSize = (page: Page): Promise<Size> => page.evaluate(
  () => ({ width: window.innerWidth, height: window.innerHeight }),
);
const stored = (page: Page, key: string): Promise<string | null> => page.evaluate(k => localStorage.getItem(k), key);
const storedSizes = async (page: Page): Promise<{ versioned: string | null; legacy: string | null }> => ({
  versioned: await stored(page, VERSIONED_SIZE_KEY),
  legacy: await stored(page, LEGACY_SIZE_KEY),
});

const edges = (r: Rect): string => `(${+r.left.toFixed(2)}, ${+r.top.toFixed(2)}) to (${+r.right.toFixed(2)}, ${+r.bottom.toFixed(2)})`;

// Touching edges overlap nothing.
const spansOverlap = (a: Rect, b: Rect): boolean => a.left < b.right && b.left < a.right;

// The quarters' place is the store's `profilePanelPos` (default {100, 100}), which the title-bar drag writes.
const placeQuarters = (page: Page, x: number, y: number): Promise<void> => page.evaluate(
  ([left, top]) => (window as unknown as {
    __store: { getState: () => { setProfilePanelPos: (pos: { x: number; y: number }) => void } };
  }).__store.getState().setProfilePanelPos({ x: left, y: top }),
  [x, y],
);

function expectNear(actual: number, expected: number, what: string): void {
  expect(
    Math.abs(actual - expected),
    `${what}: ${+actual.toFixed(2)} is not within ${TOLERANCE} px of ${+expected.toFixed(2)}`,
  ).toBeLessThanOrEqual(TOLERANCE);
}

function expectInsideWindow(rect: Rect, size: Size, what: string): void {
  expect(rect.left, `${what} is inside the window (left)`).toBeGreaterThanOrEqual(0);
  expect(rect.top, `${what} is inside the window (top)`).toBeGreaterThanOrEqual(0);
  expect(rect.right, `${what} is inside the window (right, window ${size.width} px wide)`).toBeLessThanOrEqual(size.width);
  expect(rect.bottom, `${what} is inside the window (bottom, window ${size.height} px high)`).toBeLessThanOrEqual(size.height);
}

// What `document.elementFromPoint` returns at the centre of each element the locator matches: the element or one of its
// descendants passes.
const hitsAtCentres = (locator: Locator): Promise<Hit[]> => locator.evaluateAll(controls => controls.map(control => {
  const r = control.getBoundingClientRect();
  const x = r.left + r.width / 2;
  const y = r.top + r.height / 2;
  const hit = document.elementFromPoint(x, y);
  const onControl = hit !== null && control.contains(hit);
  const what = onControl ? null
    : hit === null ? 'none (the centre is outside the window)'
      : hit.closest('[data-testid]')?.getAttribute('data-testid') ?? hit.tagName.toLowerCase();
  return { name: (control.textContent ?? '').trim() || control.getAttribute('aria-label') || control.id, x, y, onControl, what };
}));

const coveredBy = (hits: Hit[]): string[] => hits.filter(h => !h.onControl)
  .map(h => `${h.name} (centre ${h.x.toFixed(0)},${h.y.toFixed(0)}) is under ${h.what}`);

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

// Activates Knowledge's band item by keyboard (3a's openFromBand): focus the item, press Enter. Below 900 px the item sits in
// the Navigate list, which is opened by keyboard first. Asserts its premises: Records was closed, the item is there, Records is
// open, and focus is inside it.
async function openKnowledgeFromBand(page: Page): Promise<void> {
  await expect(records(page), "Ship's Records is closed before its band item is activated").toHaveCount(0);
  if (!isWide(page)) await openNavigate(page, true);
  const item = page.locator('#hxi-nav-knowledge');
  await expect(item, 'the Knowledge band item is there').toBeVisible();
  await item.focus();
  await expect(item).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(records(page), "Ship's Records is open").toBeVisible();
  await expect.poll(() => focusIn(records(page)), { message: "focus is inside Ship's Records" }).toBe(true);
}

test('an oversized stored room starts below the band and BRIDGE, and every band control and Navigate item is hit-testable', async ({ page, context }, testInfo) => {
  const seeded = JSON.stringify({ w: 2400, h: 1600 });
  // Seeded only while no size is stored, so that the second step can store another before its reload.
  await context.addInitScript(([key, value]) => {
    if (localStorage.getItem(key) === null) localStorage.setItem(key, value);
  }, [LEGACY_SIZE_KEY, seeded]);
  const report: Record<string, unknown> = { project: testInfo.project.name, seeded };
  try {
    await openApp(page);
    const size = await windowSize(page);
    report.window = size;
    expect(await stored(page, LEGACY_SIZE_KEY), 'the oversized size was stored before the app loaded').toBe(seeded);
    await openAlphaByPalette(page);
    await settle(page);

    const navRect = await rectOf(nav(page));
    const launcherRect = await rectOf(launcher(page));
    const roomRect = await rectOf(room(page));
    const expectedTop = Math.max(navRect.bottom, launcherRect.bottom) + CLEARANCE_GAP;
    Object.assign(report, { nav: navRect, launcher: launcherRect, room: roomRect, expectedTop });
    await reportOnly(testInfo, 'l1 geometry',
      `band ${edges(navRect)}; BRIDGE ${edges(launcherRect)}; room ${edges(roomRect)}; the room should start at ${+expectedTop.toFixed(2)}`);

    // Premise: the room is as wide as the window, so it overlaps the band and BRIDGE. The two end at the same y, so this top
    // cannot show which of them cleared it; the second step below, a room that overlaps only the band, shows the band's own.
    expectNear(roomRect.left, 0, 'the room starts at the left edge');
    expectNear(roomRect.width, size.width, 'the room is as wide as the window');

    expectNear(roomRect.top, expectedTop, `the room starts ${CLEARANCE_GAP} px below the lower of the band and BRIDGE`);
    expect(roomRect.bottom, 'the room ends inside the window').toBeLessThanOrEqual(size.height);

    const bandHits = await centreHits(page);
    report.bandHits = bandHits;
    expect(bandHits.some(h => h.name.startsWith('BRIDGE')), 'BRIDGE was hit-tested').toBe(true);
    expect(bandHits.length, 'the band controls and BRIDGE were hit-tested').toBeGreaterThanOrEqual(isWide(page) ? 6 : 3);
    expect(coveredBy(bandHits), 'every band control and BRIDGE passes a centre hit test over the room').toEqual([]);

    if (!isWide(page)) {
      const list = await openNavigate(page);
      await expect(room(page), 'the room is still open under the Navigate list').toBeVisible();
      const roomUnderList = await rectOf(room(page));
      const itemHits = await hitsAtCentres(list.locator('button'));
      Object.assign(report, { navigateItems: itemHits, roomUnderList });
      expect(itemHits.length, 'the Navigate list holds the places the band folded in').toBeGreaterThanOrEqual(4);
      expect(
        itemHits.filter(h => h.x < roomUnderList.left || h.x > roomUnderList.right || h.y < roomUnderList.top || h.y > roomUnderList.bottom)
          .map(h => h.name),
        'every list item lies over the room, so only the nav\'s stacking order keeps it hit-testable',
      ).toEqual([]);
      expect(coveredBy(itemHits), 'every Navigate list item passes a centre hit test over the room').toEqual([]);
      await navigateToggle(page).click();
      await expect(navigateToggle(page)).toHaveAttribute('aria-expanded', 'false');
    }

    // Report only (F118): the Bridge covers the band below about 600 px; nothing here asserts what it covers.
    await launcher(page).click();
    await expect(launcher(page), 'the Bridge opened').toHaveAttribute('aria-expanded', 'true');
    await expect(bridgePanel(page), 'the Bridge opened').not.toHaveAttribute('inert');
    // The panel slides in from the right: it is measured once it rests at the window's right edge.
    await expect.poll(async () => (await rectOf(bridgePanel(page))).right, {
      message: 'the Bridge came to rest at the right edge of the window',
    }).toBeLessThanOrEqual(size.width + TOLERANCE);
    await settle(page);
    report.roomOpenWithBridge = (await room(page).count()) > 0;
    const bridgeRect = await rectOf(bridgePanel(page));
    const bridgeHits = await centreHits(page);
    report.bridgeOpen = { bridge: bridgeRect, bandHits: bridgeHits };
    const bandCovered = coveredBy(bridgeHits.filter(h => !h.name.startsWith('BRIDGE')));
    const launcherCovered = coveredBy(bridgeHits.filter(h => h.name.startsWith('BRIDGE')));
    await reportOnly(testInfo, 'f118 bridge open',
      `Bridge ${edges(bridgeRect)}; band controls covered: ${bandCovered.join(', ') || 'none'}; `
      + `BRIDGE launcher: ${launcherCovered.join(', ') || 'passes the hit test'}`);

    // Second step: a saved full-height room that overlaps the band but not BRIDGE. The full-width room above spans both and
    // they end at the same y, so only this room shows the band's own clearance.
    const slim = JSON.stringify({ w: 300, h: 1600 });
    await page.evaluate(([legacyKey, versionedKey, value]) => {
      localStorage.setItem(legacyKey, value);
      localStorage.removeItem(versionedKey);
    }, [LEGACY_SIZE_KEY, VERSIONED_SIZE_KEY, slim]);
    // The first step can leave the Bridge open or the quarters closed, and the address names the quarters only while they are
    // open: the reload is at the plain address, so the load starts clean and the quarters are opened from the palette.
    await page.evaluate(() => history.replaceState(history.state, '', `${location.pathname}${location.search}#desktop`));
    await page.reload();
    await waitForApp(page);
    await expect(launcher(page), 'the Bridge is closed after the reload').toHaveAttribute('aria-expanded', 'false');
    await openAlphaByPalette(page);
    await placeQuarters(page, 0, 0);
    await settle(page);

    const bandNow = await rectOf(nav(page));
    const launcherNow = await rectOf(launcher(page));
    const slimRect = await rectOf(room(page));
    const slimTop = bandNow.bottom + CLEARANCE_GAP;
    Object.assign(report, { slim, bandOnlyRoom: { nav: bandNow, launcher: launcherNow, room: slimRect, expectedTop: slimTop } });
    await reportOnly(testInfo, 'l1 band-only room',
      `band ${edges(bandNow)}; BRIDGE ${edges(launcherNow)}; room ${edges(slimRect)}; the room should start at ${+slimTop.toFixed(2)}`);

    // Premises: the saved size took effect, the room is at the left edge and full height, and its span overlaps the band's
    // and not BRIDGE's.
    expectNear(slimRect.width, Math.min(300, size.width), 'the room is as wide as the saved 300 px');
    expectNear(slimRect.left, 0, 'the room is at the left edge');
    expectNear(slimRect.bottom, size.height, 'the room is full height: it ends at the bottom of the window');
    expect(spansOverlap(slimRect, bandNow), "the room's span overlaps the band's").toBe(true);
    expect(spansOverlap(slimRect, launcherNow), "the room's span does not overlap BRIDGE's").toBe(false);

    expectNear(slimRect.top, slimTop, `the room starts ${CLEARANCE_GAP} px below the band`);
    const slimHits = await centreHits(page);
    report.bandOnlyRoomHits = slimHits;
    expect(slimHits.length, 'the band controls and BRIDGE were hit-tested beside the room').toBeGreaterThanOrEqual(isWide(page) ? 6 : 3);
    expect(coveredBy(slimHits), 'every band control and BRIDGE passes a centre hit test beside the room').toEqual([]);
  } finally {
    await attachJson(testInfo, 'l1-measure', report);
  }
});

test('a legacy room size migrates, survives reloads, and the legacy key keeps the latest size', async ({ page }, testInfo) => {
  const legacy = JSON.stringify({ w: 700, h: 500 });
  const report: Record<string, unknown> = { project: testInfo.project.name, legacy };
  const steps: unknown[] = [];
  report.steps = steps;
  try {
    await openApp(page);
    const size = await windowSize(page);
    report.window = size;
    await page.evaluate(([legacyKey, versionedKey, value]) => {
      localStorage.setItem(legacyKey, value);
      localStorage.removeItem(versionedKey);
    }, [LEGACY_SIZE_KEY, VERSIONED_SIZE_KEY, legacy]);
    expect(await storedSizes(page), 'before the first reload only the legacy key holds a size').toEqual({ versioned: null, legacy });

    const checkLoad = async (load: string): Promise<void> => {
      const rect = await rectOf(room(page));
      steps.push({ load, url: page.url(), room: rect, keys: await storedSizes(page) });
      expect(rect.width, `${load}: the room is min(700, innerWidth) wide`).toBe(Math.min(700, size.width));
      expect(rect.height, `${load}: the room is min(500, innerHeight) high`).toBe(Math.min(500, size.height));
      await expect.poll(() => storedSizes(page), {
        message: `${load}: the versioned key holds the legacy size and the legacy key is unchanged`,
      }).toEqual({ versioned: legacy, legacy });
    };

    // The first load has no room open, so Alpha is opened from the palette.
    await page.reload();
    await waitForApp(page);
    await openAlphaByPalette(page);
    await settle(page);
    await checkLoad('the first load after the legacy size was set');

    // The address now names Alpha's room (navigation/roomUrl.ts), so the next load opens it again on its own.
    expect(page.url(), "the address names Alpha's room").toContain('agent=alpha');
    await page.reload();
    await waitForApp(page);
    await expect(room(page), 'the second load reopens the room the address names').toBeVisible();
    await settle(page);
    await checkLoad('the second load');

    // Premises of the drag: both keys held the migrated value, and the handle's centre reaches the handle.
    expect(await storedSizes(page), 'both keys held the migrated value before the drag').toEqual({ versioned: legacy, legacy });
    const handle = resizeHandle(page);
    await expect(handle, 'the room has one resize handle').toHaveCount(1);
    expect(coveredBy(await hitsAtCentres(handle)), 'the resize handle passes a centre hit test').toEqual([]);
    const handleBox = await handle.boundingBox();
    if (handleBox === null) throw new Error('the resize handle has no box');
    const startX = handleBox.x + handleBox.width / 2;
    const startY = handleBox.y + handleBox.height / 2;
    await page.mouse.move(startX, startY);
    await page.mouse.down();
    await page.mouse.move(startX - 40, startY - 40, { steps: 8 });
    await page.mouse.up();

    await expect.poll(async () => (await storedSizes(page)).versioned, { message: 'the drag changed the stored size' }).not.toBe(legacy);
    await settle(page);
    const after = await storedSizes(page);
    const roomAfter = await rectOf(room(page));
    steps.push({ load: 'after the drag', room: roomAfter, keys: after });
    expect(after.versioned, 'the versioned key holds a size after the drag').not.toBeNull();
    expect(after.legacy, 'the legacy key holds what the versioned key holds').toBe(after.versioned);
    expect(after.versioned, 'the stored size is {"w":..,"h":..}').toMatch(/^\{"w":\d+(?:\.\d+)?,"h":\d+(?:\.\d+)?\}$/);
    const value: { w: number; h: number } = JSON.parse(after.versioned ?? 'null');
    expect(value.w, 'dragging up and left made the stored width smaller').toBeLessThan(700);
    expect(value.h, 'dragging up and left made the stored height smaller').toBeLessThan(500);
    expect(roomAfter.width, 'the stored width is the width the room now has').toBe(Math.min(value.w, size.width));
    expect(roomAfter.height, 'the stored height is the height the room now has').toBe(Math.min(value.h, size.height));
  } finally {
    await attachJson(testInfo, 'l2-measure', report);
  }
});

test("Ship's Records' Close is on screen at every width", async ({ page }, testInfo) => {
  const report: Record<string, unknown> = { project: testInfo.project.name };
  try {
    await openApp(page);
    const size = await windowSize(page);
    await openKnowledgeFromBand(page);
    await settle(page);
    const panel = await rectOf(records(page));
    const close = await rectOf(recordsClose(page));
    const closeHits = await hitsAtCentres(recordsClose(page));
    Object.assign(report, { window: size, panel, close, closeHits });
    await reportOnly(testInfo, 'records rect',
      `window ${size.width}x${size.height}; panel ${edges(panel)} (${+panel.width.toFixed(2)}x${+panel.height.toFixed(2)}); Close ${edges(close)}`);

    expect(panel.width, "Ship's Records has a width").toBeGreaterThan(0);
    expect(close.width, 'Close has a width').toBeGreaterThan(0);
    expectInsideWindow(panel, size, "Ship's Records");
    expectInsideWindow(close, size, 'Close');
    expect(closeHits.length, 'one Close button was hit-tested').toBe(1);
    expect(coveredBy(closeHits), 'Close passes a centre hit test').toEqual([]);
    // The records' rect is (90, 90, 800, 640) at both desktop sizes (recordsRect), so one table gives each project's window and the same four lines check it.
    const at = RECORDS_AT[testInfo.project.name];
    if (at !== undefined) {
      expect(size, `the ${testInfo.project.name} project is ${at.width}x${at.height}`).toEqual(at);
      expectNear(panel.left, 90, `Ship's Records' left at ${at.width}`);
      expectNear(panel.top, 90, `Ship's Records' top at ${at.width}`);
      expectNear(panel.width, 800, `Ship's Records' width at ${at.width}`);
      expectNear(panel.height, 640, `Ship's Records' height at ${at.width}`);
    }
  } finally {
    await attachJson(testInfo, 'l3-measure', report);
  }
});

/* L4 to L6 (M5b-1 and M5b-2): the hearing block and the camera and screen indicators, as the browser lays them out against the
 * Bridge, the room, the band and the Navigate list. */

// How far the hearing block sits from the window's edges in its corner while no camera or screen indicator is live
// (CORNER_STYLES in HearingStatus.tsx).
const CORNER_OFFSET = 8;
// The Bridge is this wide, or as wide as the window if that is less (BridgePanel.tsx).
const BRIDGE_WIDTH = 380;
// Where the Navigate list opens below the nav when nothing is cleared (LIST_GAP in ShipNav.tsx).
const LIST_GAP = 4;
// What L5's two short windows leave below the cleared line (the block's bottom + CLEARANCE_GAP). A shift that would leave less than
// 120 px (MIN_CLEARED_HEIGHT in indicatorInset.ts) is refused: the first window is under that floor, the second over it.
const ROOM_UNDER_FLOOR = 100;
const ROOM_OVER_FLOOR = 130;

const bridgeScroll = (page: Page): Locator => page.locator('[data-testid="bridge-scroll"]');
const bridgeFooter = (page: Page): Locator => page.locator('[data-testid="bridge-footer"]');

// The address names the quarters while they are open, and a reload reopens them: the next load starts at the plain address.
const resetAddress = (page: Page): Promise<void> => page.evaluate(
  () => history.replaceState(history.state, '', `${location.pathname}${location.search}#desktop`),
);

// Gives the window `size`, waits until the page reports it and has drawn two frames, so the app's `resize` handlers have run.
async function resizeWindow(page: Page, size: Size): Promise<void> {
  await page.setViewportSize(size);
  await expect.poll(() => windowSize(page), { message: `the window is ${size.width}x${size.height}` }).toEqual(size);
  await settle(page);
}

// Waits until the element's rect is the same on two reads, two animation frames apart, and returns it.
async function restingRect(page: Page, locator: Locator, what: string): Promise<Rect> {
  let previous = await rectOf(locator);
  await expect.poll(async () => {
    await settle(page);
    const next = await rectOf(locator);
    const rests = next.left === previous.left && next.top === previous.top && next.right === previous.right && next.bottom === previous.bottom;
    previous = next;
    return rests;
  }, { message: `${what} came to rest` }).toBe(true);
  return previous;
}

// The list's box width, its client width and what lies between them less its borders: the thickness of a vertical scrollbar,
// which can widen an `overflow-y: auto` box.
const boxWidths = (list: Locator): Promise<{ box: number; client: number; scrollbar: number }> => list.evaluate(el => {
  const style = getComputedStyle(el);
  const box = el.getBoundingClientRect().width;
  const borders = parseFloat(style.borderLeftWidth) + parseFloat(style.borderRightWidth);
  return { box, client: el.clientWidth, scrollbar: Math.round(box - el.clientWidth - borders) };
});

// Asserts the premises of a hearing block in `corner` (it renders, lists the whole fixture, has a size and sits in that corner)
// and returns its rect.
async function hearingBlockIn(page: Page, corner: AnyCorner): Promise<Rect> {
  await expect(hearingBlock(page), 'the hearing block renders').toBeVisible();
  await expect(hearingBlock(page), `the hearing block is in the ${corner} corner: the camera store read the seeded key`)
    .toHaveAttribute('data-corner', corner);
  for (const callsign of hearingCallsigns) {
    await expect(hearingBlock(page).getByText(callsign, { exact: true }), `the hearing block lists ${callsign}`).toBeVisible();
  }
  await settle(page);
  const block = await rectOf(hearingBlock(page));
  const size = await windowSize(page);
  expect(block.width, 'the hearing block has a width').toBeGreaterThan(0);
  expect(block.height, 'the hearing block has a height').toBeGreaterThan(0);
  const atLeft = corner === 'tl' || corner === 'bl';
  expectNear(atLeft ? block.left : size.width - block.right, CORNER_OFFSET,
    `${corner}: the block is ${CORNER_OFFSET} px from the window's ${atLeft ? 'left' : 'right'} edge`);
  // A top corner also carries the stack offset below the band, so only a bottom corner's vertical edge is exact.
  if (corner === 'bl' || corner === 'br') {
    expectNear(size.height - block.bottom, CORNER_OFFSET, `${corner}: the block is ${CORNER_OFFSET} px above the window's bottom edge`);
  } else {
    expect(block.top, `${corner}: the block is in the top half of the window`).toBeLessThan(size.height / 2);
  }
  return block;
}

test("a bottom-corner hearing block covers neither the Bridge's last row nor the composer", async ({ page, context }, testInfo) => {
  const seeded = JSON.stringify({ w: 2400, h: 1600 });
  // Seeded only while no size is stored, as in L1: a size the app stores itself is not overwritten at a reload.
  await context.addInitScript(([key, value]) => {
    if (localStorage.getItem(key) === null) localStorage.setItem(key, value);
  }, [LEGACY_SIZE_KEY, seeded]);
  hearingNow = hearingCrew;
  const report: Record<string, unknown> = { project: testInfo.project.name, seeded };
  const corners: Record<string, unknown>[] = [];
  report.corners = corners;
  const overlapsBridge: AnyCorner[] = [];
  try {
    await openApp(page);
    const size = await windowSize(page);
    const bridgeWidth = Math.min(BRIDGE_WIDTH, size.width);
    report.window = size;
    expect(await stored(page, LEGACY_SIZE_KEY), 'the oversized size was stored before the app loaded').toBe(seeded);

    for (const corner of BOTTOM_CORNERS) {
      const entry: Record<string, unknown> = { corner };
      corners.push(entry);
      await resetAddress(page);
      await seedCornerAndReload(page, corner);
      await expect(room(page), 'the quarters are closed after the reload').toHaveCount(0);
      await expect(launcher(page), 'the Bridge is closed after the reload').toHaveAttribute('aria-expanded', 'false');
      await hearingBlockIn(page, corner);

      // (a) The Bridge: where the block overlaps its scroll area horizontally, that area ends at or above the block's top.
      await launcher(page).click();
      await expect(launcher(page), 'the Bridge opened').toHaveAttribute('aria-expanded', 'true');
      await expect(bridgePanel(page), 'the Bridge opened').not.toHaveAttribute('inert');
      // The panel slides in from the right: it is measured once it rests at the window's right edge.
      await expect.poll(async () => (await rectOf(bridgePanel(page))).right, {
        message: 'the Bridge came to rest at the right edge of the window',
      }).toBeLessThanOrEqual(size.width + TOLERANCE);
      await settle(page);
      const blockOverBridge = await rectOf(hearingBlock(page));
      const panel = await rectOf(bridgePanel(page));
      const scroll = await rectOf(bridgeScroll(page));
      // The Bridge's clearance is `paddingBottom` on the panel root (M4a repair, A2: round 1 had a `marginBottom` on the scroll
      // area), so it is read in both places.
      const margin = await bridgeScroll(page).evaluate(el => parseFloat(getComputedStyle(el).marginBottom));
      const padding = await bridgePanel(page).evaluate(el => parseFloat(getComputedStyle(el).paddingBottom));
      const clearance = margin + padding;
      // Without that clearance the scroll area would end at the top of the SHUTDOWN footer below it.
      const naturalBottom = scroll.bottom + clearance;
      const overlaps = spansOverlap(blockOverBridge, scroll);
      // Premises: the footer and its SHUTDOWN button are there and visible.
      const footer = bridgeFooter(page);
      const shutdown = footer.getByRole('button', { name: 'SHUTDOWN', exact: true });
      await expect(footer, 'the Bridge has one SHUTDOWN footer').toHaveCount(1);
      await expect(shutdown, 'the footer holds one SHUTDOWN button').toHaveCount(1);
      await expect(shutdown, 'the SHUTDOWN button is visible').toBeVisible();
      const footerRect = await rectOf(footer);
      const shutdownRect = await rectOf(shutdown);
      const shutdownHits = await hitsAtCentres(shutdown);
      const shutdownUnder = overlap(shutdownRect, blockOverBridge).area;
      // Report only: where the scroll area should end when the footer ends 8 px above the block.
      const expectedScrollBottom = blockOverBridge.top - CLEARANCE_GAP - footerRect.height;
      entry.bridge = {
        block: blockOverBridge, panel, scroll, margin, padding, clearance, naturalBottom, overlapsBlock: overlaps,
        footer: footerRect, expectedScrollBottom, scrollBottomLessExpected: scroll.bottom - expectedScrollBottom,
        shutdown: { rect: shutdownRect, hits: shutdownHits, areaUnderBlock: shutdownUnder },
      };
      await reportOnly(testInfo, `l4 bridge ${corner}`, overlaps
        ? `block ${edges(blockOverBridge)}; Bridge scroll ${edges(scroll)}; they overlap horizontally; the scroll's bottom is `
          + `${+scroll.bottom.toFixed(2)} (its clearance ${+clearance.toFixed(2)}: ${+margin.toFixed(2)} margin, ${+padding.toFixed(2)} padding, `
          + `so ${+naturalBottom.toFixed(2)} without it), the block's top ${+blockOverBridge.top.toFixed(2)}`
        : `no overlap at this corner and width: block ${edges(blockOverBridge)}; Bridge scroll ${edges(scroll)}`);
      await reportOnly(testInfo, `l4 footer ${corner}`,
        `footer ${edges(footerRect)} (${+footerRect.height.toFixed(2)} px high), its bottom ${+footerRect.bottom.toFixed(2)} against the block's top `
        + `${+blockOverBridge.top.toFixed(2)}; scroll bottom ${+scroll.bottom.toFixed(2)} against block.top - ${CLEARANCE_GAP} - footer height = `
        + `${+expectedScrollBottom.toFixed(2)}; they overlap horizontally: ${overlaps}`);
      await reportOnly(testInfo, `l4 shutdown ${corner}`,
        `SHUTDOWN ${edges(shutdownRect)}: ${shutdownUnder.toFixed(0)} px2 under the block; `
        + `centre ${coveredBy(shutdownHits).join(', ') || 'passes the hit test'}`);
      // Premises: the Bridge rests at its own width against the right edge, and its scroll area has a size.
      expectNear(panel.right, size.width, 'the Bridge is at the right edge of the window');
      expectNear(panel.left, size.width - bridgeWidth, `the Bridge is ${bridgeWidth} px wide`);
      expect(scroll.height, 'the Bridge has a scroll area').toBeGreaterThan(0);
      expect(footerRect.height, 'the Bridge has a SHUTDOWN footer with a size').toBeGreaterThan(0);
      expect(shutdownHits.length, 'one SHUTDOWN button was hit-tested').toBe(1);
      if (overlaps) {
        overlapsBridge.push(corner);
        expect(naturalBottom,
          `${corner}: without its clearance the scroll area would end at ${+naturalBottom.toFixed(2)}, below the block's top`)
          .toBeGreaterThan(blockOverBridge.top);
        expect(scroll.bottom, `${corner}: the Bridge's scroll area ends at or above the block's top (${+blockOverBridge.top.toFixed(2)})`)
          .toBeLessThanOrEqual(blockOverBridge.top + TOLERANCE);
        expect(footerRect.bottom,
          `${corner}: the SHUTDOWN footer ends at or above the block's top (${+blockOverBridge.top.toFixed(2)}), not at ${+footerRect.bottom.toFixed(2)}`)
          .toBeLessThanOrEqual(blockOverBridge.top + TOLERANCE);
        expect(coveredBy(shutdownHits), `${corner}: the SHUTDOWN button passes a centre hit test`).toEqual([]);
      }
      await page.getByRole('button', { name: 'Close Bridge', exact: true }).click();
      await expect(launcher(page), 'the Bridge closed').toHaveAttribute('aria-expanded', 'false');

      // (b) The room, with the oversized size stored: the composer and Resize panel lie above the block.
      await openAlphaByPalette(page);
      await expect(resizeHandle(page), 'the room has one resize handle').toHaveCount(1);
      await settle(page);
      const blockOverRoom = await rectOf(hearingBlock(page));
      const roomRect = await rectOf(room(page));
      const composerRect = await rectOf(composer(page));
      const handleRect = await rectOf(resizeHandle(page));
      const composerHits = await hitsAtCentres(composer(page));
      const handleHits = await hitsAtCentres(resizeHandle(page));
      entry.room = { block: blockOverRoom, room: roomRect, composer: composerRect, handle: handleRect, composerHits, handleHits };
      await reportOnly(testInfo, `l4 room ${corner}`,
        `block ${edges(blockOverRoom)}; room ${edges(roomRect)}; composer ${edges(composerRect)}; Resize panel ${edges(handleRect)}; `
        + `composer centre: ${coveredBy(composerHits).join(', ') || 'passes the hit test'}; `
        + `Resize panel centre: ${coveredBy(handleHits).join(', ') || 'passes the hit test'}`);
      // Premises: the oversized size took effect, so the room is as wide as the window and the block overlaps it horizontally.
      expectNear(roomRect.left, 0, 'the room starts at the left edge');
      expectNear(roomRect.width, size.width, 'the room is as wide as the window');
      expect(spansOverlap(roomRect, blockOverRoom), 'the block overlaps the room horizontally').toBe(true);
      expect(composerRect.bottom, `${corner}: the composer lies above the block's top (${+blockOverRoom.top.toFixed(2)})`)
        .toBeLessThanOrEqual(blockOverRoom.top);
      expect(handleRect.bottom, `${corner}: Resize panel lies above the block's top (${+blockOverRoom.top.toFixed(2)})`)
        .toBeLessThanOrEqual(blockOverRoom.top);
      expect(composerHits.length, 'one composer was hit-tested').toBe(1);
      expect(coveredBy(composerHits), `${corner}: the composer passes a centre hit test`).toEqual([]);
      expect(coveredBy(handleHits), `${corner}: Resize panel passes a centre hit test`).toEqual([]);
    }

    report.overlapsBridge = overlapsBridge;
    await reportOnly(testInfo, 'l4 overlap',
      `${testInfo.project.name} (${size.width} px): the block overlaps the Bridge at ${overlapsBridge.join(' and ') || 'neither corner'} `
      + 'and the room, which is as wide as the window, at bl and br');
    expect(overlapsBridge, `at ${size.width} px at least one bottom corner overlaps the Bridge, so (a) cannot pass vacuously`).not.toEqual([]);
  } finally {
    await attachJson(testInfo, 'l4-measure', report);
  }
});

test('a top-left hearing block does not cover the open Navigate list', async ({ page }, testInfo) => {
  test.skip(isWide(page), `the band shows its places in a row from ${NARROW_BELOW} px, so there is no Navigate list to cover`);
  hearingNow = hearingCrew;
  const report: Record<string, unknown> = { project: testInfo.project.name };
  try {
    await openApp(page);
    const size = await windowSize(page);
    report.window = size;
    await seedCornerAndReload(page, 'tl');
    // The block's bottom with the list closed: the line the list must clear, and what the two short windows below are measured from.
    const closedBlock = await hearingBlockIn(page, 'tl');
    const blockBottom = closedBlock.bottom;

    // Phase 1 (M4a repair, A3). In a window so short that less than the floor would remain below the cleared line, the shift is
    // refused and the list hangs from the band. Then, with the list still open, the window gets its own height back: the list
    // clears the block only if a height-only resize re-runs its clearance. The assertions below then run on that same open list.
    const refusedWindow: Size = { width: size.width, height: Math.ceil(blockBottom + CLEARANCE_GAP + ROOM_UNDER_FLOOR) };
    await resizeWindow(page, refusedWindow);
    const list = await openNavigate(page);
    const refusedList = await restingRect(page, list, 'the list in the short window');
    const refusedNav = await rectOf(nav(page));
    const refusedBlock = await rectOf(hearingBlock(page));
    report.refusal = { window: refusedWindow, blockBottom, nav: refusedNav, block: refusedBlock, list: refusedList };
    await reportOnly(testInfo, 'l5 refusal',
      `window ${refusedWindow.width}x${refusedWindow.height} (${CLEARANCE_GAP + ROOM_UNDER_FLOOR} px below the block's bottom ${+blockBottom.toFixed(2)}, `
      + `${ROOM_UNDER_FLOOR} px below the cleared line); band ${edges(refusedNav)}; list ${edges(refusedList)}, `
      + `${refusedList.top < blockBottom ? 'hanging from the band: the shift was refused' : 'below the block: the shift was applied'}`);
    expectNear(refusedBlock.bottom, blockBottom, 'the block is where it was before the window got short');
    expect(refusedList.top,
      `the shift was refused, so the list hangs from the band and starts above the block's bottom (${+blockBottom.toFixed(2)}), not at ${+refusedList.top.toFixed(2)}`)
      .toBeLessThan(blockBottom);
    expect(refusedList.bottom, `the list's bottom is inside the short window (${refusedWindow.height} px high)`)
      .toBeLessThanOrEqual(refusedWindow.height);

    await resizeWindow(page, size);
    const restoredList = await restingRect(page, list, 'the list after the window got its height back');
    report.restored = { window: await windowSize(page), list: restoredList };
    const block = await hearingBlockIn(page, 'tl');
    expectNear(block.bottom, blockBottom, 'the block is where it was before the window changed');
    const navRect = await rectOf(nav(page));
    const listRect = await rectOf(list);
    const itemHits = await hitsAtCentres(list.locator('button'));
    const unshiftedTop = navRect.bottom + LIST_GAP;
    Object.assign(report, { block, nav: navRect, list: listRect, unshiftedTop, itemHits });
    await reportOnly(testInfo, 'l5 geometry',
      `block ${edges(block)}; band ${edges(navRect)}; list ${edges(listRect)}; `
      + `a list that ignored the block would start at ${+unshiftedTop.toFixed(2)}; `
      + `${itemHits.length} items, ${coveredBy(itemHits).join(', ') || 'every centre passes the hit test'}`);

    // Premises: the block's box intersects the list's horizontal span, and a list that ignored the block would overlap it.
    expect(spansOverlap(block, listRect), "the block's box intersects the list's horizontal span").toBe(true);
    expect(
      unshiftedTop < block.bottom && unshiftedTop + listRect.height > block.top,
      `a list that ignored the block (starting at ${+unshiftedTop.toFixed(2)}) would overlap it`,
    ).toBe(true);

    expect(listRect.top, `the list starts ${CLEARANCE_GAP} px (less ${TOLERANCE}) below the block's bottom (${+block.bottom.toFixed(2)})`)
      .toBeGreaterThanOrEqual(block.bottom + CLEARANCE_GAP - TOLERANCE);
    expect(itemHits.length, 'the Navigate list holds the places the band folded in').toBeGreaterThanOrEqual(4);
    expect(coveredBy(itemHits), 'every Navigate list item passes a centre hit test').toEqual([]);

    // Phase 2 (M4a repair, A1): a list taller than the window it is shifted into. Choosing Work puts the main viewer off the
    // canvas, which adds the View tabs to the list. The window then leaves 130 px below the cleared line, over the floor, so the
    // shift is accepted, and the list is taller than that, so it must scroll inside its bound.
    const rowsOnCanvas = itemHits.length;
    await list.getByRole('button', { name: 'Work', exact: true }).click();
    await expect(navigateToggle(page), 'choosing Work closed the list').toHaveAttribute('aria-expanded', 'false');
    // Report only: the list's width with the View tabs in it at the project's own height, where no bound applies, to set against
    // its width in the short window below.
    const unboundList = await openNavigate(page);
    await restingRect(page, unboundList, "the list with the View tabs at the project's own height");
    const unboundWidths = await boxWidths(unboundList);
    const unboundRows = await unboundList.locator('button').count();
    await navigateToggle(page).click();
    await expect(navigateToggle(page), 'the list is closed before the window gets short').toHaveAttribute('aria-expanded', 'false');
    const overflowWindow: Size = { width: size.width, height: Math.ceil(blockBottom + CLEARANCE_GAP + ROOM_OVER_FLOOR) };
    await resizeWindow(page, overflowWindow);
    const tallList = await openNavigate(page);
    const tallRect = await restingRect(page, tallList, 'the overflowing list');
    const tallWidths = await boxWidths(tallList);
    const rows = tallList.locator('button');
    const rowNames = (await rows.allTextContents()).map(name => name.trim());
    const overflow = await tallList.evaluate(el => ({
      scrollHeight: el.scrollHeight, clientHeight: el.clientHeight,
      overflowY: getComputedStyle(el).overflowY, maxHeight: getComputedStyle(el).maxHeight,
    }));
    const lastRow = rows.last();
    await lastRow.scrollIntoViewIfNeeded();
    const lastRect = await rectOf(lastRow);
    const lastHits = await hitsAtCentres(lastRow);
    const scrolledTo = await tallList.evaluate(el => el.scrollTop);
    const widthChange = tallWidths.box - unboundWidths.box;
    report.overflow = {
      window: overflowWindow, blockBottom, list: tallRect, rowNames, ...overflow, scrolledTo, lastRow: lastRect, lastHits,
      listWidth: {
        projectHeight: { window: size.height, rows: unboundRows, ...unboundWidths },
        shortWindow: { window: overflowWindow.height, rows: rowNames.length, ...tallWidths },
        shortLessProjectHeight: widthChange,
      },
    };
    await reportOnly(testInfo, 'l5 list width',
      `the open list's box is ${+unboundWidths.box.toFixed(2)} px wide at the project's height (${size.height} px; ${unboundRows} rows, no bound, `
      + `scrollbar ${unboundWidths.scrollbar} px) and ${+tallWidths.box.toFixed(2)} px wide in the short window (${overflowWindow.height} px; `
      + `${rowNames.length} rows, bounded, scrollbar ${tallWidths.scrollbar} px): `
      + `${Math.abs(widthChange) < 0.01 ? 'the same width' : `${widthChange > 0 ? 'wider' : 'narrower'} by ${+Math.abs(widthChange).toFixed(2)} px`}`);
    await reportOnly(testInfo, 'l5 overflow',
      `window ${overflowWindow.width}x${overflowWindow.height} (${CLEARANCE_GAP + ROOM_OVER_FLOOR} px below the block's bottom `
      + `${+blockBottom.toFixed(2)}, ${ROOM_OVER_FLOOR} px below the cleared line); list ${edges(tallRect)} with ${rowNames.length} rows `
      + `(${rowsOnCanvas} on the canvas), scrollHeight ${overflow.scrollHeight} against clientHeight ${overflow.clientHeight}, `
      + `overflow-y ${overflow.overflowY}, max-height ${overflow.maxHeight}; scrolled to ${scrolledTo}, the last row `
      + `${rowNames[rowNames.length - 1]} ${edges(lastRect)}: ${coveredBy(lastHits).join(', ') || 'its centre passes the hit test'}`);

    // Premises: the View tabs are in the list, and the list's content is taller than the bound it was given.
    expect(rowNames.filter(name => STAGE_LABELS.includes(name)), 'the open list holds the View tabs').toEqual(['CANVAS', 'SYSTEM', 'WORK', 'BILLS']);
    expect(rowNames.length, `the list holds more rows than the ${rowsOnCanvas} it held on the canvas`).toBeGreaterThan(rowsOnCanvas);
    expect(overflow.scrollHeight, `the list's content (${overflow.scrollHeight} px) is taller than its bound (${overflow.clientHeight} px)`)
      .toBeGreaterThan(overflow.clientHeight);

    expect(tallRect.top, `the shift was accepted: the list starts ${CLEARANCE_GAP} px (less ${TOLERANCE}) below the block's bottom (${+blockBottom.toFixed(2)})`)
      .toBeGreaterThanOrEqual(blockBottom + CLEARANCE_GAP - TOLERANCE);
    expect(tallRect.bottom, `the list's bottom is inside the window (${overflowWindow.height} px high)`).toBeLessThanOrEqual(overflowWindow.height);
    expect(lastHits.length, 'one last row was hit-tested').toBe(1);
    expect(lastRect.bottom, `the last row (${edges(lastRect)}) was scrolled into the list's box (${edges(tallRect)})`)
      .toBeLessThanOrEqual(tallRect.bottom);
    expectInsideWindow(lastRect, overflowWindow, "the last row's control");
    expect(coveredBy(lastHits), "the last row's control passes a centre hit test").toEqual([]);
    await resizeWindow(page, size);
  } finally {
    await attachJson(testInfo, 'l5-measure', report);
  }
});

// How far two rects reach into each other along each axis; zero or less where they only touch or do not meet.
const reach = (a: Rect, b: Rect): { x: number; y: number } => ({
  x: Math.min(a.right, b.right) - Math.max(a.left, b.left),
  y: Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top),
});

test('a live camera indicator covers neither BRIDGE nor the band, and the hearing block sits below it', async ({ page }, testInfo) => {
  hearingNow = hearingCrew;
  const report: Record<string, unknown> = { project: testInfo.project.name };
  const corners: Record<string, unknown>[] = [];
  report.corners = corners;
  try {
    await openApp(page);
    const size = await windowSize(page);
    report.window = size;
    for (const corner of CORNERS) {
      const entry: Record<string, unknown> = { corner };
      corners.push(entry);
      await seedCornerAndReload(page, corner);
      await goLive(page, 'camera');
      await goLive(page, 'screen');
      // Premises: both indicators render (a second store instance would leave them hidden), the camera in the corner under test,
      // and the hearing block renders there too, below them.
      await expect(cameraIndicator(page), 'the camera indicator renders: a second store instance would leave it hidden').toBeVisible();
      await expect(cameraIndicator(page), `the camera indicator is in the ${corner} corner`).toHaveAttribute('data-corner', corner);
      await expect(screenIndicator(page), 'the screen indicator renders: a second store instance would leave it hidden').toBeVisible();
      const hearing = await hearingBlockIn(page, corner);
      const measure = await measureCorner(page, corner);
      const { camera, screen } = measure;
      const navRect = await rectOf(nav(page));
      const launcherRect = await rectOf(launcher(page));
      const stack = { camera, screen, hearing };
      const reaches = ([['camera', 'screen'], ['camera', 'hearing'], ['screen', 'hearing']] as const)
        .map(([first, second]) => ({ pair: `${first} and ${second}`, ...reach(stack[first], stack[second]) }));
      const intersecting = reaches.filter(r => r.x > 0 && r.y > 0)
        .map(r => `the ${r.pair} boxes reach ${+r.x.toFixed(2)} px across and ${+r.y.toFixed(2)} px down into each other`);
      const covered = measure.controls.filter(c => !c.centreHit.onControl)
        .map(c => `${c.name} (centre ${c.centre.x.toFixed(0)},${c.centre.y.toFixed(0)}) is under ${c.centreHit.indicator ?? c.centreHit.what}`);
      const navigate = measure.controls.find(c => c.name === 'Navigate') ?? null;
      Object.assign(entry, {
        camera, screen, hearing, nav: navRect, launcher: launcherRect, reaches, controls: measure.controls, navigate,
        tops: { camera: camera.top, screen: screen.top, hearing: hearing.top },
      });
      await reportOnly(testInfo, `l6 ${corner}`,
        `tops ${+camera.top.toFixed(2)}, ${+screen.top.toFixed(2)} and ${+hearing.top.toFixed(2)} (44, 80 and 116 at the base geometry); `
        + `band ${edges(navRect)}; BRIDGE ${edges(launcherRect)}; camera ${edges(camera)}; screen ${edges(screen)}; hearing ${edges(hearing)}; `
        + `${reaches.map(r => `${r.pair}: ${+r.x.toFixed(2)} across, ${+r.y.toFixed(2)} down`).join('; ')}; ${summarise(measure)}`);
      await reportOnly(testInfo, `l6 navigate ${corner}`, navigate === null
        ? `${size.width} px: the band has no Navigate control (it shows its places in a row)`
        : `${size.width} px: Navigate ${spot(navigate.rect)}, centre ${navigate.centreHit.onControl ? 'on it: clear' : `under ${navigate.centreHit.indicator ?? navigate.centreHit.what}`}`);

      // Each indicator is in its corner and the three boxes have a size, or the rest could pass on boxes that are not there.
      const atLeft = corner === 'tl';
      for (const [name, rect] of Object.entries(stack)) {
        expect(rect.width, `${corner}: the ${name} box has a width`).toBeGreaterThan(0);
        expect(rect.height, `${corner}: the ${name} box has a height`).toBeGreaterThan(0);
      }
      expectNear(atLeft ? camera.left : size.width - camera.right, CORNER_OFFSET,
        `${corner}: CAMERA LIVE is ${CORNER_OFFSET} px from the window's ${atLeft ? 'left' : 'right'} edge`);
      expectNear(atLeft ? screen.left : size.width - screen.right, CORNER_OFFSET,
        `${corner}: SCREEN LIVE is ${CORNER_OFFSET} px from the window's ${atLeft ? 'left' : 'right'} edge`);
      expect(measure.controls.length, `${corner}: the band controls and BRIDGE were hit-tested`).toBeGreaterThanOrEqual(isWide(page) ? 6 : 3);

      expect(covered, `${corner}: BRIDGE and every band control pass a centre hit test`).toEqual([]);
      expect(intersecting, `${corner}: no two of the camera, screen and hearing boxes intersect`).toEqual([]);
      expect(camera.top, `${corner}: CAMERA LIVE starts at or below the band's bottom (${+navRect.bottom.toFixed(2)})`)
        .toBeGreaterThanOrEqual(navRect.bottom);
      expect(camera.top, `${corner}: CAMERA LIVE starts at or below BRIDGE's bottom (${+launcherRect.bottom.toFixed(2)})`)
        .toBeGreaterThanOrEqual(launcherRect.bottom);
      expect(hearing.top, `${corner}: the hearing block starts at or below both indicators (${+Math.max(camera.bottom, screen.bottom).toFixed(2)})`)
        .toBeGreaterThanOrEqual(Math.max(camera.bottom, screen.bottom));
    }
  } finally {
    await attachJson(testInfo, 'l6-measure', report);
  }
});
