import { test, expect, type Browser, type Locator, type Page, type Request, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { EZRI, KIRA, installIssue1369Isolation, type Issue1369IsolationEvidence } from './_helpers';

/* BF-1010 slice 2 (#1896), M2: what only a real browser can show about the Bridge's fault close.
 *
 * Dismiss and Mark repaired are `pending` while the order is in flight (focusable, `aria-busy`, never natively disabled, AD-1202 1b). When the
 * answer arrives, focus goes to the next fault's disclosure, else the previous, else Refresh while faults remain on other pages, else the Bridge
 * heading (the Faults section unmounts at the re-read an empty list brings). B1 dismisses the second of three faults; B2 marks the only fault
 * repaired. Vitest holds the same two scenarios in jsdom (BridgeFaults.resolution.bf1010.test.tsx, T2 and T3); this spec measures them in Chromium,
 * where focus is the browser's own.
 *
 * Each case expands its fault, types a reason, focuses the button and presses Enter, holds the resolution POST at the fixture, samples
 * `document.activeElement` after a double requestAnimationFrame (three samples over at least 250 ms), releases the POST, and samples where focus
 * lands and where it is once the list has been re-read. The hard assertions (made with `expect.soft`, so a failing one does not stop the walk
 * before its release): every hold sample (and that the POST was still held after the last one), the landing, the final focus, one resolution
 * POST per case, and the POST body. Report-only (an annotation and a file beside the test's output): the Chromium version, the focusout
 * events inside the faults list by phase (press, hold, release), and the pressed button's disabled, aria-disabled and aria-busy during the hold.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see bf1064-pending-focus.spec.ts, whose setup is copied here): it
 * answers a request from an exact `METHOD path?search` fixture or passes an enumerated app asset to the Vite server, gives `/ws/events` a
 * synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything else. The held request is an async
 * fixture of that map (never `page.route`, whose answers escape the helper's `allowedRequests`). Each test ends with `escapedHttp`,
 * `escapedSockets`, `browserErrors` and `deniedHttp` empty, no write request other than a resolution delivered or denied, and the request that
 * anchors the test delivered. Run only with playwright.bf1010s2.config.ts (port 5227, no proxy). The spec runs against Vite's development
 * modules, not a production build. */

const generation = '18960000000000000000000000000001';

// The reason as typed (with the blanks a person leaves) and as the order carries it.
const REASON = '  caller input  ';
const REASON_SENT = 'caller input';
// Three samples: the first right after the POST reached the fixture, the others after these pauses (at least 250 ms from the first to the last).
const HOLD_PAUSES_MS = [0, 125, 125];
const HOLD_DWELL_MS = HOLD_PAUSES_MS.reduce((total, pause) => total + pause, 0);

interface AppWindow extends Window {
  __store: { getState: () => { connected: boolean; agents: Map<string, unknown> } };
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
  if (!baseURL) throw new Error('The isolated bf1010s2 config must supply baseURL');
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

const emptyHearing = { agents: [], input: null };

const LIST = 'GET /api/faults?limit=50&offset=0';
const QUEUE = 'GET /api/capability-requests/actionable';
const resolutionKey = (id: string): string => `POST /api/faults/${id}/resolution`;

// GET /api/config, which the app reads when it mounts: a snapshot with no sections is a valid answer (isConfigSnapshot).
const configSnapshot = {
  config: { system: { name: 'Fixture', version: '0.0.0', log_level: 'INFO' } },
  secret_present: {}, sections: [], domain_counts: {}, domain_order: [], section_count: 0,
  config_path: 'fixture.yaml', uptime_seconds: 1, csrf_token: 'fixture',
};

// `0000000000a<n>` and `aaaa...<n>` are exact for n below 10; the page's validSummary requires 12 and 64 hex characters.
const faultRow = (n: number) => ({
  id: `0000000000a${n}`.slice(-12), signature: `${'a'.repeat(63)}${n}`.slice(-64), tool_id: 'run_python',
  summary: `Behavior failure ${n}`, status: 'open', occurrences: '2', first_seen_at: 1000, last_seen_at: 1000,
  issue: null, issue_lookup_available: true,
});
type FaultRow = ReturnType<typeof faultRow>;
const faultDetail = (row: FaultRow) => ({
  fault: {
    ...row, error_text: `${row.summary}: the call failed`, attempted: 'Run the requested Python code', recorded_agent_id: 'counselor-ezri',
    thread_id: 'owned-thread', work_item_id: null, observed_as: '', trace_summary: '1 tool calls, 1 failed.', trace_available: true,
    clipped_fields: [],
  },
});
const FAULT_NUMBERS = [1, 2, 3];

interface Deferred<T> { promise: Promise<T>; resolve: (value: T) => void }

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(settle => { resolve = settle; });
  return { promise, resolve };
}

// What the fixtures answer, reset by beforeEach: the open faults the list read returns (a case sets them before it opens the app), the
// promise a resolution POST waits for (the case settles it), and how many resolution POSTs reached the fixture.
let rows: FaultRow[];
let resolutionGate: Deferred<void>;
let resolutionArrivals: number;

// The route's 200 for a closed fault (validResolution): the same id and status, a resolution text and a time. The fault leaves the list
// the moment the order is answered, so the re-read that follows no longer lists it.
const resolutionAnswer = (id: string) => async (request: Request): Promise<unknown> => {
  resolutionArrivals += 1;
  const { status, reason } = request.postDataJSON() as { status: string; reason: string };
  await resolutionGate.promise;
  rows = rows.filter(row => row.id !== id);
  return { id, status, resolution: `Captain: ${reason}`, resolved_at: 1_789_437_100 };
};

// Exact keys only: the reads the app and the Bridge make when a test opens the Bridge (first-load entries of bf1064-pending-focus.spec.ts; its
// other entries are not read by these journeys, and a read without a fixture is denied and fails the test) and this spec's own: the list, each
// fault's detail and each fault's resolution.
function fixtures(): Map<string, (request: Request) => unknown> {
  const answer = (body: unknown) => () => body;
  const faultEntries = FAULT_NUMBERS.flatMap((n): [string, (request: Request) => unknown][] => {
    const row = faultRow(n);
    return [[`GET /api/faults/${row.id}`, answer(faultDetail(row))], [resolutionKey(row.id), resolutionAnswer(row.id)]];
  });
  return new Map<string, (request: Request) => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    ['GET /api/hearing/state', answer(emptyHearing)],
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/build/queue', answer({ status: 'ok', items: [], active_count: 0 })],
    [QUEUE, answer({ view: 'actionable', requests: [] })],
    ['GET /api/skill-requests?status=pending', answer({ requests: [] })],
    [LIST, () => ({ faults: rows, total: rows.length, limit: 50, offset: 0 })],
    ...faultEntries,
    ['GET /api/wardroom/dms', answer([])],
    ['GET /api/system/extensions', answer({ commercial_loaded: false, providers: [], hooks: [], pre_intent_auth_hooks: [] })],
    ['GET /api/perception/budget', answer({
      session_id: 'fixture', calls_this_session: {}, calls_today: {}, total_session: 0, total_today: 0,
      session_ceiling_estimate: 0, next_allowed_in_seconds: 0, consumer_wired: false,
    })],
    ['GET /api/config', answer(configSnapshot)],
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
// The request that shows the running test reached the fixtured server; each test sets it first.
let anchor: string;

// `page` is requested first so its blank document exists before the init scripts are registered:
// they read localStorage, which a blank document denies.
test.beforeEach(async ({ page: _page, context, baseURL }) => {
  if (!baseURL) throw new Error('The isolated bf1010s2 config must supply baseURL');
  rows = [];
  resolutionGate = deferred<void>();
  resolutionArrivals = 0;
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [EZRI, KIRA], generation, assetPaths, fixtures: fixtures(),
  });
  // The welcome card covers the whole window on a first visit; every test starts as a returning user.
  await context.addInitScript(() => localStorage.setItem('hxi_seen_intro', 'true'));
});

