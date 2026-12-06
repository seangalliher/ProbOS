import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  mkAgent, mkThread, installIssue1369Isolation,
  type Issue1369IsolationEvidence, type Issue1369IsolationOptions, type ThreadFixture,
} from './_helpers';

/* AD-1308 slice 3b: what only a real browser can show about one way in on every shell.
 *
 * jsdom has no layout and no pointer media query, so the claims the unit tests cannot make are made here: a touch phone
 * routes to Mobile at 390 and 768 px and not at 769, a crew link opens that crew member's conversation in Compact and in
 * Mobile and never writes the desktop quarters' state, the Crew control fits the 240 px header or the 56 px rail, takes
 * focus and opens its picker on Enter, and is the element at its own centre (a hit test), the picker covers the narrow
 * drawer, and an id holding `compact` or `desktop`
 * is routed by the device and the address's keys, never by the word.
 *
 * Projects: c390, c768 and c1440 are fine-pointer windows (Compact on `#compact`, the full App otherwise); padd390 and
 * padd768 are touch phones (a coarse pointer, so Mobile).
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2b-band.spec.ts): it answers a request
 * from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything
 * else. Each test ends with `escapedHttp`, `escapedSockets` and `browserErrors` empty.
 * Run only with playwright.ad1308s3b.config.ts (port 5207, no proxy).
 *
 * A `beforeAll` warm-up loads the app once, with no backend, and waits for Vite to publish its optimized
 * dependencies: the helper denies a dependency file not yet on disk, which fails a cold tree's first test. */

const generation = '13080000000000000003000000000003';
const yeo = mkAgent('yeo', 'Yeo');
const alpha = mkAgent('alpha', 'Alpha', 'science');
const beta = mkAgent('beta', 'Beta');
const compactScout = mkAgent('compact-scout', 'Scout');
const desktopScout = mkAgent('desktop-scout', 'Ranger');
const crew = [yeo, alpha, beta, compactScout, desktopScout];

const AT = 1_700_000_000;
const MIN_TARGET = 24;
const LONG_TITLE = 'Alpha, Beta, Gamma, Delta, Epsilon, Zeta';
const roomAB = mkThread('room-ab', 'Alpha, Beta', ['alpha', 'beta'], { created_at: AT, last_active_at: AT });
const longRoom = mkThread('room-long', LONG_TITLE, ['alpha', 'beta'], { created_at: AT, last_active_at: AT + 1 });

type Shell = 'compact' | 'mobile';

interface ShellState {
  agents: Map<string, { callsign: string }>;
  activeProfileAgent: string | null;
  activeProfileThreadId: string | null;
}

interface AppWindow extends Window {
  __store: { getState: () => ShellState };
}

