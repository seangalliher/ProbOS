import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  mkAgent, installIssue1369Isolation,
  type Issue1369IsolationEvidence, type Issue1369IsolationOptions,
} from './_helpers';

/* AD-1308 slice 2c: what only a real browser can show about a click on empty canvas.
 *
 * jsdom has no picking, so fiber's miss rule, the path guard and real pointer devices are proven here, with real input on
 * the real WebGL canvas. S1 (mouse projects): a click on empty canvas closes the open room as its Close does and keeps its
 * unsent text. S2 (mouse projects): a drag, a right click, a right drag and a wheel zoom never close it. S3 (w390-touch): a
 * tap closes it, a touch drag, an out-and-back drag and a pinch do not. S2 and S3 play their gestures through the matrix
 * rows below and assert on what the page itself saw, so "stayed open" cannot come from a gesture that never happened, and
 * each ends with a control that does close the room. Test S4 is the pointer matrix that decided the slice's path guard
 * (S2c-D5) at M1, against the bare wiring of contract section 9.1 (in the working tree for that run, never committed): it
 * plays every row at an empty point, each from a freshly opened room, and records whether the room closed next to what
 * the page saw. It is report-only: it asserts only the WebGL precondition and the isolation evidence.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2b-band.spec.ts): it answers a request
 * from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything
 * else. Each test ends with `escapedHttp`, `escapedSockets` and `browserErrors` empty.
 * Run only with playwright.ad1308s2c.config.ts (port 5205, no proxy).
 *
 * A `beforeAll` warm-up loads the app once, with no backend, and waits for Vite to publish its optimized
 * dependencies: the helper denies a dependency file not yet on disk, which fails a cold tree's first test. */

const generation = '13080000000000000003000000000003';
const alpha = mkAgent('alpha', 'Alpha', 'science');
const beta = mkAgent('beta', 'Beta');
const telemetry: { profile: Record<string, unknown> } = JSON.parse(
  readFileSync(new URL('./fixtures/issue1370-telemetry.json', import.meta.url), 'utf8'),
);
const betaProfile = { ...telemetry.profile, id: beta.id, callsign: 'Beta', displayName: 'Beta' };

const GRID_PX = 24; // the empty-point scan's pitch
const REACH_PX = 24; // a point counts only when it and the points this far to each side are empty canvas too
const FAR_PX = 20; // the far end of an excursion from the empty point (PE, EP and XO go as far as the room is)
const SETTLE_MS = 250; // after a gesture, for a click that follows its release
const BESIDE_PROJECTS = new Set(['w1440', 'w1920']); // the projects where the Bridge stays open beside a room: 800 px and above (host.ts)

interface Point {
  x: number;
  y: number;
}

interface Rect {
  left: number;
  top: number;
  right: number;
  bottom: number;
}

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
  hoveredAgent: unknown;
  activeProfileAgent: string | null;
  activeProfileThreadId: string | null;
  notificationNavigation: unknown;
  bridgeOpen: boolean;
  chatsOpen: boolean;
  crewManifestOpen: boolean;
  wardRoomOpen: boolean;
  closeAgentProfile: () => void;
}

// One event of the page, as the capture-phase tap on the document saw it.
interface Sample {
  type: string;
  x: number;
  y: number;
  button: number;
  pointerId: number | null;
  pointerType: string | null;
  target: string;
}

interface AppWindow extends Window {
  __store: { getState: () => AppState };
  __s2cLog?: Sample[];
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
  if (!baseURL) throw new Error('The isolated ad1308s2c config must supply baseURL');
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

// Exact keys only: the eight 2a keys of fixtures() in ad1308s2b-band.spec.ts, which answer the avatar setting, the two
// profiles and histories, the hearing state, the recreation game and the crew manifest. The app asks for more than these
// (GET /api/config, /api/capability-requests/actionable, /api/skill-requests?status=pending, /api/wardroom/dms,
// /api/voice/health, /api/system/extensions, /api/perception/budget and /api/lessons/status in the runs so far): they are
// left unlisted on purpose, the helper records and aborts each as a denied request, and a denial does not fail the test.
// An empty hearing state and no active game are valid answers that render nothing. Only S1 opens the Bridge, so only S1 adds
// bridgeReads(): every other test keeps the key set the M1 matrix was measured with.
function fixtures(withBridge: boolean): Issue1369IsolationOptions['fixtures'] {
  const answer = (body: unknown) => () => body;
  return new Map<string, () => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    [`GET /api/agent/${alpha.id}/profile`, answer(telemetry.profile)],
    [`GET /api/agent/${alpha.id}/chat/history`, answer({ memories: [] })],
    [`GET /api/agent/${beta.id}/profile`, answer(betaProfile)],
    [`GET /api/agent/${beta.id}/chat/history`, answer({ memories: [] })],
    ['GET /api/hearing/state', answer({ agents: [], input: null })],
    ['GET /api/recreation/active', answer({ game: null })],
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
    ...(withBridge ? bridgeReads() : []),
  ]);
}