const WRITE_REQUEST = /^(POST|PUT|PATCH|DELETE) /;
const RESOLUTION_REQUEST = /^POST \/api\/faults\/[0-9a-f]{12}\/resolution$/;

test.afterEach(async ({}, testInfo) => {
  // A request still held at a fixture is answered before the context closes.
  resolutionGate.resolve();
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
  expect(denied, 'no read was denied: every read the journey made has a fixture').toEqual([]);
  // A check over an empty record proves nothing: the journey reached the fixtured server before the record is read.
  expect(delivered, `the journey reached the fixtured server at ${anchor}`).toContain(anchor);
  expect(
    [...delivered, ...denied].filter(key => WRITE_REQUEST.test(key) && !RESOLUTION_REQUEST.test(key)),
    'no write request other than a resolution was delivered or denied',
  ).toEqual([]);
});

const resolutionDeliveries = () => isolation.deliveries.filter(delivery => RESOLUTION_REQUEST.test(delivery.key));

const rosterHolds = (page: Page, agentId: string) => page.evaluate(
  id => (window as unknown as AppWindow).__store.getState().agents.has(id), agentId,
);

const launcher = (page: Page): Locator => page.locator('#bridge-launcher');
const bridge = (page: Page): Locator => page.locator('#bridge-panel');
const faultList = (page: Page): Locator => page.getByTestId('bridge-faults');
const articles = (page: Page): Locator => faultList(page).locator('article[data-fault-id]');