interface Rect {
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
  if (!baseURL) throw new Error('The isolated ad1308s3b config must supply baseURL');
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

const defaultThread = (agent: { id: string; callsign: string }): ThreadFixture =>
  mkThread(`${agent.id}-dm`, agent.callsign, [agent.id], { created_at: AT, last_active_at: AT });

// What GET /api/threads answers now: read when the request arrives, so a test can put a thread in the list before the page loads.
let threadsNow: ThreadFixture[] = [];

// Exact keys only (a key per METHOD path?search): what a shell needs to show a conversation and to create a room. A key
// beyond these belongs here only when a test's `deniedHttp` lists it and the page needs it. The reads left denied (the
// config, the approval polls, the per-thread reads) leave Compact and Mobile in their honest-degrade states, which no
// test here depends on.
function fixtures(): Issue1369IsolationOptions['fixtures'] {
  const answer = (body: unknown) => () => body;
  return new Map<string, () => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    ['GET /api/hearing/state', answer({ agents: [], input: null })],
    ['GET /api/threads?include_archived=false&limit=100', () => ({ threads: threadsNow })],
    ['GET /api/projects?include_archived=false&limit=100', answer({ projects: [] })],
    ['POST /api/threads', answer(roomAB)],
    ...crew.flatMap((agent): [string, () => unknown][] => [
      [`POST /api/agent/${agent.id}/thread`, answer(defaultThread(agent))],
      [`GET /api/agent/${agent.id}/chat/history`, answer({ memories: [] })],
    ]),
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
  if (!baseURL) throw new Error('The isolated ad1308s3b config must supply baseURL');
  threadsNow = [];
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: crew, generation, assetPaths, fixtures: fixtures(),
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

const isPadd = (testInfo: TestInfo): boolean => testInfo.project.use.isMobile === true;
const shellOf = (testInfo: TestInfo): Shell => (isPadd(testInfo) ? 'mobile' : 'compact');
const delivered = (key: string) => isolation.deliveries.filter(delivery => delivery.key === key);

const nav = (page: Page): Locator => page.locator('nav[aria-label="Ship navigation"]');
const room = (page: Page, callsign: string): Locator => page.getByRole('region', { name: callsign, exact: true });
const conversationOf = (page: Page, shell: Shell): Locator =>
  page.getByTestId(shell === 'mobile' ? 'mobile-conversation' : 'compact-conversation');
const rosterHolds = (page: Page, agentId: string) => page.evaluate(
  id => (window as unknown as AppWindow).__store.getState().agents.has(id), agentId,
);
const desktopQuarters = (page: Page) => page.evaluate(() => {
  const state = (window as unknown as AppWindow).__store.getState();
  return { agent: state.activeProfileAgent, thread: state.activeProfileThreadId };
});

const rectOf = (locator: Locator): Promise<Rect> => locator.evaluate(el => {
  const r = el.getBoundingClientRect();
  return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
});
const overlaps = (a: Rect, b: Rect): boolean => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
const inside = (inner: Rect, outer: Rect): boolean =>
  inner.left >= outer.left && inner.top >= outer.top && inner.right <= outer.right && inner.bottom <= outer.bottom;
const fmt = (r: Rect): string => `${r.left.toFixed(0)},${r.top.toFixed(0)} ${r.width.toFixed(0)}x${r.height.toFixed(0)}`;

// Whether the element is the topmost one at its own centre (itself or a descendant answers the hit test).
const topmostAtCentre = (locator: Locator): Promise<boolean> => locator.evaluate(el => {
  const r = el.getBoundingClientRect();
  const top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return top !== null && el.contains(top);
});

// The shell the test names is mounted, the other one and the full App are not.
async function expectShell(page: Page, shell: Shell): Promise<void> {
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect(page.getByTestId(shell === 'mobile' ? 'mobile-shell' : 'compact-conversation'), `the ${shell} shell mounted`)
    .toBeVisible({ timeout: 45_000 });
  await expect(page.getByTestId(shell === 'mobile' ? 'compact-conversation' : 'mobile-shell')).toHaveCount(0);
  await expect(nav(page), 'the full App did not mount').toHaveCount(0);
}

async function openShell(page: Page, hash: string, shell: Shell): Promise<void> {
  await page.goto(`/${hash}`);
  await expectShell(page, shell);
}

// What the entry reader reads on this device. The breakpoint repeats useBreakpoint's thresholds for the report only.
const routeFacts = (page: Page) => page.evaluate(() => {
  const width = window.innerWidth;
  const breakpoint = width > 2560 ? 'ultrawide' : width > 1440 ? 'standard' : width > 1024 ? 'laptop' : width > 768 ? 'tablet' : 'mobile';
  return { coarse: window.matchMedia('(pointer: coarse)').matches, innerWidth: width, breakpoint };
});

interface Fit {
  scrollWidth: number;
  clientWidth: number;
}

interface PhoneRow {
  state: string;
  window: { width: number; height: number };
  sidebar: Rect;
  conversation: Rect;
  label: Fit & { text: string; rect: Rect; lines: number; textOverflow: string; overflowX: string };
  toggle: Fit & { rect: Rect; buttons: (Fit & { text: string; rect: Rect })[] };
  fullHxi: Fit & { rect: Rect; lines: number };
  header: Fit & { rect: Rect };
  verdict: string;
}

// Report only: the threads list, the conversation and Mobile's header, as laid out now.
async function measurePhone(page: Page, shown: string): Promise<PhoneRow> {
  const sidebar = page.getByTestId('thread-sidebar');
  const collapsed = (await sidebar.getAttribute('data-collapsed')) === 'true';
  const overlay = (await sidebar.getAttribute('data-overlay')) === 'true';
  const facts = await page.evaluate(() => {
    const box = (el: Element) => {
      const r = el.getBoundingClientRect();
      return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
    };
    const must = (selector: string): HTMLElement => {
      const el = document.querySelector<HTMLElement>(selector);
      if (!el) throw new Error(`missing ${selector}`);
      return el;
    };
    const lineCount = (el: Element) => {
      const range = document.createRange();
      range.selectNodeContents(el);
      return new Set(Array.from(range.getClientRects()).map(r => Math.round(r.top))).size;
    };
    const header = must('[data-testid="mobile-shell"]').firstElementChild as HTMLElement;
    const label = header.firstElementChild as HTMLElement;
    const toggle = must('[data-testid="mobile-view-toggle"]');
    const full = Array.from(header.querySelectorAll('button')).find(button => (button.textContent ?? '').trim() === 'FULL HXI');
    if (!full) throw new Error('missing the FULL HXI button');
    return {
      window: { width: window.innerWidth, height: window.innerHeight },
      sidebar: box(must('[data-testid="thread-sidebar"]')),
      conversation: box(must('[data-testid="mobile-conversation"]')),
      label: { text: label.textContent ?? '', rect: box(label), scrollWidth: label.scrollWidth, clientWidth: label.clientWidth, lines: lineCount(label), textOverflow: getComputedStyle(label).textOverflow, overflowX: getComputedStyle(label).overflowX },
      toggle: {
        rect: box(toggle), scrollWidth: toggle.scrollWidth, clientWidth: toggle.clientWidth,
        buttons: Array.from(toggle.querySelectorAll('button')).map(button => ({
          text: (button.textContent ?? '').trim(), rect: box(button), scrollWidth: button.scrollWidth, clientWidth: button.clientWidth,
        })),
      },
      fullHxi: { rect: box(full), lines: lineCount(full), scrollWidth: full.scrollWidth, clientWidth: full.clientWidth },
      header: { rect: box(header), scrollWidth: header.scrollWidth, clientWidth: header.clientWidth },
    };
  });
  const verdict = [
    facts.label.lines > 1 ? `the label wraps onto ${facts.label.lines} lines` : 'the label is one line',
    facts.label.scrollWidth > facts.label.clientWidth ? 'it overflows its box' : 'it fits its box',
    overlaps(facts.label.rect, facts.toggle.rect) ? 'it overlaps the view toggle' : 'it clears the view toggle',
    overlaps(facts.label.rect, facts.fullHxi.rect) ? 'it overlaps FULL HXI' : 'it clears FULL HXI',
    facts.toggle.scrollWidth > facts.toggle.clientWidth ? 'the view toggle clips a label' : 'the view toggle shows both labels in full',
    facts.fullHxi.lines > 1 ? `FULL HXI wraps onto ${facts.fullHxi.lines} lines` : 'FULL HXI is one line',
    facts.fullHxi.rect.right > facts.window.width ? 'FULL HXI ends past the window' : 'FULL HXI ends inside the window',
  ].join('; ');
  return { state: `${shown}; sidebar ${collapsed ? 'closed (rail)' : overlay ? 'open (drawer)' : 'open (header)'}`, ...facts, verdict };
}

async function reportPhone(testInfo: TestInfo, row: PhoneRow): Promise<void> {
  await reportOnly(testInfo, `phone ${row.state}`,
    `window ${row.window.width}x${row.window.height}; sidebar ${fmt(row.sidebar)}; conversation ${fmt(row.conversation)}; `
    + `header ${fmt(row.header.rect)}; label "${row.label.text}" ${fmt(row.label.rect)} scrollWidth ${row.label.scrollWidth} `
    + `clientWidth ${row.label.clientWidth} lines ${row.label.lines}; toggle ${fmt(row.toggle.rect)} scrollWidth ${row.toggle.scrollWidth} `
    + `clientWidth ${row.toggle.clientWidth}; FULL HXI ${fmt(row.fullHxi.rect)} lines ${row.fullHxi.lines}; ${row.verdict}`);
}

// Report only: the children of the threads list's header (or of its rail's top block) and what each one fits in.
async function reportThreadsHeader(testInfo: TestInfo, sidebar: Locator): Promise<void> {
  const facts = await sidebar.evaluate(el => {
    const box = (node: Element) => {
      const r = node.getBoundingClientRect();
      return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
    };
    const bar = el.firstElementChild as HTMLElement;
    return {
      bar: { ...box(bar), scrollWidth: bar.scrollWidth, clientWidth: bar.clientWidth },
      items: Array.from(bar.children).map(child => ({
        name: child.getAttribute('data-testid') ?? (child.textContent ?? '').trim().slice(0, 12),
        ...box(child), scrollWidth: (child as HTMLElement).scrollWidth, clientWidth: (child as HTMLElement).clientWidth,
      })),
    };
  });
  await reportOnly(testInfo, 'threads header',
    `bar ${fmt(facts.bar)} scrollWidth ${facts.bar.scrollWidth} clientWidth ${facts.bar.clientWidth}; `
    + facts.items.map(item => `${item.name} ${fmt(item)} scrollWidth ${item.scrollWidth} clientWidth ${item.clientWidth}`).join('; '));
  await attachJson(testInfo, 'threads-header', { project: testInfo.project.name, ...facts });
}

test('the PADD projects route to Mobile, and 769 does not', async ({ page }, testInfo) => {
  test.skip(!isPadd(testInfo), 'a touch phone: the PADD projects only');
  const width = testInfo.project.use.viewport?.width ?? 0;

  await page.goto('/');
  const phone = await routeFacts(page);
  await reportOnly(testInfo, `route at ${width}`,
    `matchMedia(pointer: coarse) ${phone.coarse}; innerWidth ${phone.innerWidth}; breakpoint ${phone.breakpoint}`);
  await expect(
    page.getByTestId('mobile-shell'),
    `a coarse pointer at ${width} px must route to Mobile (S3b-D2); measured coarse ${phone.coarse}, innerWidth ${phone.innerWidth}, breakpoint ${phone.breakpoint}`,
  ).toBeVisible({ timeout: 45_000 });
  await expect(page.getByTestId('compact-conversation')).toHaveCount(0);

  await page.setViewportSize({ width: 769, height: 1024 });
  await page.goto('/');
  const wide = await routeFacts(page);
  await reportOnly(testInfo, 'route at 769',
    `matchMedia(pointer: coarse) ${wide.coarse}; innerWidth ${wide.innerWidth}; breakpoint ${wide.breakpoint}`);
  expect(wide.innerWidth, 'the probe viewport applied').toBe(769);
  expect(wide.coarse, 'the pointer is still coarse at 769, so only the width can keep it out of Mobile').toBe(true);
  await expect(nav(page), 'the full App mounted at 769').toBeVisible({ timeout: 45_000 });
  await expect(page.getByTestId('mobile-shell')).toHaveCount(0);
  await expect(page.getByTestId('compact-conversation')).toHaveCount(0);
});

test("a crew link opens that crew member's conversation", async ({ page }, testInfo) => {
  const shell = shellOf(testInfo);
  const hash = shell === 'compact' ? '#compact&view=crew&agent=alpha' : '#view=crew&agent=alpha';
  await openShell(page, hash, shell);

  const wrapper = conversationOf(page, shell);
  await expect(wrapper).toHaveAttribute('data-agent-id', 'alpha');
  await expect(wrapper).toHaveAttribute('data-thread-id', 'alpha-dm');
  expect(delivered('POST /api/agent/alpha/thread')).toHaveLength(1);
  expect(await desktopQuarters(page), 'the desktop quarters are untouched').toEqual({ agent: null, thread: null });
  expect(new URL(page.url()).hash, 'the address is not written').toBe(hash);
  if (shell === 'compact') {
    await expect.poll(() => isolation.deliveries.map(delivery => delivery.key), {
      message: "Compact's hearing lifecycle still mounts",
    }).toContain('GET /api/hearing/state');
  }
  expect(delivered('POST /api/agent/alpha/thread'), 'still once after the page settled').toHaveLength(1);
});

test('Crew: one crew member opens their conversation, two open a room', async ({ page }, testInfo) => {
  const shell = shellOf(testInfo);
  const phone = shell === 'mobile';
  const rail = page.viewportSize()?.width === 390;
  if (phone) threadsNow = [longRoom];
  await openShell(page, shell === 'compact' ? '#compact' : '', shell);

  const wrapper = conversationOf(page, shell);
  const sidebar = page.getByTestId('thread-sidebar');
  const toggle = page.getByTestId('sidebar-collapse-toggle');
  const crewControl = page.locator('#hxi-sidebar-crew');
  const newChat = page.getByTestId('sidebar-new-chat');
  const picker = page.getByTestId('new-chat-modal');
  const quartersUntouched = async () =>
    expect(await desktopQuarters(page), 'the desktop quarters are untouched').toEqual({ agent: null, thread: null });
  const flipSidebar = async (collapsed: boolean) => {
    await toggle.click();
    await expect(sidebar).toHaveAttribute('data-collapsed', String(collapsed));
  };
  const openPicker = async () => {
    await crewControl.focus();
    await expect(crewControl).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(picker).toBeVisible();
    await expect(picker.getByTestId('add-participant-filter')).toBeFocused();
  };
  const pick = (callsign: string) => picker.getByTestId('add-participant-row').filter({ hasText: callsign }).click();

  // The premises: the conversation starts as Yeo's, and the threads list is the variant the width names.
  await expect(wrapper).toHaveAttribute('data-agent-id', 'yeo');
  await expect(sidebar).toBeVisible();
  await expect(sidebar).toHaveAttribute('data-collapsed', rail ? 'true' : 'false');
  await expect(crewControl).toHaveCount(1);

  const sidebarBox = await rectOf(sidebar);
  const crewBox = await rectOf(crewControl);
  const newChatBox = await rectOf(newChat);
  expect(sidebarBox.width, 'the threads list has a width').toBeGreaterThan(0);
  expect(sidebarBox.height, 'the threads list has a height').toBeGreaterThan(0);
  expect(newChatBox.width, 'New chat has a width').toBeGreaterThan(0);
  expect(newChatBox.height, 'New chat has a height').toBeGreaterThan(0);
  expect(crewBox.width, 'Crew is at least 24 px wide').toBeGreaterThanOrEqual(MIN_TARGET);
  expect(crewBox.height, 'Crew is at least 24 px high').toBeGreaterThanOrEqual(MIN_TARGET);
  expect(inside(crewBox, sidebarBox), `Crew ${fmt(crewBox)} lies inside the threads list ${fmt(sidebarBox)}`).toBe(true);
  expect(overlaps(crewBox, newChatBox), `Crew ${fmt(crewBox)} does not overlap New chat ${fmt(newChatBox)}`).toBe(false);
  expect(await topmostAtCentre(crewControl), 'Crew is the element at its own centre').toBe(true);
  await reportThreadsHeader(testInfo, sidebar);

  const rows: PhoneRow[] = [];
  const measure = async (shown: string) => {
    const row = await measurePhone(page, shown);
    rows.push(row);
    await reportPhone(testInfo, row);
  };
  // Report only: the same state of the conversation with the threads list in each of its two states, then back to the one it had.
  const measureBoth = async (shown: string) => {
    const was = (await sidebar.getAttribute('data-collapsed')) === 'true';
    await measure(shown);
    await flipSidebar(!was);
    await measure(shown);
    await flipSidebar(was);
  };
  if (phone) await measureBoth('no selection');

  // One crew member opens their conversation.
  await openPicker();
  await pick('Beta');
  await expect(picker.getByTestId('new-chat-selected-beta')).toBeVisible();
  await picker.getByTestId('new-chat-start').click();
  await expect(picker).toHaveCount(0);
  await expect(wrapper).toHaveAttribute('data-agent-id', 'beta');
  await expect(wrapper).toHaveAttribute('data-thread-id', 'beta-dm');
  expect(delivered('POST /api/agent/beta/thread')).toHaveLength(1);
  await quartersUntouched();

  // Two open a room.
  await openPicker();
  await pick('Alpha');
  await pick('Beta');
  await expect(picker.getByTestId('new-chat-selected-alpha')).toBeVisible();
  await expect(picker.getByTestId('new-chat-selected-beta')).toBeVisible();
  expect(delivered('POST /api/threads'), 'nothing is created before Start').toHaveLength(0);
  await picker.getByTestId('new-chat-start').click();
  await expect(wrapper).toHaveAttribute('data-thread-id', 'room-ab');
  const created = delivered('POST /api/threads');
  expect(created).toHaveLength(1);
  // The endpoint requires a title, and the fixture answers whatever the body holds.
  expect(created[0].body).toMatchObject({ participants: ['alpha', 'beta'], title: 'Alpha, Beta' });
  await expect(page.getByTestId('group-chat-title')).toHaveText('Alpha, Beta');
  await quartersUntouched();

  // Escape closes the picker and returns focus to Crew.
  await openPicker();
  await page.keyboard.press('Escape');
  await expect(picker).toHaveCount(0);
  await expect(crewControl).toBeFocused();

  if (rail) {
    // With the drawer open, Crew closes it and the picker is what the centre of the window shows.
    await flipSidebar(false);
    await expect(sidebar).toHaveAttribute('data-overlay', 'true');
    await crewControl.click();
    await expect(sidebar).toHaveAttribute('data-collapsed', 'true');
    await expect(picker).toBeVisible();
    const pickerBox = await rectOf(picker);
    expect(pickerBox.width, 'the picker has a width').toBeGreaterThan(0);
    expect(pickerBox.height, 'the picker has a height').toBeGreaterThan(0);
    expect(await topmostAtCentre(picker), 'the picker is the topmost element at its centre').toBe(true);
    await page.keyboard.press('Escape');
    await expect(picker).toHaveCount(0);
  }
  await quartersUntouched();

  if (phone) {
    // The header with the room's title is report only; the long-title header is asserted below.
    await expect(wrapper).toHaveAttribute('data-thread-id', 'room-ab');
    await measureBoth('room "Alpha, Beta"');
    if (rail) await flipSidebar(false);
    const longRow = page.getByTestId('thread-row-room-long');
    await expect(longRow, 'the long-title thread is in the list').toBeVisible();
    await longRow.click();
    await expect(wrapper).toHaveAttribute('data-thread-id', 'room-long');
    await page.screenshot({ path: testInfo.outputPath('header-long-title.png') });
    const before = rows.length;
    await measureBoth('long title');
    await attachJson(testInfo, 'phone-measurements', { project: testInfo.project.name, rows });

    // The long title is one line cut with an ellipsis, and the controls keep their size; every row is measured in this browser.
    const baselines = rows.filter(row => row.state.startsWith('no selection'));
    const longRows = rows.slice(before);
    expect(baselines, 'the no-selection header was measured in both sidebar states').toHaveLength(2);
    expect(longRows, 'the long title was measured in both sidebar states').toHaveLength(2);
    for (const row of baselines) {
      expect(row.label.text, `${row.state}: the label reads the placeholder`).toBe('Yeo');
      expect(row.label.lines, `${row.state}: the label is one line`).toBe(1);
      expect(row.fullHxi.lines, `${row.state}: FULL HXI is one line`).toBe(1);
    }
    for (const row of longRows) {
      expect(row.label.text, `${row.state}: the label reads the long title`).toBe(LONG_TITLE);
      expect(row.label.lines, `${row.state}: the label is one line`).toBe(1);
      expect(row.fullHxi.lines, `${row.state}: FULL HXI is one line`).toBe(1);
      expect(row.label.clientWidth, `${row.state}: the label has a width`).toBeGreaterThan(0);
      for (const base of baselines) {
        const at = `${row.state} against ${base.state}`;
        expect(Math.abs(row.header.rect.height - base.header.rect.height), `${at}: the header keeps its height (${row.header.rect.height} vs ${base.header.rect.height})`).toBeLessThanOrEqual(0.5);
        expect(Math.abs(row.fullHxi.rect.height - base.fullHxi.rect.height), `${at}: FULL HXI keeps its height (${row.fullHxi.rect.height} vs ${base.fullHxi.rect.height})`).toBeLessThanOrEqual(0.5);
      }
      expect(row.toggle.scrollWidth, `${row.state}: the view toggle clips nothing (scrollWidth ${row.toggle.scrollWidth}, clientWidth ${row.toggle.clientWidth})`).toBeLessThanOrEqual(row.toggle.clientWidth);
      expect(row.label.rect.right, `${row.state}: the label (right ${row.label.rect.right}) ends at or before the toggle (left ${row.toggle.rect.left})`).toBeLessThanOrEqual(row.toggle.rect.left);
      expect(row.label.textOverflow, `${row.state}: the label is cut with an ellipsis`).toBe('ellipsis');
      expect(row.label.overflowX, `${row.state}: the label clips what overflows it`).toBe('hidden');
      if (testInfo.project.name === 'padd390') {
        expect(row.label.scrollWidth, `${row.state}: the label was really cut (scrollWidth ${row.label.scrollWidth}, clientWidth ${row.label.clientWidth})`).toBeGreaterThan(row.label.clientWidth);
      } else {
        expect(row.label.scrollWidth, `${row.state}: the label fits (scrollWidth ${row.label.scrollWidth}, clientWidth ${row.label.clientWidth})`).toBeLessThanOrEqual(row.label.clientWidth);
      }
    }
    await quartersUntouched();
  }
});

test('an id holding compact opens the full App on a desktop, with a Copy link', async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== 'c1440', 'the desktop project only');
  await page.goto('/#view=crew&agent=compact-scout');
  await expect(nav(page), 'the full App mounted').toBeVisible({ timeout: 45_000 });
  await expect.poll(() => rosterHolds(page, 'compact-scout'), { message: 'the roster holds compact-scout' }).toBe(true);

  const scout = room(page, 'Scout');
  await expect(scout).toBeVisible();
  await expect(page.getByTestId('compact-conversation')).toHaveCount(0);
  await expect(page.getByTestId('mobile-shell')).toHaveCount(0);
  await expect(scout.getByRole('button', { name: 'Copy link to this room' })).toHaveCount(1);
});

test('#compact&view=crew&agent=desktop-scout stays Compact', async ({ page }, testInfo) => {
  test.skip(isPadd(testInfo), 'the Compact projects only');
  await openShell(page, '#compact&view=crew&agent=desktop-scout', 'compact');
  await expect(conversationOf(page, 'compact')).toHaveAttribute('data-agent-id', 'desktop-scout');
});
