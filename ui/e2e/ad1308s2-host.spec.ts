import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  mkAgent, installIssue1369Isolation,
  type AgentFixture, type Issue1369IsolationEvidence, type Issue1369IsolationOptions,
} from './_helpers';

/* AD-1308 slice 2a: what only a real browser can show about "one place at a time".
 *
 * jsdom has no layout, no real focus, no booted page and no address bar, so the claims the unit tests cannot
 * make are made here: opening a room closes the roster, Escape closes the room and focus lands on the
 * Conversations pill, the Bridge stays beside a room at 800 px and above and closes below (the real window
 * width, at 390, 768, 1440 and 1920), the address follows the room, a stale link in the address bar clears itself on
 * a fresh load, a link typed into the address bar opens the room, and Copy link writes the room's address to
 * the real clipboard.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308-crew-room.spec.ts): it answers
 * a request from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite
 * server, gives `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame,
 * and denies everything else. Each test ends with `escapedHttp`, `escapedSockets` and `browserErrors` empty.
 * Run only with playwright.ad1308s2.config.ts (port 5191, no proxy).
 *
 * A `beforeAll` warm-up loads the app once, with no backend, and waits for Vite to publish its optimized
 * dependencies: the helper denies a dependency file not yet on disk, which fails a cold tree's first test. */

const generation = '13080000000000000002000000000001';
const alpha = mkAgent('alpha', 'Alpha', 'science');
const beta = mkAgent('beta', 'Beta');
const relay: AgentFixture = { ...mkAgent('relay', 'Relay'), agentType: 'utility', pool: 'utility', isCrew: false };
const telemetry: { profile: Record<string, unknown> } = JSON.parse(
  readFileSync(new URL('./fixtures/issue1370-telemetry.json', import.meta.url), 'utf8'),
);
const betaProfile = { ...telemetry.profile, id: beta.id, callsign: 'Beta', displayName: 'Beta' };

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
  activeProfileAgent: string | null;
  openCrewManifest: () => void;
}