async function openApp(page: Page): Promise<void> {
  await page.goto('/#desktop');
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  await expect.poll(() => rosterHolds(page, EZRI.id)).toBe(true);
}

// The Bridge opened from its launcher, with the Faults section listing the open faults.
async function openFaults(page: Page, count: number): Promise<void> {
  await openApp(page);
  await launcher(page).focus();
  await expect(launcher(page)).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(bridge(page), 'the Bridge is open').not.toHaveAttribute('inert');
  await expect(articles(page), 'the Faults section lists the open faults').toHaveCount(count);
}

// A double requestAnimationFrame (a rendering update has run since the request reached the fixture), then the element that holds focus:
// its aria-label, else its trimmed text, else its tag name. A pause first, when given.
const sampleFocus = (page: Page, pauseMs = 0): Promise<string> => page.evaluate(
  pause => new Promise<string>(resolve => {
    const read = (): void => {
      const active = document.activeElement;
      resolve(active?.getAttribute('aria-label') || active?.textContent?.trim() || active?.tagName || 'none');
    };
    const frames = (): void => { requestAnimationFrame(() => requestAnimationFrame(read)); };
    if (pause > 0) setTimeout(frames, pause); else frames();
  }),
  pauseMs,
);

interface FocusOut { phase: string; target: string; to: string | null }

// Records the focusout events whose target lies inside the faults list, each tagged with the phase the test is in.
const recordFocusOut = (page: Page): Promise<void> => page.evaluate(() => {
  const state = { phase: 'press', events: [] as FocusOut[] };
  (window as unknown as { __bf1010s2: typeof state }).__bf1010s2 = state;
  const describe = (node: EventTarget | null): string | null => (
    node instanceof Element ? node.getAttribute('aria-label') || node.textContent?.trim() || node.tagName : null
  );
  document.addEventListener('focusout', event => {
    const { target } = event;
    if (target instanceof Element && target.closest('[data-testid="bridge-faults"]')) {
      state.events.push({ phase: state.phase, target: describe(target) ?? 'none', to: describe(event.relatedTarget) });
    }
  }, true);
});

