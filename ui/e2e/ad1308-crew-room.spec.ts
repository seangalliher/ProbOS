import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  mkAgent, installIssue1369Isolation,
  type AgentFixture, type Issue1369IsolationEvidence, type Issue1369IsolationOptions,
} from './_helpers';

/* AD-1308 slice 1: what only a real browser can show about the crew room as a destination.
 *
 * jsdom has no real focus, no layout and no booted page, so the claims the unit tests cannot make are made
 * here: the palette opens a room and takes focus into its composer, a keyboard close returns focus to the
 * command bar, the `#view=crew&agent=` link opens the room only once the roster has arrived and opens nothing
 * for an unknown agent, the open room fits the window, and `#view=agents` still opens the roster. The orb is
 * not driven here: the issue-1369 spec's canvas-picking cases (conversation-viewport.spec.ts) click a real orb
 * by pixel analysis and assert the room opens.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs: it answers a request from an exact
 * `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives `/ws/events`
 * a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything else.
 * Each test ends with `escapedHttp` and `escapedSockets` empty: no response came from a request the helper did
 * not admit and no frame arrived on a socket it did not route, not that no asset traffic or accepted socket
 * exists. Run only with playwright.ad1308.config.ts (port 5195, no proxy).
 *
 * A `beforeAll` warm-up loads the app once, with no backend, and waits for Vite to publish its optimized
 * dependencies: the helper denies a dependency file not yet on disk, which fails a cold tree's first test. */

const generation = '13080000000000000000000000000001';
const alpha = mkAgent('alpha', 'Alpha', 'science');
// In the roster so that the palette's crew list is shown to leave a non-crew agent out.
const relay: AgentFixture = { ...mkAgent('relay', 'Relay'), agentType: 'utility', pool: 'utility', isCrew: false };
const telemetry: { profile: unknown } = JSON.parse(
  readFileSync(new URL('./fixtures/issue1370-telemetry.json', import.meta.url), 'utf8'),
);

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
  activeProfileAgent: string | null;
}

interface AppWindow extends Window {
  __store: { getState: () => AppState };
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
  if (!baseURL) throw new Error('The isolated ad1308 config must supply baseURL');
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

// Exact keys only: the reads the room, the roster and the page make in a run. An empty hearing state and no
// active game are valid answers that render nothing; a denied read of either would put a problem panel over
// the page and the open room.
function fixtures(): Issue1369IsolationOptions['fixtures'] {
  const answer = (body: unknown) => () => body;
  return new Map<string, () => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    [`GET /api/agent/${alpha.id}/profile`, answer(telemetry.profile)],
    [`GET /api/agent/${alpha.id}/chat/history`, answer({ memories: [] })],
    ['GET /api/hearing/state', answer({ agents: [], input: null })],
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/ontology/crew-manifest', answer({
      manifest: [{
        agent_type: 'crew', callsign: 'Alpha', department: 'science', post: 'Science Officer',
        rank: 'ensign', trust_score: 0.5, agent_id: alpha.id,
      }],
    })],
  ]);
}

async function attachJson(testInfo: TestInfo, name: string, value: unknown): Promise<void> {
  const file = testInfo.outputPath(`${name}.json`);
  writeFileSync(file, JSON.stringify(value, null, 2));
  await testInfo.attach(name, { path: file, contentType: 'application/json' });
}

let isolation: Issue1369IsolationEvidence;

// `page` is requested first so its blank document exists before the init scripts are registered:
// they read localStorage, which a blank document denies.
test.beforeEach(async ({ page: _page, context, baseURL }) => {
  if (!baseURL) throw new Error('The isolated ad1308 config must supply baseURL');
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [alpha, relay], generation, assetPaths, fixtures: fixtures(),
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

async function openApp(page: Page, hash = '#desktop'): Promise<void> {
  await page.goto(`/${hash}`);
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
}

const rosterHolds = (page: Page, agentId: string) => page.evaluate(
  id => (window as unknown as AppWindow).__store.getState().agents.has(id), agentId,
);
const activeProfileAgent = (page: Page) => page.evaluate(
  () => (window as unknown as AppWindow).__store.getState().activeProfileAgent,
);
const nextFrame = (page: Page) => page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => resolve())));

const room = (page: Page): Locator => page.getByRole('region', { name: 'Alpha', exact: true });
const composer = (page: Page): Locator => page.locator('input[placeholder="Message..."]');
const commandBar = (page: Page): Locator => page.locator('input[placeholder="Ask ProbOS..."]');

// The palette lists crew only from the roster, so the roster must have arrived before it is opened.
async function openCommandBar(page: Page): Promise<Locator> {
  await openApp(page);
  await expect.poll(() => rosterHolds(page, 'alpha')).toBe(true);
  await page.getByText('Ask ProbOS...', { exact: true }).click();
  await expect(commandBar(page)).toBeFocused();
  return commandBar(page);
}