interface AppWindow extends Window {
  __store: { getState: () => AppState };
  __m4marker?: number;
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
  if (!baseURL) throw new Error('The isolated ad1308s2 config must supply baseURL');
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

// Exact keys only. An empty hearing state and no active game are valid answers that render nothing; a denied
// read of either would put a problem panel over the page and the open room.
function fixtures(): Issue1369IsolationOptions['fixtures'] {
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
  if (!baseURL) throw new Error('The isolated ad1308s2 config must supply baseURL');
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [alpha, beta, relay], generation, assetPaths, fixtures: fixtures(),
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
const activeProfileAgent = (page: Page) => page.evaluate(
  () => (window as unknown as AppWindow).__store.getState().activeProfileAgent,
);
const locationHash = (page: Page) => page.evaluate(() => location.hash);

const room = (page: Page, callsign = 'Alpha'): Locator => page.getByRole('region', { name: callsign, exact: true });
const composer = (page: Page): Locator => page.locator('input[placeholder="Message..."]');
const commandBar = (page: Page): Locator => page.locator('input[placeholder="Ask ProbOS..."]');
const rosterHeading = (page: Page): Locator => page.getByText("SHIP'S COMPLEMENT", { exact: true });
const bridgePanel = (page: Page): Locator => page.locator('#bridge-panel');
const conversations = (page: Page): Locator => page.locator('#hxi-conversations');

async function openAppWithRoster(page: Page): Promise<void> {
  await page.goto('/#desktop');
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  await expect.poll(() => rosterHolds(page, 'alpha')).toBe(true);
}

// The palette lists crew only from the roster, so the roster must have arrived before it is opened.
async function openAlphaByPalette(page: Page): Promise<void> {
  await expect(room(page)).toHaveCount(0);
  // The bar stays open after a room closes, so it is opened only when it is not there.
  if (await commandBar(page).isVisible()) await commandBar(page).click();
  else await page.getByText('Ask ProbOS...', { exact: true }).click();
  await expect(commandBar(page)).toBeFocused();
  await expect(commandBar(page)).toHaveValue('');
  await commandBar(page).pressSequentially('>alp');
  await commandBar(page).press('Enter');
  await expect(room(page)).toBeVisible();
  await expect(composer(page)).toBeFocused();
}

const screenshotPath = (testInfo: TestInfo, name: string) =>
  fileURLToPath(new URL(`../test-results/ad1308s2/${name}-${testInfo.project.name}.png`, import.meta.url));

test('opening a room closes the roster; Escape closes the room and focus returns to Conversations', async ({ page }, testInfo) => {
  await openAppWithRoster(page);
  await page.evaluate(() => (window as unknown as AppWindow).__store.getState().openCrewManifest());
  await expect(rosterHeading(page)).toBeVisible();
  await expect(room(page)).toHaveCount(0);

  const roster = rosterHeading(page).locator('../..');
  await roster.getByText('Alpha', { exact: true }).click();
  await expect(room(page)).toBeVisible();
  await expect(rosterHeading(page)).toHaveCount(0);
  await expect(composer(page)).toBeFocused();
  expect(await activeProfileAgent(page)).toBe('alpha');
  await page.screenshot({ path: screenshotPath(testInfo, 'roster-to-room') });

  await page.keyboard.press('Escape');
  await expect(room(page)).toHaveCount(0);
  await expect(conversations(page)).toBeFocused();
  expect(await activeProfileAgent(page)).toBeNull();
});

test('the Bridge stays beside a room at 800 px and above, and closes below', async ({ page }, testInfo) => {
  await openAppWithRoster(page);
  const launcher = page.getByRole('button', { name: /^BRIDGE(?: \(\d+\))?$/ });
  await launcher.click();
  await expect(launcher).toHaveAttribute('aria-expanded', 'true');
  await expect(bridgePanel(page)).not.toHaveAttribute('inert');
  await expect(room(page)).toHaveCount(0);

  // At 390 px the open Bridge covers the command bar, so the launch is typed with focus outside any input:
  // the page routes a printable key to the command bar (App.tsx global keydown).
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
  await page.keyboard.press('>');
  await expect(commandBar(page)).toBeFocused();
  await expect(commandBar(page)).toHaveValue('>');
  await commandBar(page).pressSequentially('alp');
  await expect(commandBar(page)).toHaveValue('>alp');
  await commandBar(page).press('Enter');
  await expect(room(page)).toBeVisible();
  await page.screenshot({ path: screenshotPath(testInfo, 'bridge-and-room') });

  const width = page.viewportSize()?.width ?? 0;
  expect(width).toBeGreaterThan(0);
  if (width < 800) {
    await expect(bridgePanel(page)).toHaveAttribute('inert', '');
    await expect(launcher).toHaveAttribute('aria-expanded', 'false');
  } else {
    await expect(bridgePanel(page)).not.toHaveAttribute('inert');
    await expect(launcher).toHaveAttribute('aria-expanded', 'true');
    if (testInfo.project.name === 'w1440') {
      // The host reads the width when a room opens, not once at install: narrow the window with the Bridge open.
      await page.setViewportSize({ width: 700, height: 1000 });
      await expect(bridgePanel(page)).not.toHaveAttribute('inert');
      // The first launch left the bar open, so it is focused directly (a key outside an input only opens a closed bar).
      await commandBar(page).focus();
      await expect(commandBar(page)).toBeFocused();
      await commandBar(page).pressSequentially('>bet');
      await expect(commandBar(page)).toHaveValue('>bet');
      await commandBar(page).press('Enter');
      await expect(room(page, 'Beta')).toBeVisible();
      await expect(bridgePanel(page)).toHaveAttribute('inert', '');
    }
  }
});

test('Escape in the composer closes the room; the draft survives', async ({ page }) => {
  await openAppWithRoster(page);
  await openAlphaByPalette(page);
  await composer(page).fill('draft one');
  await expect(composer(page)).toHaveValue('draft one');
  await expect(composer(page)).toBeFocused();

  await page.keyboard.press('Escape');
  await expect(room(page)).toHaveCount(0);
  expect(await activeProfileAgent(page)).toBeNull();

  await openAlphaByPalette(page);
  await expect(composer(page)).toHaveValue('draft one');
});

test('the address follows the room and a stale link clears itself', async ({ page }) => {
  await openAppWithRoster(page);
  expect(await locationHash(page)).toBe('#desktop');
  await openAlphaByPalette(page);
  await expect.poll(() => locationHash(page)).toBe('#desktop&view=crew&agent=alpha');
  await page.keyboard.press('Escape');
  await expect(room(page)).toHaveCount(0);
  await expect.poll(() => locationHash(page)).toBe('#desktop');

  // A same-document fragment change would reach the hashchange reader, not the boot application of the link:
  // the stale link is put in the address bar without an event and the page is reloaded, and the marker proves
  // that a fresh document loaded.
  await page.evaluate(() => {
    (window as unknown as AppWindow).__m4marker = 1;
    history.replaceState(null, '', '/#desktop&view=crew&agent=nobody');
  });
  expect(await page.evaluate(() => (window as unknown as AppWindow).__m4marker)).toBe(1);
  expect(await locationHash(page)).toBe('#desktop&view=crew&agent=nobody');
  await page.reload();
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  expect(await page.evaluate(() => (window as unknown as AppWindow).__m4marker), 'a fresh document loaded').toBeUndefined();
  await expect.poll(() => rosterHolds(page, 'alpha')).toBe(true);
  await expect.poll(() => locationHash(page)).toBe('#desktop');
  await expect(page.getByRole('region', { name: /^(?:Alpha|nobody)$/ })).toHaveCount(0);
  expect(await activeProfileAgent(page)).toBeNull();
});

test('a link typed into the address bar opens the room', async ({ page }) => {
  await openAppWithRoster(page);
  await expect(room(page, 'Beta')).toHaveCount(0);
  await page.evaluate(() => { location.hash = '#desktop&view=crew&agent=beta'; });
  await expect(room(page, 'Beta')).toBeVisible();
  expect(await activeProfileAgent(page)).toBe('beta');

  // The host minimizes the room when the Ward Room opens: the room leaves the screen.
  const wardRoom = page.locator('[data-testid="wardroom-panel"]:not([inert])');
  await expect(wardRoom).toHaveCount(0);
  await page.evaluate(() => { location.hash = '#desktop&view=wardroom'; });
  await expect(wardRoom).toBeVisible();
  await expect(room(page, 'Beta')).toHaveCount(0);
});

test("Copy link copies the room's address, confirmed", async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await openAppWithRoster(page);
  await openAlphaByPalette(page);
  await expect(page.getByText('Link copied', { exact: true })).toHaveCount(0);

  // A value left in the clipboard must not satisfy the final assertion.
  const sentinel = 'ad1308s2-clipboard-sentinel';
  await page.evaluate(text => navigator.clipboard.writeText(text), sentinel);
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(sentinel);
  await page.getByRole('button', { name: 'Copy link to this room' }).click();
  await expect(page.getByText('Link copied', { exact: true })).toBeVisible();
  const origin = await page.evaluate(() => location.origin);
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(`${origin}/#view=crew&agent=alpha`);
});