const setPhase = (page: Page, phase: string): Promise<void> => page.evaluate(
  name => { (window as unknown as { __bf1010s2: { phase: string } }).__bf1010s2.phase = name; }, phase,
);

const readFocusOut = (page: Page): Promise<FocusOut[]> => page.evaluate(
  () => (window as unknown as { __bf1010s2: { events: FocusOut[] } }).__bf1010s2.events,
);

interface Attributes { disabled: boolean; ariaDisabled: string | null; ariaBusy: string | null }

// The focusout events by phase: press (from the key press until the held POST reached the fixture), hold and release.
const byPhase = (events: FocusOut[]): Record<string, unknown> => ({
  press: events.filter(event => event.phase === 'press').length,
  hold: events.filter(event => event.phase === 'hold').length,
  release: events.filter(event => event.phase === 'release').length,
  events,
});

const attributesOf = (target: Locator): Promise<Attributes> => target.evaluate(element => ({
  disabled: (element as HTMLButtonElement).disabled,
  ariaDisabled: element.getAttribute('aria-disabled'),
  ariaBusy: element.getAttribute('aria-busy'),
}));

// The hold samples (the first right after the POST reached the fixture) and the pressed button's attributes between the first and the second.
async function sampleHold(
  page: Page, pressed: Locator,
): Promise<{ hold: string[]; attributes: Attributes; elapsedMs: number }> {
  const started = Date.now();
  const hold = [await sampleFocus(page, HOLD_PAUSES_MS[0])];
  const attributes = await attributesOf(pressed);
  for (const pause of HOLD_PAUSES_MS.slice(1)) hold.push(await sampleFocus(page, pause));
  return { hold, attributes, elapsedMs: Date.now() - started };
}

// The first sample after the release that is no longer the pressed button: the answer reaches the page after the release.
async function landingAfterRelease(page: Page, name: string, pressed: string): Promise<string> {
  let landing = pressed;
  await expect.poll(
    async () => { landing = await sampleFocus(page); return landing; },
    { message: `${name}: focus left the pressed button after the release` },
  ).not.toBe(pressed);
  return landing;
}

// One report line per test, and its file beside the test's output.
async function publish(testInfo: TestInfo, browser: Browser, name: string, measurement: Record<string, unknown>): Promise<void> {
  const chromium = browser.version();
  await reportOnly(testInfo, 'chromium-version', chromium);
  await attachJson(testInfo, 'measurement', { chromium, ...measurement });
  console.log(`BF1010S2 ${name} ${JSON.stringify({ chromium, ...measurement })}`);
}

interface Leg {
  name: string;
  fault: FaultRow;
  pressed: string;
  status: 'dismissed' | 'repaired';
  target: string;
  settled: () => Promise<void>;
}