// What the Bridge reads when S1 opens it at 1440 and 1920 (BridgePanel.tsx: the faults list, the approvals queues and the direct-message
// channels), answered empty with the keys and bodies of fixtures() in ad1308s2b-band.spec.ts, so its panels show their empty
// states and not an error. That spec's work-item reads are not copied: S1 opens neither the Operations section nor a Work
// Board, and none of its runs asked for one.
function bridgeReads(): Array<[string, () => unknown]> {
  const answer = (body: unknown) => () => body;
  return [
    ['GET /api/capability-requests/actionable', answer({ view: 'actionable', requests: [] })],
    ['GET /api/skill-requests?status=pending', answer({ requests: [] })],
    ['GET /api/faults?limit=50&offset=0', answer({ faults: [], total: 0, limit: 50, offset: 0 })],
    ['GET /api/wardroom/dms', answer([])],
  ];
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
  if (!baseURL) throw new Error('The isolated ad1308s2c config must supply baseURL');
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [alpha, beta], generation, assetPaths, fixtures: fixtures(testInfo.title.startsWith('S1 ')),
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

const room = (page: Page, callsign = 'Alpha'): Locator => page.getByRole('region', { name: callsign, exact: true });
const composer = (page: Page): Locator => page.locator('input[placeholder="Message..."]');
const commandBar = (page: Page): Locator => page.locator('input[placeholder="Ask ProbOS..."]');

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

const activeProfile = (page: Page): Promise<string | null> => page.evaluate(
  () => (window as unknown as AppWindow).__store.getState().activeProfileAgent,
);
const isHovering = (page: Page): Promise<boolean> => page.evaluate(
  () => Boolean((window as unknown as AppWindow).__store.getState().hoveredAgent),
);

const frames = (page: Page, count = 2): Promise<void> => page.evaluate(
  n => new Promise<void>(resolve => {
    let left = n;
    const tick = () => {
      left -= 1;
      if (left <= 0) resolve();
      else requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }),
  count,
);

const rectOf = (locator: Locator): Promise<Rect> => locator.evaluate(el => {
  const r = el.getBoundingClientRect();
  return { left: r.left, top: r.top, right: r.right, bottom: r.bottom };
});

// What the page itself saw of a gesture: a capture-phase tap on the document, so no handler can hide an event from it.
// A row's premise is that its gesture was completed as planned, and this is how a row shows it.
async function installRecorder(page: Page): Promise<void> {
  await page.evaluate(types => {
    const w = window as unknown as AppWindow;
    w.__s2cLog = [];
    const name = (target: EventTarget | null): string => {
      if (!(target instanceof Element)) return String(target);
      return target.tagName.toLowerCase() + (target.id ? `#${target.id}` : '');
    };
    for (const type of types) {
      document.addEventListener(type, event => {
        const e = event as MouseEvent & Partial<PointerEvent>;
        w.__s2cLog!.push({
          type, x: e.clientX, y: e.clientY, button: e.button,
          pointerId: e.pointerId ?? null, pointerType: e.pointerType ?? null, target: name(event.target),
        });
      }, { capture: true, passive: true });
    }
  }, ['pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'click', 'dblclick', 'contextmenu', 'auxclick', 'wheel']);
}

const clearLog = (page: Page): Promise<void> => page.evaluate(() => {
  (window as unknown as AppWindow).__s2cLog = [];
});
const readLog = (page: Page): Promise<Sample[]> => page.evaluate(
  () => (window as unknown as AppWindow).__s2cLog ?? [],
);

interface Seen {
  downs: number;
  ups: number;
  cancels: number;
  moves: number;
  maxPathPx: number | null;
  netPx: number | null;
  // The targets of the first pointer's pointerdown and of its own pointerup (null: none seen), so a row that crosses from
  // one surface to another shows where it started and where it ended.
  downTarget: string | null;
  upTarget: string | null;
  pointerTypes: string[];
  events: string[];
}

const round2 = (value: number): number => Math.round(value * 100) / 100;

// The first pointer's press, from its pointerdown to its own pointerup or pointercancel: the farthest it went from where it
// went down along the whole path, the terminal sample included (what a guard could see), and where it ended (what fiber
// measures).
function summarize(log: Sample[]): Seen {
  const first = log.find(sample => sample.type === 'pointerdown');
  const own = first === undefined ? [] : log.slice(log.indexOf(first)).filter(sample => sample.pointerId === first.pointerId);
  const endIndex = own.findIndex(sample => sample.type === 'pointerup' || sample.type === 'pointercancel');
  const pressed = endIndex < 0 ? own : own.slice(0, endIndex + 1);
  const from = (sample: Sample) => Math.hypot(sample.x - first!.x, sample.y - first!.y);
  const path = pressed.filter(sample => sample.type === 'pointermove' || sample.type === 'pointerup' || sample.type === 'pointercancel');
  return {
    downs: log.filter(sample => sample.type === 'pointerdown').length,
    ups: log.filter(sample => sample.type === 'pointerup').length,
    cancels: log.filter(sample => sample.type === 'pointercancel').length,
    moves: pressed.filter(sample => sample.type === 'pointermove').length,
    maxPathPx: first === undefined ? null : round2(Math.max(0, ...path.map(from))),
    netPx: first === undefined || endIndex < 0 ? null : round2(from(own[endIndex])),
    downTarget: first === undefined ? null : first.target,
    upTarget: pressed.find(sample => sample.type === 'pointerup')?.target ?? null,
    pointerTypes: [...new Set(log.flatMap(sample => (sample.pointerType === null ? [] : [sample.pointerType])))],
    events: log.filter(sample => !sample.type.startsWith('pointer')).map(sample => `${sample.type}@${sample.target}`),
  };
}

// Whether the page saw an event of this type (named `<type>@<target>` in Seen.events) during the gesture.
function sawEvent(seen: Seen | null, type: string): boolean {
  return seen !== null && seen.events.some(event => event.startsWith(`${type}@`));
}

interface Scan {
  candidates: Point[];
  // How many grid cells passed the canvas and room tests, before the hover check and the cut to the farthest 40.
  emptyCells: number;
  canvas: Rect;
  roomRect: Rect;
  bridgeRect: Rect | null;
}

// The grid cells whose centre, and the points REACH_PX to each side of it, are canvas pixels (elementFromPoint is the
// three.js canvas) outside the open room and an open Bridge: a row that stays within 20 px sideways of the centre (every
// row but PE, EP and XO, which cross to the room) then stays on the canvas. Farthest from the canvas centre first, where the
// orbs are not.
async function scanEmptyCanvas(page: Page): Promise<Scan | null> {
  const roomRect = await rectOf(room(page));
  return page.evaluate(({ step, reach, roomRect: openRoom }) => {
    const canvas = document.querySelector('canvas[data-engine]');
    if (!canvas) return null;
    const toRect = (el: Element): Rect => {
      const r = el.getBoundingClientRect();
      return { left: r.left, top: r.top, right: r.right, bottom: r.bottom };
    };
    // A closed Bridge is inert and cannot be hit; only an open one is excluded by its rect.
    const bridge = document.querySelector('#bridge-panel');
    const bridgeRect = bridge && !bridge.hasAttribute('inert') ? toRect(bridge) : null;
    const covered = bridgeRect ? [openRoom, bridgeRect] : [openRoom];
    const free = (x: number, y: number): boolean => x >= 0 && y >= 0 && x < window.innerWidth && y < window.innerHeight
      && document.elementFromPoint(x, y) === canvas
      && !covered.some(r => x >= r.left && x <= r.right && y >= r.top && y <= r.bottom);
    const box = toRect(canvas);
    const centre = { x: (box.left + box.right) / 2, y: (box.top + box.bottom) / 2 };
    const found: { x: number; y: number; far: number }[] = [];
    for (let y = Math.max(0, box.top) + step / 2; y < Math.min(window.innerHeight, box.bottom); y += step) {
      for (let x = Math.max(0, box.left) + step / 2; x < Math.min(window.innerWidth, box.right); x += step) {
        if ([-reach, 0, reach].every(dx => free(x + dx, y))) found.push({ x, y, far: Math.hypot(x - centre.x, y - centre.y) });
      }
    }
    found.sort((a, b) => b.far - a.far);
    return {
      candidates: found.slice(0, 40).map(({ x, y }) => ({ x, y })), emptyCells: found.length,
      canvas: box, roomRect: openRoom, bridgeRect,
    };
  }, { step: GRID_PX, reach: REACH_PX, roomRect });
}

// The first candidate no orb is under: the mouse is put there and given two frames, and the store says what is hovered.
async function chooseEmptyPoint(page: Page): Promise<{ point: Point | null; scan: Scan }> {
  const scan = await scanEmptyCanvas(page);
  if (scan === null) throw new Error('no three.js canvas in the page');
  for (const point of scan.candidates) {
    await page.mouse.move(point.x, point.y);
    await frames(page, 2);
    if (!(await isHovering(page))) return { point, scan };
  }
  return { point: null, scan };
}

async function headingPoint(page: Page): Promise<Point> {
  const box = await room(page).getByRole('heading').first().boundingBox();
  if (box === null) throw new Error("the room's heading has no box");
  return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
}

// Where PE presses: the centre of the room's message area, between its title bar and its composer. The title bar is the
// draggable part, so the press must land inside the room, outside the title bar and on no control; elementFromPoint says
// whether it does. A string is the reason there is no such point.
async function bodyPoint(page: Page): Promise<Point | string> {
  return room(page).evaluate(region => {
    let titleBar: Element | null = region.querySelector('h2');
    while (titleBar !== null && titleBar.parentElement !== region) titleBar = titleBar.parentElement;
    const composerInput = region.querySelector('input[placeholder="Message..."]');
    if (titleBar === null || composerInput === null) return "the room's title bar or composer was not found";
    const bounds = region.getBoundingClientRect();
    const x = (bounds.left + bounds.right) / 2;
    const y = (titleBar.getBoundingClientRect().bottom + composerInput.getBoundingClientRect().top) / 2;
    const where = `the message area's centre (${Math.round(x)},${Math.round(y)})`;
    const hit = document.elementFromPoint(x, y);
    if (hit === null || !region.contains(hit)) return `${where} is not inside the room`;
    if (titleBar.contains(hit)) return `${where} is inside the title bar`;
    const control = hit.closest('button, a, input, textarea, select, summary, [role="button"], [role="tab"], [contenteditable]');
    if (control !== null && region.contains(control)) return `${where} is on a control (${control.tagName.toLowerCase()})`;
    return { x, y };
  });
}

// A row starts from a room that was opened just now, whatever the row before did to it.
async function openFreshRoom(page: Page): Promise<void> {
  if ((await activeProfile(page)) !== null) {
    await page.evaluate(() => (window as unknown as AppWindow).__store.getState().closeAgentProfile());
  }
  await openAlphaByPalette(page);
  await frames(page, 3);
}

// Each waypoint after the first is reached in five mouse moves and followed by two frames, so the page samples each far
// end: Chromium aligns pointermove to frames, and a flick out and back inside one frame would read as a click.
async function mouseDrag(page: Page, waypoints: Point[], button: 'left' | 'right' = 'left'): Promise<void> {
  const [start, ...rest] = waypoints;
  await page.mouse.move(start.x, start.y);
  await page.mouse.down({ button });
  for (const waypoint of rest) {
    await page.mouse.move(waypoint.x, waypoint.y, { steps: 5 });
    await frames(page, 2);
  }
  await page.mouse.up({ button });
}

// Touch input through CDP, since page.touchscreen can only tap. Each stop is the position of every finger; the first
// stop is where they go down.
async function touchPath(page: Page, stops: Point[][]): Promise<void> {
  const client = await page.context().newCDPSession(page);
  const send = (type: 'touchStart' | 'touchMove' | 'touchEnd', fingers: Point[]) => client.send('Input.dispatchTouchEvent', {
    type, touchPoints: fingers.map((finger, id) => ({ x: finger.x, y: finger.y, id })),
  });
  try {
    await send('touchStart', stops[0]);
    let from = stops[0];
    for (const to of stops.slice(1)) {
      for (let step = 1; step <= 5; step++) {
        await send('touchMove', to.map((finger, k) => ({
          x: from[k].x + ((finger.x - from[k].x) * step) / 5,
          y: from[k].y + ((finger.y - from[k].y) * step) / 5,
        })));
        await frames(page, 1);
      }
      from = to;
    }
    await send('touchEnd', []);
  } finally {
    await client.detach();
  }
}

interface RowContext {
  page: Page;
  point: Point;
  heading: () => Promise<Point>;
}

interface RowSpec {
  id: string;
  // How far from where it went down the first pointer is meant to get along its path (0 for a click), and how far from
  // there it is meant to be when released. Both are absent for a row with no fixed distance (W, PE, EP).
  planned?: number;
  net?: number;
  // Contract 9.4's guard rule reads this row: a closed row with a click seen and its path completed as planned needs the guard.
  decides?: boolean;
  // A string returned is the reason the row could not be set up: no gesture was played and the row is recorded as not run.
  run: (context: RowContext) => Promise<string | void>;
}

const at = (from: Point, dx: number): Point => ({ x: from.x + dx, y: from.y });

const mouseRows: RowSpec[] = [
  { id: 'R0', planned: 0, net: 0, run: ({ page, point }) => page.mouse.click(point.x, point.y) },
  ...[1, 2, 3, 5, 20].map((px): RowSpec => ({
    id: `R${px}`, planned: px, net: px, decides: px >= 3,
    run: ({ page, point }) => mouseDrag(page, [point, at(point, px)]),
  })),
  { id: 'O20', planned: FAR_PX, net: 0, decides: true, run: ({ page, point }) => mouseDrag(page, [point, at(point, FAR_PX), point]) },
  { id: 'O20-1', planned: FAR_PX, net: 1, decides: true, run: ({ page, point }) => mouseDrag(page, [point, at(point, FAR_PX), at(point, 1)]) },
  // XO leaves the canvas for the room and comes back before the release: the pointer goes down at the empty point, jumps in ONE
  // move to the room's body (a sibling panel, outside the canvas wrapper), waits, and jumps back in ONE move. The page's own record
  // follows it over the room; something that listens on the wrapper alone sees a click that never moved, so a room that closes here
  // closes through that seam. Where the room has no body point to jump to, the row is not run.
  {
    id: 'XO', planned: FAR_PX, net: 0, decides: true,
    run: async ({ page, point }) => {
      const over = await bodyPoint(page);
      if (typeof over === 'string') return over;
      await page.mouse.move(point.x, point.y);
      await page.mouse.down();
      await page.mouse.move(over.x, over.y, { steps: 1 });
      await frames(page, 3);
      await page.mouse.move(point.x, point.y, { steps: 1 });
      await frames(page, 2);
      await page.mouse.up();
    },
  },
  { id: 'RC', planned: 0, net: 0, run: ({ page, point }) => page.mouse.click(point.x, point.y, { button: 'right' }) },
  { id: 'RD', planned: FAR_PX, net: 0, decides: true, run: ({ page, point }) => mouseDrag(page, [point, at(point, FAR_PX), point], 'right') },
  { id: 'MC', planned: 0, net: 0, run: ({ page, point }) => page.mouse.click(point.x, point.y, { button: 'middle' }) },
  { id: 'DC', planned: 0, net: 0, run: ({ page, point }) => page.mouse.dblclick(point.x, point.y) },
  {
    id: 'W',
    run: async ({ page, point }) => {
      await page.mouse.move(point.x, point.y);
      for (let notch = 0; notch < 3; notch++) {
        await page.mouse.wheel(0, -120);
        await frames(page, 2);
      }
    },
  },
  // The press-and-release rows cross between the room and the empty point. PE deviates from the contract's row text, with the
  // Architect's permission: the room's heading is its draggable title bar, so a press there moves the room under the pointer
  // and the release never reaches the canvas. PE presses on the room's body (the centre of its message area, below the title
  // bar and on no control) and releases at the empty point. EP presses at the empty point and releases on the room's heading.
  {
    id: 'PE',
    run: async ({ page, point }) => {
      const press = await bodyPoint(page);
      if (typeof press === 'string') return press;
      await mouseDrag(page, [press, point]);
    },
  },
  { id: 'EP', run: async ({ page, point, heading }) => mouseDrag(page, [point, await heading()]) },
];

const touchRows: RowSpec[] = [
  { id: 'T-tap', planned: 0, net: 0, run: ({ page, point }) => page.touchscreen.tap(point.x, point.y) },
  { id: 'T-drag20', planned: FAR_PX, net: FAR_PX, decides: true, run: ({ page, point }) => touchPath(page, [[point], [at(point, FAR_PX)]]) },
  { id: 'T-out-back', planned: FAR_PX, net: 0, decides: true, run: ({ page, point }) => touchPath(page, [[point], [at(point, FAR_PX)], [point]]) },
  {
    // Two fingers 12 px apart spread to 40 px apart: the first finger moves 14 px.
    id: 'T-pinch', planned: FAR_PX - 6, net: FAR_PX - 6, decides: true,
    run: ({ page, point }) => touchPath(page, [[at(point, -6), at(point, 6)], [at(point, -FAR_PX), at(point, FAR_PX)]]),
  },
];

interface RowRecord {
  row: string;
  viewport: string;
  // True when the room is gone after the gesture; null when the row did not run.
  closed: boolean | null;
  point: Point | null;
  pointRect: Rect | null;
  // The room open after the gesture (null: none). Another id than alpha means the click hit an orb.
  after: string | null;
  decides: boolean;
  // The geometry the point was chosen against: the open room, an open Bridge, and the empty grid cells found.
  roomRect: Rect;
  bridgeRect: Rect | null;
  emptyCells: number;
  // True when the gesture was completed as planned (premiseOf); null for a row with no planned distance (W, PE, EP).
  premiseHeld: boolean | null;
  // Which deciding-row lists of the summary the row is in, in the summary's own words; empty for a row that does not decide.
  evidence: string[];
  seen: Seen | null;
  note?: string;
}

const NO_EMPTY_POINT = 'no empty canvas point: no grid cell is canvas clear of the room (and an open Bridge), or an orb is under each one';

const cellOf = (point: Point): Rect => ({
  left: point.x - GRID_PX / 2, top: point.y - GRID_PX / 2, right: point.x + GRID_PX / 2, bottom: point.y + GRID_PX / 2,
});

// The first pointer went at least its planned distance along its path, was released (not cancelled) and ended where the row
// plans to end it. A click is planned at 0 and 0, and is measured too. Null for a row with no planned distance.
function premiseOf(spec: RowSpec, seen: Seen): boolean | null {
  if (spec.planned === undefined && spec.net === undefined) return null;
  return seen.upTarget !== null && seen.cancels === 0
    && seen.maxPathPx !== null && seen.maxPathPx >= (spec.planned ?? 0)
    && seen.netPx !== null && Math.abs(seen.netPx - (spec.net ?? 0)) <= 0.5;
}

const GUARD_EVIDENCE = 'deciding rows that closed with a click seen (guard evidence)';
const CLOSED_NO_CLICK = 'deciding rows that closed with no click seen';
const NO_PATH_EVIDENCE = 'deciding rows without path evidence';

// Only a closed row with a primary click on record is evidence for the guard: under the bare wiring a right click, a right
// drag or a double click can close the room through contextmenu or dblclick, which the final wiring rejects by event type.
function evidenceOf(row: Pick<RowRecord, 'decides' | 'closed' | 'premiseHeld' | 'seen'>): string[] {
  if (!row.decides || row.closed === null) return [];
  const clicked = sawEvent(row.seen, 'click');
  return [
    ...(row.closed && row.premiseHeld === true && clicked ? [GUARD_EVIDENCE] : []),
    ...(row.closed && !clicked ? [CLOSED_NO_CLICK] : []),
    ...(row.premiseHeld !== true ? [NO_PATH_EVIDENCE] : []),
  ];
}

async function measureRow(page: Page, testInfo: TestInfo, spec: RowSpec): Promise<RowRecord> {
  await openFreshRoom(page);
  // Re-checked before every row: auto-rotate moves the orbs.
  const { point, scan } = await chooseEmptyPoint(page);
  const base = {
    row: spec.id, viewport: testInfo.project.name, decides: spec.decides === true,
    roomRect: scan.roomRect, bridgeRect: scan.bridgeRect, emptyCells: scan.emptyCells,
  };
  if (point === null) {
    return {
      ...base, closed: null, point: null, pointRect: null, after: await activeProfile(page), premiseHeld: null, evidence: [], seen: null,
      note: NO_EMPTY_POINT,
    };
  }
  if (spec.id === 'R0') {
    // A file, like the JSON: a body attachment is not kept by a passing run.
    const shot = testInfo.outputPath('room-open.png');
    await page.screenshot({ path: shot });
    await testInfo.attach('room-open', { path: shot, contentType: 'image/png' });
  }
  await clearLog(page);
  const notRun = await spec.run({ page, point, heading: () => headingPoint(page) });
  if (typeof notRun === 'string') {
    return {
      ...base, closed: null, point, pointRect: cellOf(point), after: await activeProfile(page), premiseHeld: null, evidence: [], seen: null,
      note: notRun,
    };
  }
  await frames(page, 2);
  await page.waitForTimeout(SETTLE_MS);
  const after = await activeProfile(page);
  const seen = summarize(await readLog(page));
  const record = { ...base, closed: after === null, point, pointRect: cellOf(point), after, premiseHeld: premiseOf(spec, seen), seen };
  return { ...record, evidence: evidenceOf(record) };
}

function matrixSummary(rows: RowRecord[]): string {
  const ran = rows.filter(r => r.closed !== null);
  const list = (names: string[]) => (names.length > 0 ? names.join(' ') : '-');
  const listed = (label: string) => `${label} ${list(rows.filter(r => r.evidence.includes(label)).map(r => r.row))}`;
  const points = [...new Set(rows.flatMap(r => (r.point === null ? [] : [`${r.point.x},${r.point.y}`])))];
  return [
    `points ${list(points)}`,
    `closed ${list(ran.filter(r => r.closed === true).map(r => r.row))}`,
    `open ${list(ran.filter(r => r.closed === false).map(r => r.row))}`,
    `not run ${list(rows.filter(r => r.closed === null).map(r => r.row))}`,
    listed(GUARD_EVIDENCE),
    listed(CLOSED_NO_CLICK),
    listed(NO_PATH_EVIDENCE),
  ].join('; ');
}

// Every test starts here: the app up with its roster in, picking proven possible, and the recorder in the page.
async function prepare(page: Page): Promise<void> {
  await openApp(page);
  // Fail closed: three renders with WebGL 2, and getContext returns the context the renderer already holds. The renderer
  // is built when the canvas is first measured, which can come after the roster, so the check waits for it.
  await expect.poll(() => page.evaluate(() => {
    const canvas = document.querySelector('canvas[data-engine]') as HTMLCanvasElement | null;
    return canvas !== null && canvas.getContext('webgl2') !== null;
  }), { message: 'no WebGL: picking cannot be measured', timeout: 15_000 }).toBe(true);
  await installRecorder(page);
}

const bridgeLauncher = (page: Page): Locator => page.locator('#bridge-launcher');
const bridgePanel = (page: Page): Locator => page.locator('#bridge-panel');
const addressHash = (page: Page): Promise<string> => page.evaluate(() => location.hash);

// What the room's Close leaves behind: the room's identity, a pending navigation record and the other surfaces' flags.
const closeState = (page: Page) => page.evaluate(() => {
  const state = (window as unknown as AppWindow).__store.getState();
  return {
    activeProfileAgent: state.activeProfileAgent,
    activeProfileThreadId: state.activeProfileThreadId,
    notificationNavigation: state.notificationNavigation,
    bridgeOpen: state.bridgeOpen,
    chatsOpen: state.chatsOpen,
    crewManifestOpen: state.crewManifestOpen,
    wardRoomOpen: state.wardRoomOpen,
  };
});

// A click on empty canvas as row R0 plays it, with the page's own record that a click reached the canvas. With no empty
// point the test fails, with the scan's reason.
async function clickEmptyCanvas(page: Page, what: string): Promise<void> {
  const { point, scan } = await chooseEmptyPoint(page);
  if (point === null) throw new Error(`${what}: ${NO_EMPTY_POINT} (${scan.emptyCells} empty cells)`);
  await clearLog(page);
  await page.mouse.click(point.x, point.y);
  await frames(page, 2);
  expect(sawEvent(summarize(await readLog(page)), 'click'), `${what}: a click reached the canvas`).toBe(true);
}

// S2 and S3 play the instrument's own rows, picked by id in the matrix's order.
function pickRows(rows: RowSpec[], ids: string[]): RowSpec[] {
  const picked = rows.filter(spec => ids.includes(spec.id));
  if (picked.map(spec => spec.id).join(' ') !== ids.join(' ')) throw new Error(`the matrix does not hold the rows ${ids.join(' ')} in that order`);
  return picked;
}

// A row from a freshly opened room, its JSON attached before anything is asserted so a failure leaves its evidence.
async function playRow(page: Page, testInfo: TestInfo, spec: RowSpec, name = `row-${spec.id}`): Promise<RowRecord> {
  const record = await measureRow(page, testInfo, spec);
  await attachJson(testInfo, name, record);
  return record;
}

const rowNote = (record: RowRecord): string => (record.note === undefined ? '' : ` (${record.note})`);

type Evidence = Array<[string, (seen: Seen | null) => boolean]>;
const CLICK_SEEN: Evidence = [['a click reached the canvas', seen => sawEvent(seen, 'click')]];
const CONTEXTMENU_NO_CLICK: Evidence = [
  ['a contextmenu reached the canvas', seen => sawEvent(seen, 'contextmenu')],
  ['no click reached the canvas', seen => !sawEvent(seen, 'click')],
];

// What the page must have seen for "stayed open" to mean something. R3, R5 and R20 need only their premise: fiber reports a click
// as a miss only when the rounded distance from where the pointer went down to where it ended is at most 2 px (theirs are 3, 5
// and 20 px), so it refuses them although the page still sees the click. O20, O20-1 and XO are the rows the guard exists for: a
// click DID reach the canvas, so the guard, not the absence of a click, kept the room open. RC and RD are the type rule's rows.
const S2_EVIDENCE: Record<string, Evidence> = {
  O20: CLICK_SEEN,
  'O20-1': CLICK_SEEN,
  XO: CLICK_SEEN,
  RC: CONTEXTMENU_NO_CLICK,
  RD: CONTEXTMENU_NO_CLICK,
  W: [['a wheel event reached the canvas', seen => sawEvent(seen, 'wheel')]],
};

test('S1 a click on empty canvas closes the room as Close does', async ({ page }, testInfo) => {
  test.skip(testInfo.project.use.hasTouch === true, 'mouse input: the w390-touch project runs S3');
  await prepare(page);
  await openAlphaByPalette(page);
  // The address carries the open room (slice 2a), so its absence after the close is the close's doing.
  await expect.poll(() => addressHash(page)).toContain('view=crew');
  await composer(page).fill('unsent words');

  await clickEmptyCanvas(page, 'the canvas click');
  await expect(room(page)).toHaveCount(0);
  const viaCanvas = await closeState(page);
  expect(viaCanvas.activeProfileAgent).toBeNull();
  await expect.poll(() => addressHash(page)).not.toContain('view=crew');

  await openAlphaByPalette(page);
  await expect(composer(page)).toHaveValue('unsent words');

  // The room's own Close from the same start. A palette open leaves notificationNavigation null in both reads: that is the case compared.
  await room(page).getByRole('button', { name: 'Close profile', exact: true }).click();
  await expect(room(page)).toHaveCount(0);
  expect(await closeState(page)).toEqual(viaCanvas);

  if (BESIDE_PROJECTS.has(testInfo.project.name)) {
    // At 1440 and 1920 the Bridge stays open beside the room, so the click that closes the room must leave it open.
    await bridgeLauncher(page).click();
    await expect(bridgeLauncher(page)).toHaveAttribute('aria-expanded', 'true');
    await expect(bridgePanel(page)).not.toHaveAttribute('inert');
    // The panel slides in: its rect is final once it sits at its own width against the right edge.
    const width = page.viewportSize()?.width ?? 0;
    await expect.poll(async () => (await rectOf(bridgePanel(page))).left).toBe(width - Math.min(380, width));
    await openAlphaByPalette(page);
    expect((await closeState(page)).bridgeOpen, 'the Bridge is open beside the room').toBe(true);
    await clickEmptyCanvas(page, 'the canvas click beside the Bridge');
    await expect(room(page)).toHaveCount(0);
    expect((await closeState(page)).bridgeOpen, 'the canvas click leaves the Bridge open').toBe(true);
    await expect(bridgeLauncher(page)).toHaveAttribute('aria-expanded', 'true');
    await expect(bridgePanel(page)).not.toHaveAttribute('inert');
  }
});

test('S2 a drag, a right click, a right drag and a wheel zoom never close the room', async ({ page }, testInfo) => {
  test.skip(testInfo.project.use.hasTouch === true, 'mouse input: the w390-touch project runs S3');
  test.setTimeout(300_000);
  await prepare(page);
  for (const spec of pickRows(mouseRows, ['R3', 'R5', 'R20', 'O20', 'O20-1', 'XO', 'RC', 'RD', 'W'])) {
    const record = await playRow(page, testInfo, spec);
    // XO jumps to a point inside the room: at 1440 and 1920 the room has a point to jump to (M1 measured XO at 1920), so a not-run XO fails there; elsewhere, where the room has none, its note says why and the row is reported.
    if (spec.id === 'XO' && record.closed === null && record.point !== null && !BESIDE_PROJECTS.has(testInfo.project.name)) {
      await reportOnly(testInfo, 'S2 XO not run', record.note ?? 'no reason recorded');
      continue;
    }
    expect.soft(record.closed, `${spec.id}: the room stays open${rowNote(record)}`).toBe(false);
    expect.soft(record.after, `${spec.id}: the room is still alpha's`).toBe(alpha.id);
    if (spec.planned !== undefined) {
      expect.soft(record.premiseHeld, `${spec.id}: the gesture was completed as planned`).toBe(true);
    }
    for (const [what, holds] of S2_EVIDENCE[spec.id] ?? []) {
      expect.soft(holds(record.seen), `${spec.id}: ${what}`).toBe(true);
    }
  }
  // The control: a plain click at the same kind of point closes a fresh room, so the rows above stayed open with the wiring
  // alive and the point empty.
  const control = await playRow(page, testInfo, pickRows(mouseRows, ['R0'])[0], 'row-R0-control');
  expect(control.closed, `control R0: a click closes a fresh room${rowNote(control)}`).toBe(true);
});

test('S3 a tap closes the room; a touch drag, an out-and-back drag and a pinch do not', async ({ page }, testInfo) => {
  test.skip(testInfo.project.use.hasTouch !== true, 'touch input: only the w390-touch project has it');
  test.setTimeout(300_000);
  await prepare(page);
  // Chromium emitted no click after any of these three gestures that moved (a 20 px drag, a 20 px out and back, a 14 px pinch),
  // so they stay open under any wiring and pin the behaviour; the guard's own proof is S2's O20, O20-1 and XO.
  for (const spec of pickRows(touchRows, ['T-tap', 'T-drag20', 'T-out-back', 'T-pinch'])) {
    const record = await playRow(page, testInfo, spec);
    const closes = spec.id === 'T-tap';
    expect.soft(record.closed, `${spec.id}: ${closes ? 'a tap closes the room' : 'the room stays open'}${rowNote(record)}`).toBe(closes);
    expect.soft(record.premiseHeld, `${spec.id}: the gesture was completed as planned`).toBe(true);
  }
  // The control: a tap closes a fresh room again, so the three that stayed open did so with the wiring alive.
  const control = await playRow(page, testInfo, pickRows(touchRows, ['T-tap'])[0], 'row-T-tap-control');
  expect(control.closed, `control T-tap: a tap closes a fresh room again${rowNote(control)}`).toBe(true);
});

test('measurement: the pointer matrix', async ({ page }, testInfo) => {
  test.setTimeout(300_000);
  const touch = testInfo.project.use.hasTouch === true;
  await prepare(page);

  const rows: RowRecord[] = [];
  try {
    for (const spec of touch ? [...mouseRows, ...touchRows] : mouseRows) {
      const record = await measureRow(page, testInfo, spec);
      rows.push(record);
      await attachJson(testInfo, `row-${spec.id}`, record);
    }
  } finally {
    await attachJson(testInfo, 'matrix', { viewport: testInfo.project.name, rows });
    const summary = matrixSummary(rows);
    await reportOnly(testInfo, 'S4 matrix', summary);
    console.log(`S4 ${testInfo.project.name}: ${summary}`);
  }
});