test('the palette opens a crew room, focus moves in, and keyboard close returns to the command bar', async ({ page }) => {
  const bar = await openCommandBar(page);
  const palette = page.getByRole('listbox', { name: 'Bridge commands' });
  const options = palette.getByRole('option');

  // A bare `>` lists every launch: the stations first, then the crew, and the crew only.
  await bar.pressSequentially('>');
  await expect(palette).toBeVisible();
  const rows = await options.evaluateAll(items => items.map(item => {
    const spans = item.querySelectorAll<HTMLElement>('span');
    return { label: spans[0].innerText, station: spans[spans.length - 1].innerText };
  }));
  expect(rows.length).toBeGreaterThan(1);
  expect(rows.at(-1)).toEqual({ label: 'Alpha', station: 'CREW' });
  expect(rows.slice(0, -1).map(row => row.station)).not.toContain('CREW');
  expect(await rosterHolds(page, 'relay'), 'the utility agent is in the roster').toBe(true);
  expect(rows.map(row => row.label)).not.toContain('Relay');

  await bar.pressSequentially('alp');
  const alphaOption = palette.getByRole('option', { name: /^Alpha/ });
  await expect(alphaOption).toHaveCount(1);
  await expect(alphaOption.locator('span').last()).toHaveText('CREW', { useInnerText: true });
  await bar.press('Enter');

  await expect(room(page)).toBeVisible();
  await expect(composer(page)).toBeFocused();
  expect(await activeProfileAgent(page)).toBe('alpha');

  // AD-1308 S2a: Escape also closes the room (S2-D6); this test closes it from the Close control.
  await page.getByRole('button', { name: 'Close profile', exact: true }).focus();
  await page.keyboard.press('Enter');
  await expect(room(page)).toHaveCount(0);
  await expect(commandBar(page)).toBeFocused();
  expect(await activeProfileAgent(page)).toBeNull();
});

test('the deep link opens the room after the roster arrives', async ({ page }) => {
  await openApp(page, '#desktop&view=crew&agent=alpha');
  await expect(room(page)).toBeVisible();
  expect(await activeProfileAgent(page)).toBe('alpha');
  await expect(composer(page)).toBeFocused();
});

// The same boot with `agent=alpha` (the test above) is the control: it opens the room.
test('a deep link to an unknown agent opens nothing', async ({ page }) => {
  await openApp(page, '#desktop&view=crew&agent=nobody');
  await expect.poll(() => rosterHolds(page, 'alpha')).toBe(true);
  await nextFrame(page);
  await expect(page.getByRole('region', { name: /^(?:Alpha|nobody)$/ })).toHaveCount(0);
  expect(await activeProfileAgent(page)).toBeNull();
});

test('the opened room stays inside the viewport and Escape in the composer closes it', async ({ page }, testInfo) => {
  const bar = await openCommandBar(page);
  await bar.pressSequentially('>alp');
  await bar.press('Enter');
  await expect(room(page)).toBeVisible();
  await expect(composer(page)).toBeFocused();

  const measured = await room(page).evaluate(element => {
    const { left, top, right, bottom, width, height } = element.getBoundingClientRect();
    return { rect: { left, top, right, bottom, width, height }, viewport: { width: innerWidth, height: innerHeight } };
  });
  await attachJson(testInfo, 'room-bounds', measured);
  await page.screenshot({
    path: fileURLToPath(new URL(`../test-results/ad1308/crew-room-${testInfo.project.name}.png`, import.meta.url)),
  });
  const tolerance = 0.5;
  expect(measured.rect.width, 'the room has no width').toBeGreaterThan(0);
  expect(measured.rect.height, 'the room has no height').toBeGreaterThan(0);
  expect(measured.rect.left).toBeGreaterThanOrEqual(-tolerance);
  expect(measured.rect.top).toBeGreaterThanOrEqual(-tolerance);
  expect(measured.rect.right).toBeLessThanOrEqual(measured.viewport.width + tolerance);
  expect(measured.rect.bottom).toBeLessThanOrEqual(measured.viewport.height + tolerance);

  // AD-1308 S2a (S2-D6): F18 settled; Escape closes the room unless an inner layer took it.
  // Escape must land in the composer for the close to mean anything.
  await expect(composer(page)).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(room(page)).toHaveCount(0);
  expect(await activeProfileAgent(page)).toBeNull();
});

test('the legacy #view=agents link still opens the roster', async ({ page }) => {
  await openApp(page, '#desktop&view=agents');
  await expect(page.getByText("SHIP'S COMPLEMENT", { exact: true })).toBeVisible();
  await expect(page.getByText('Alpha', { exact: true })).toBeVisible();
  await expect.poll(() => rosterHolds(page, 'alpha')).toBe(true);
  await nextFrame(page);
  await expect(room(page)).toHaveCount(0);
  expect(await activeProfileAgent(page)).toBeNull();
});