// Expand the fault, type the reason, focus the button, press Enter, hold the resolution POST at the fixture and sample focus, release it,
// sample where focus lands, wait until the list has been re-read and sample again. The hard assertions are soft: the walk reaches its release.
async function walk(page: Page, browser: Browser, testInfo: TestInfo, leg: Leg): Promise<void> {
  const article = faultList(page).locator(`article[data-fault-id="${leg.fault.id}"]`);
  const disclosure = article.getByRole('button', { name: leg.fault.summary, exact: true });
  await disclosure.focus();
  await expect(disclosure, `${leg.name}: the disclosure holds focus`).toBeFocused();
  await page.keyboard.press('Enter');
  const actions = article.getByRole('group', { name: 'Close this fault' });
  await expect(actions, `${leg.name}: the actions appear once the evidence is loaded`).toBeVisible();
  await actions.getByRole('textbox', { name: 'Reason for closing this fault' }).fill(REASON);
  const pressed = actions.getByRole('button', { name: leg.pressed, exact: true });
  await expect(pressed, `${leg.name}: the button is idle before it is pressed`).toBeEnabled();
  await pressed.focus();
  await expect(pressed, `${leg.name}: the button holds focus before it is pressed`).toBeFocused();
  await recordFocusOut(page);
  await page.keyboard.press('Enter');
  await expect.poll(() => resolutionArrivals, { message: `${leg.name}: the resolution POST reached the fixture` }).toBe(1);
  await setPhase(page, 'hold');
  const { hold, attributes, elapsedMs } = await sampleHold(page, pressed);
  const answeredDuringHold = resolutionDeliveries().length;
  await setPhase(page, 'release');
  resolutionGate.resolve();
  const landing = await landingAfterRelease(page, leg.name, leg.pressed);
  await leg.settled();
  const finalFocus = await sampleFocus(page);
  await expect.poll(() => resolutionDeliveries().length, { message: `${leg.name}: the resolution POST was answered` }).toBe(1);
  const focusout = await readFocusOut(page);
  expect.soft(hold, `FOCUS ${leg.name} hold: every sample is the pressed button`).toEqual(hold.map(() => leg.pressed));
  expect.soft(hold.length, `FOCUS ${leg.name} hold: at least three samples`).toBeGreaterThanOrEqual(3);
  expect.soft(answeredDuringHold, `FOCUS ${leg.name} hold: the POST was still held after the last sample`).toBe(0);
  expect.soft(elapsedMs, `FOCUS ${leg.name} hold: the samples span at least ${HOLD_DWELL_MS} ms`).toBeGreaterThanOrEqual(HOLD_DWELL_MS);
  expect.soft(landing, `FOCUS ${leg.name} release: focus lands on its target`).toBe(leg.target);
  expect.soft(finalFocus, `FOCUS ${leg.name} settled: focus is unchanged once the list has been re-read`).toBe(leg.target);
  expect.soft(resolutionArrivals, `ORDER ${leg.name}: one resolution POST reached the fixture`).toBe(1);
  expect.soft(
    resolutionDeliveries().map(delivery => [delivery.key, delivery.body]),
    `ORDER ${leg.name}: one resolution POST was answered, with the trimmed reason`,
  ).toEqual([[resolutionKey(leg.fault.id), { status: leg.status, reason: REASON_SENT }]]);
  await reportOnly(testInfo, 'focusout in the faults list by phase', JSON.stringify(byPhase(focusout)));
  await reportOnly(testInfo, 'pressed button attributes during the hold', JSON.stringify(attributes));
  await publish(testInfo, browser, leg.name, {
    pressed: leg.pressed, status: leg.status, hold, elapsedMs, answeredDuringHold, attributes, landing, target: leg.target, finalFocus, focusout,
    resolutionPosts: resolutionArrivals,
  });
}

test('B1 Bridge Faults: a keyboard press of Dismiss keeps focus while the resolution POST is held, and focus lands on the next fault', async ({ page, browser }, testInfo) => {
  rows = FAULT_NUMBERS.map(faultRow);
  const fault = rows[1];
  anchor = resolutionKey(fault.id);
  await openFaults(page, 3);
  await walk(page, browser, testInfo, {
    name: 'B1', fault, pressed: 'Dismiss: not a fault', status: 'dismissed', target: 'Behavior failure 3',
    settled: () => expect(articles(page), 'B1: the closed fault left the list').toHaveCount(2),
  });
});

test('B2 Bridge Faults: a keyboard press of Mark repaired on the only fault keeps focus while the POST is held, and focus lands on the Bridge heading', async ({ page, browser }, testInfo) => {
  rows = [faultRow(1)];
  const fault = rows[0];
  anchor = resolutionKey(fault.id);
  await openFaults(page, 1);
  await walk(page, browser, testInfo, {
    name: 'B2', fault, pressed: 'Mark repaired', status: 'repaired', target: 'Bridge',
    settled: () => expect(faultList(page), 'B2: the Faults section is gone').toHaveCount(0),
  });
});
