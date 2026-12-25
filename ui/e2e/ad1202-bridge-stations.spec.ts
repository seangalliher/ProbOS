import { test, expect, type Locator, type Page, type Request, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { mkAgent, installIssue1369Isolation, type Issue1369IsolationEvidence } from './_helpers';
import type Wire from './fixtures/ad1207-faults.json';

// AD-1202 slice 1b browser spec for the Bridge stations.
// Run only with playwright.ad1202.config.ts (port 5193, no proxy).

const generation = '12020000000000000000000000000002';
const alpha = mkAgent('alpha', 'Alpha', 'science');
const nowSeconds = Math.floor(Date.now() / 1000);

interface AppState {
  connected: boolean;
  bridgeOpen: boolean;
  showLegend: boolean;
  notificationNavigation: { destination: unknown } | null;
}

interface AppWindow extends Window {
  __store: { getState: () => AppState; setState: (partial: Record<string, unknown>) => void };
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

const faults: typeof Wire = JSON.parse(readFileSync(new URL('./fixtures/ad1207-faults.json', import.meta.url), 'utf8'));
const fault = faults.pending.list.faults[0];

// One pending capability request, shaped as ApprovalsInBridge.test.tsx shapes it, so the Bridge keeps its
// approvals section and the page tells us when its reads have answered.
const capabilityRow = {
  id: 'cap-1',
  agent_id: 'engineering-3',
  kind: 'continue',
  target: 'continue: summarise the incident log',
  rationale: 'cut off after 3 passes',
  work_item_id: null,
  status: 'pending',
  created_at: nowSeconds,
  decided_at: null,
  decided_by: '',
  decision_reason: '',
  payload: null,
  can_retry_fulfilment: false,
};

const thread = {
  id: 'thread-1', title: 'Hull integrity review', author_callsign: 'LaForge',
  locked: false, reply_count: 3, channel_name: 'engineering',
};

// The page reads /api/config when it mounts (BF-304). A snapshot with no sections is a valid answer that shows nothing in the Bridge.
const configSnapshot = {
  config: { system: { name: 'Fixture', version: '0.0.0', log_level: 'INFO' } },
  secret_present: {}, sections: [], domain_counts: {}, domain_order: [], section_count: 0,
  config_path: 'fixture.yaml', uptime_seconds: 1, csrf_token: 'fixture',
};

// The Operations station's nine status-bucket reads: each cap plus one (store/workItemReconciliation.ts).
const workItemReads = ['draft', 'open', 'scheduled', 'in_progress', 'review', 'blocked', 'failed', 'done', 'cancelled']
  .map(status => `GET /api/work-items?status=${status}&limit=${status === 'done' || status === 'cancelled' ? 21 : 101}`);

// The context route takes 64 hex characters; a pre-clear offer 32.
const NOTIFICATION_ID = 'a'.repeat(64);
const INFO_NOTIFICATION_ID = 'c'.repeat(64);
const OFFER = 'b'.repeat(32);
const NOTIFICATION_NAME = 'Open room context: Crew session failed';
const CONTEXT_KEY = `GET /api/notifications/${NOTIFICATION_ID}/context`;
const SHUTDOWN_KEY = 'POST /api/system/shutdown';

type Fixture = (request: Request) => unknown | Promise<unknown>;

// Exact keys only. An empty hearing state and no active game are valid answers that render nothing; a denied
// read of either would put a problem panel over the open Bridge.
function baseFixtures(): Map<string, Fixture> {
  const answer = (body: unknown): Fixture => () => body;
  return new Map<string, Fixture>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    ['GET /api/capability-requests/actionable', answer({ view: 'actionable', requests: [capabilityRow] })],
    ['GET /api/skill-requests?status=pending', answer({ requests: [] })],
    ['GET /api/faults?limit=50&offset=0', answer(faults.pending.list)],
    [`GET /api/faults/${fault.id}`, answer(faults.pending.detail)],
    ['GET /api/wardroom/notifications?agent_id=captain', answer({ unread: {} })],
    ['GET /api/wardroom/dms', answer([])],
    ['GET /api/config', answer(configSnapshot)],
    ['GET /api/wardroom/activity?limit=10&sort=recent', answer({ threads: [thread] })],
    ['GET /api/system/communications/settings', answer({ dm_min_rank: 'ensign', recreation_min_rank: 'ensign' })],
    ['GET /api/system/services', answer({ services: [] })],
    ...workItemReads.map((key): [string, Fixture] => [key, answer({ work_items: [], count: 0 })]),
    ['GET /api/hearing/state', answer({ agents: [], input: null })],
    ['GET /api/recreation/active', answer({ game: null })],
  ]);
}

interface HeldRequest { method: string; contentType: string | undefined; body: unknown }

// A fixture that answers only when `release` is called. `requests` lists every request that reached it, answered or not.
function held(answer: unknown): { fixture: Fixture; requests: HeldRequest[]; release: () => void } {
  let release: () => void = () => {};
  const gate = new Promise<void>(resolve => { release = resolve; });
  const requests: HeldRequest[] = [];
  const fixture: Fixture = async request => {
    let body: unknown = null;
    try { body = request.postDataJSON(); } catch { body = request.postData(); }
    requests.push({ method: request.method(), contentType: request.headers()['content-type'], body });
    await gate;
    return answer;
  };
  return { fixture, requests, release };
}

async function attachJson(testInfo: TestInfo, name: string, value: unknown): Promise<void> {
  const file = testInfo.outputPath(`${name}.json`);
  writeFileSync(file, JSON.stringify(value, null, 2));
  await testInfo.attach(name, { path: file, contentType: 'application/json' });
}

let isolation: Issue1369IsolationEvidence;
let fixtureMap: Map<string, Fixture>;

// `page` is requested first so its blank document exists before the init scripts are registered:
// they read localStorage, which a blank document denies.
test.beforeEach(async ({ page: _page, context, baseURL }) => {
  if (!baseURL) throw new Error('The isolated ad1202 config must supply baseURL');
  fixtureMap = baseFixtures();
  isolation = await installIssue1369Isolation(context, { baseURL, agents: [alpha], generation, assetPaths, fixtures: fixtureMap });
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

async function openApp(page: Page): Promise<void> {
  await page.goto('/#desktop');
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  await expect(page.getByTestId('bridge-approval-row')).toHaveCount(1);
}

const launcher = (page: Page): Locator => page.locator('#bridge-launcher');
const bridge = (page: Page): Locator => page.locator('#bridge-panel');

const appState = (page: Page) => page.evaluate(() => {
  const { bridgeOpen, showLegend, notificationNavigation } = (window as unknown as AppWindow).__store.getState();
  // The request id inside is a symbol, which cannot leave the page.
  return { bridgeOpen, showLegend, navigation: notificationNavigation === null ? null : { destination: notificationNavigation.destination } };
});

const place = (page: Page, state: Record<string, unknown>): Promise<void> =>
  page.evaluate(partial => (window as unknown as AppWindow).__store.setState(partial), state);

const task = (overrides: Record<string, unknown> = {}) => ({
  id: 'build-7', agent_id: 'builder-1', agent_type: 'builder', department: 'engineering', type: 'build',
  title: 'Rebuild the sensor array', status: 'working',
  steps: [
    { label: 'Compile the firmware', status: 'done', started_at: nowSeconds - 60, duration_ms: 1200 },
    { label: 'Flash the array', status: 'in_progress', started_at: nowSeconds - 30, duration_ms: 0 },
  ],
  requires_action: true, action_type: 'approve_build', started_at: nowSeconds - 90, completed_at: 0,
  error: '', priority: 5, ad_number: 0, metadata: {}, step_current: 1, step_total: 2,
  ...overrides,
});

const notification = (overrides: Record<string, unknown> = {}) => ({
  id: NOTIFICATION_ID, agent_id: 'engineering_officer_0', agent_type: 'engineering_officer', department: 'engineering',
  notification_type: 'action_required', title: 'Crew session failed', detail: 'The session stopped after three passes.',
  action_url: `approval-pre-clear:${OFFER}`, created_at: nowSeconds, acknowledged: false,
  suggested_action: { label: 'Accept', intent: 'retry_start_work', params: {} },
  ...overrides,
});

async function openBridge(page: Page): Promise<void> {
  await launcher(page).click();
  await expect(bridge(page)).not.toHaveAttribute('inert');
}

// A station mounts its body, and so its controls, only while its section is expanded.
async function expandStation(page: Page, station: string): Promise<void> {
  const disclosure = bridge(page).locator(`[data-station="${station}"] button[aria-expanded]`).first();
  if (await disclosure.getAttribute('aria-expanded') === 'false') await disclosure.click();
  await expect(disclosure).toHaveAttribute('aria-expanded', 'true');
}

// Every disclosure in the panel open: the stations, the feed sections, the cards and the fault row.
async function expandAll(page: Page): Promise<void> {
  const collapsed = bridge(page).locator('button[aria-expanded="false"]');
  for (let clicks = 0; clicks < 30; clicks += 1) {
    if (await collapsed.count() === 0) return;
    await collapsed.first().click();
  }
  throw new Error('the Bridge still has collapsed disclosures after 30 clicks');
}

const screenshotPath = (testInfo: TestInfo): string =>
  fileURLToPath(new URL(`../test-results/ad1202/bridge-stations-${testInfo.project.name}.png`, import.meta.url));

interface Control {
  group: string;
  control: string;
  tag: string;
  role: string | null;
  width: number;
  height: number;
  fontFamily: string;
  fontSize: string;
  textAlign: string;
  text: string;
}

const measure = (group: string, locator: Locator): Promise<Control[]> => locator.evaluateAll((elements, name) => elements.map(element => {
  const box = element.getBoundingClientRect();
  const style = getComputedStyle(element);
  return {
    group: name,
    control: element.getAttribute('aria-label') || element.getAttribute('data-testid') || element.tagName.toLowerCase(),
    tag: element.tagName.toLowerCase(),
    role: element.getAttribute('role'),
    width: box.width,
    height: box.height,
    fontFamily: style.fontFamily,
    fontSize: style.fontSize,
    textAlign: style.textAlign,
    text: (element as HTMLElement).innerText.trim(),
  };
}), group);

// The controls this slice made or moved, each as the number of elements the Bridge must show for it.
function measuredGroups(page: Page): Array<{ name: string; locator: Locator; count: number }> {
  const panel = bridge(page);
  const shutdown = panel.getByRole('group', { name: 'Shutdown', exact: true });
  const environment = panel.getByRole('group', { name: 'Environment', exact: true });
  const button = (name: string) => panel.getByRole('button', { name, exact: true });
  return [
    { name: 'Shutdown', locator: shutdown.getByRole('button'), count: 1 },
    { name: 'Shutdown reason', locator: shutdown.getByRole('textbox', { name: 'Reason (optional)', exact: true }), count: 1 },
    { name: 'Refresh service status', locator: button('Refresh service status'), count: 1 },
    { name: 'thread lock', locator: panel.getByRole('button', { name: /^(?:Lock|Unlock) thread / }), count: 1 },
    { name: 'rank selects', locator: panel.getByRole('combobox', { name: /^Minimum rank to (?:DM|play):$/ }), count: 2 },
    { name: 'search box', locator: panel.getByRole('textbox', { name: 'Message History Search', exact: true }), count: 1 },
    { name: 'Search', locator: button('Search'), count: 1 },
    { name: 'switches', locator: environment.getByRole('switch'), count: 5 },
    { name: 'Ambient volume', locator: environment.getByRole('slider', { name: 'Ambient volume', exact: true }), count: 1 },
    { name: 'Voice', locator: environment.getByRole('combobox', { name: 'Voice', exact: true }), count: 1 },
    { name: 'task header', locator: panel.getByRole('button', { name: /Rebuild the sensor array/ }), count: 1 },
    { name: 'Approve', locator: button('Approve'), count: 1 },
    { name: 'Reject', locator: button('Reject'), count: 1 },
    { name: 'Open room context', locator: button(NOTIFICATION_NAME), count: 1 },
    { name: 'Pre-clear', locator: panel.getByTestId('notification-pre-clear'), count: 1 },
    { name: 'Mark read', locator: button('Mark read'), count: 1 },
    { name: 'Accept', locator: panel.getByTestId('notification-accept'), count: 1 },
    { name: 'Refresh fault reports', locator: button('Refresh fault reports'), count: 1 },
    { name: 'fault row', locator: button(fault.summary), count: 1 },
    { name: 'Previous faults', locator: button('Previous faults'), count: 1 },
    { name: 'Next faults', locator: button('Next faults'), count: 1 },
  ];
}

// Their glyphs or their row-filling width leave the text to the UA's centring unless the migration says so (D24).
const centredGroups = ['Refresh service status', 'thread lock', 'Approve', 'Reject'];
// The controls D24 gives the card face's size: Mark read stands for Retry opening context and Undo pre-clearance, which share its style.
const tenPixelGroups = ['Approve', 'Reject', 'Mark read'];
const textBearingGroups = [
  'Shutdown', 'Search', 'task header', 'Approve', 'Reject', 'Open room context', 'Pre-clear', 'Mark read', 'Accept',
  'fault row', 'Previous faults', 'Next faults',
];

test('every 1b control is at least 24x24 and keeps the intended face', async ({ page }, testInfo) => {
  await openApp(page);
  await place(page, { agentTasks: [task()], notifications: [notification()] });
  await openBridge(page);
  const panel = bridge(page);

  // The premise of the face check: a bare button in this panel does not already inherit the panel's face.
  const bareFace = await panel.evaluate(element => {
    const bare = document.createElement('button');
    element.appendChild(bare);
    const face = getComputedStyle(bare).fontFamily;
    bare.remove();
    return face;
  });
  expect(bareFace.startsWith('"JetBrains Mono"')).toBe(false);

  for (const station of ['communications', 'operations', 'engineering']) await expandStation(page, station);
  const header = panel.getByRole('button', { name: /Rebuild the sensor array/ });
  await header.click();
  await expect(header).toHaveAttribute('aria-expanded', 'true');

  // A group that matched nothing, or too much, would make the size check pass vacuously.
  const groups = measuredGroups(page);
  for (const group of groups) await expect(group.locator, group.name).toHaveCount(group.count);
  const controls: Control[] = [];
  for (const group of groups) controls.push(...await measure(group.name, group.locator));
  await attachJson(testInfo, 'controls', controls);
  await page.screenshot({ path: screenshotPath(testInfo) });

  const textBearing = controls.filter(control => control.tag === 'button' && control.role !== 'switch' && control.text !== '');
  expect([...new Set(textBearing.map(control => control.group))]).toEqual(textBearingGroups);
  expect(controls.filter(control => control.role === 'switch')).toHaveLength(5);
  // The premise of the alignment check: a control the migration leaves alone computes the start edge, so `center` is the override's doing.
  expect(controls.find(control => control.group === 'fault row')?.textAlign).toBe('left');

  const offenders = controls.flatMap(control => {
    const problems: string[] = [];
    if (control.width < 24 || control.height < 24) problems.push(`${control.width}x${control.height} is under 24x24`);
    if (textBearing.includes(control) && !control.fontFamily.startsWith('"JetBrains Mono"')) problems.push(`face ${control.fontFamily}`);
    if (control.role === 'switch' && control.fontFamily !== 'monospace') problems.push(`switch face ${control.fontFamily}`);
    if (centredGroups.includes(control.group) && control.textAlign !== 'center') problems.push(`text-align ${control.textAlign}`);
    if (tenPixelGroups.includes(control.group) && control.fontSize !== '10px') problems.push(`font-size ${control.fontSize}`);
    return problems.map(problem => ({ group: control.group, control: control.control, problem }));
  });
  expect(offenders).toEqual([]);
});

test('Shutdown: Escape takes back an armed confirm; one confirmed request, busy while it runs', async ({ page }) => {
  const request = held({ status: 'shutting_down' });
  fixtureMap.set(SHUTDOWN_KEY, request.fixture);
  try {
    await openApp(page);
    await openBridge(page);
    const panel = bridge(page);
    const group = panel.getByRole('group', { name: 'Shutdown', exact: true });
    const shutdown = group.getByRole('button');
    const reason = group.getByRole('textbox', { name: 'Reason (optional)', exact: true });
    await expect(shutdown).toHaveText('SHUTDOWN');

    await shutdown.focus();
    await page.keyboard.press('Enter');
    await expect(shutdown).toHaveText('CONFIRM');
    await page.keyboard.press('Escape');
    await expect(shutdown).toHaveText('SHUTDOWN');
    await expect(shutdown).toBeFocused();
    await expect(panel).not.toHaveAttribute('inert');
    expect(await appState(page)).toMatchObject({ bridgeOpen: true });
    expect(request.requests).toHaveLength(0);

    const typed = 'Scheduled maintenance';
    await reason.fill(typed);
    await shutdown.focus();
    await page.keyboard.press('Enter');
    await expect(shutdown).toHaveText('CONFIRM');
    await page.keyboard.press('Enter');
    await expect.poll(() => request.requests.length).toBe(1);
    await expect(shutdown).toHaveAttribute('aria-busy', 'true');
    await expect(shutdown).toBeFocused();
    await expect(shutdown).not.toHaveAttribute('disabled');

    // A further activation reaches the busy button and adds no request. One frame, then a short wait, lets a request that
    // was sent reach the fixture before it is counted.
    await page.keyboard.press('Enter');
    await page.keyboard.press('Space');
    await page.evaluate(() => new Promise<void>(resolve => requestAnimationFrame(() => resolve())));
    await page.waitForTimeout(250);
    await expect(shutdown).toBeFocused();
    expect(request.requests).toHaveLength(1);

    request.release();
    await expect(shutdown).not.toHaveAttribute('aria-busy');
    await expect(shutdown).toHaveText('SHUTDOWN');
    await expect.poll(() => isolation.deliveries.filter(delivery => delivery.key === SHUTDOWN_KEY).map(delivery => delivery.body))
      .toEqual([{ reason: typed }]);
    expect(request.requests).toEqual([{ method: 'POST', contentType: 'application/json', body: { reason: typed } }]);

    await expect(shutdown).toBeFocused();
    await page.keyboard.press('Escape');
    await expect(panel).toHaveAttribute('inert', '');
    expect(await appState(page)).toMatchObject({ bridgeOpen: false });
  } finally {
    request.release();
  }
});

test('Environment: switches, range and select are named and operable', async ({ page }, testInfo) => {
  await openApp(page);
  await openBridge(page);
  await expandStation(page, 'engineering');
  const environment = bridge(page).getByRole('group', { name: 'Environment', exact: true });

  const names = ['Ambient sound', 'Voice output', 'Show speech mic status', 'Wake-word', 'Visual legend'];
  await expect(environment.getByRole('switch')).toHaveCount(5);
  for (const name of names) await expect(environment.getByRole('switch', { name, exact: true }), name).toHaveCount(1);

  const legend = environment.getByRole('switch', { name: 'Visual legend', exact: true });
  const before = await legend.getAttribute('aria-checked');
  expect(['true', 'false']).toContain(before);
  expect((await appState(page)).showLegend).toBe(before === 'true');
  const flipped = before === 'true' ? 'false' : 'true';
  await legend.focus();
  await page.keyboard.press('Space');
  await expect(legend).toHaveAttribute('aria-checked', flipped);
  expect((await appState(page)).showLegend).toBe(flipped === 'true');
  await page.keyboard.press('Space');
  await expect(legend).toHaveAttribute('aria-checked', before!);
  expect((await appState(page)).showLegend).toBe(before === 'true');

  const volume = environment.getByRole('slider', { name: 'Ambient volume', exact: true });
  const percent = async (): Promise<number> => Number.parseInt(await volume.getAttribute('aria-valuetext') ?? '', 10);
  const start = await percent();
  expect(Number.isNaN(start)).toBe(false);
  await volume.focus();
  await page.keyboard.press('ArrowRight');
  await expect.poll(percent).toBeGreaterThan(start);

  // Headless Chromium may expose no voices: the select is then disabled with its one explanatory option.
  const voice = environment.getByRole('combobox', { name: 'Voice', exact: true });
  await expect(voice).toHaveCount(1);
  const options = await voice.locator('option').evaluateAll(items => items.map(item => ({
    value: (item as HTMLOptionElement).value, label: item.textContent,
  })));
  const disabled = await voice.isDisabled();
  if (disabled) {
    expect(options).toEqual([{ value: '', label: 'No browser voices' }]);
  } else {
    expect(options.length).toBeGreaterThan(0);
  }
  await attachJson(testInfo, 'environment', { voiceSelect: disabled ? 'disabled, no browser voices' : 'enabled', options, volume: { start, after: await percent() } });
});

interface FieldName { control: string; role: string | null; name: string; placeholder: string | null }

// Reports every visible input, select, textarea, button and switch under `root` with the name this scan finds:
// aria-labelledby, aria-label, a label element, or a button's own text. It does not decide "named" (the
// accessible-name check below does), and a placeholder is not a name.
const scanNames = (page: Page, root: string): Promise<FieldName[]> => page.evaluate(selector => {
  const textOf = (id: string): string => document.getElementById(id)?.textContent?.trim() ?? '';
  const nameOf = (element: Element): string => {
    const labelled = (element.getAttribute('aria-labelledby') ?? '').split(/\s+/).filter(Boolean).map(textOf).join(' ').trim();
    const labels = Array.from((element as HTMLInputElement).labels ?? []).map(label => label.textContent?.trim() ?? '').join(' ').trim();
    const content = element.tagName === 'BUTTON' ? (element as HTMLElement).innerText.trim() : '';
    return labelled || element.getAttribute('aria-label')?.trim() || labels || content;
  };
  return Array.from(document.querySelector(selector)?.querySelectorAll('input, select, textarea, button, [role="switch"]') ?? [])
    .filter(element => {
      const box = element.getBoundingClientRect();
      return box.width > 0 && box.height > 0;
    })
    .map(element => ({
      control: element.getAttribute('data-testid') || element.getAttribute('aria-label') || element.getAttribute('placeholder')
        || (element as HTMLElement).innerText.trim().slice(0, 40) || element.tagName.toLowerCase(),
      role: element.getAttribute('role'),
      name: nameOf(element),
      placeholder: element.getAttribute('placeholder'),
    }));
}, root);

test('no field in the open Bridge is unnamed or placeholder-only', async ({ page }, testInfo) => {
  await openApp(page);
  // Every feed section shows: Attention (a card needing a decision, a notification), Active, Notifications and Recent.
  await place(page, {
    agentTasks: [
      task(),
      task({ id: 'build-8', title: 'Calibrate the scanner', requires_action: false }),
      task({ id: 'build-9', title: 'Archive the logs', status: 'done', requires_action: false, completed_at: nowSeconds - 10 }),
    ],
    notifications: [
      notification(),
      notification({
        id: INFO_NOTIFICATION_ID, notification_type: 'info', title: 'Sensor array calibrated',
        detail: 'All channels nominal.', action_url: '', suggested_action: null,
      }),
    ],
  });
  await openBridge(page);
  await expandAll(page);
  const panel = bridge(page);
  for (const section of ['Attention', 'Active', 'Notifications', 'Recent', 'Faults', 'Approvals']) {
    await expect(panel.getByRole('button', { name: new RegExp(`^${section} \\(`) }), section).toHaveAttribute('aria-expanded', 'true');
  }
  await expect(panel.getByRole('button', { name: /^(?:Lock|Unlock) thread / })).toHaveCount(1);
  await expect(panel.getByRole('button', { name: fault.summary, exact: true })).toHaveAttribute('aria-expanded', 'true');

  // The premise: the scan reports a field with only a placeholder and a button with nothing to name it, and it
  // names a button whose only content is aria-hidden, which the accessible-name computation refuses.
  await page.evaluate(() => {
    const bare = document.createElement('input');
    bare.placeholder = 'Placeholder only';
    const empty = document.createElement('button');
    empty.setAttribute('data-testid', 'probe-empty-button');
    const hidden = document.createElement('button');
    hidden.setAttribute('data-testid', 'probe-hidden-name');
    hidden.innerHTML = '<span aria-hidden="true">x</span>';
    document.getElementById('bridge-panel')?.append(bare, empty, hidden);
  });
  const probed = await scanNames(page, '#bridge-panel');
  await expect(page.getByTestId('probe-hidden-name')).not.toHaveAccessibleName(/\S/);
  await page.evaluate(() => {
    document.querySelector('input[placeholder="Placeholder only"]')?.remove();
    document.querySelector('[data-testid="probe-empty-button"]')?.remove();
    document.querySelector('[data-testid="probe-hidden-name"]')?.remove();
  });
  expect(probed.filter(field => field.placeholder === 'Placeholder only')).toMatchObject([{ name: '' }]);
  expect(probed.filter(field => field.control === 'probe-empty-button')).toMatchObject([{ name: '' }]);
  expect(probed.filter(field => field.control === 'probe-hidden-name')).toMatchObject([{ name: 'x' }]);

  const fields = await scanNames(page, '#bridge-panel');
  // Report only: the same scan over the whole document names the placeholder-only fields that remain outside this slice.
  const placeholderOnly = (await scanNames(page, 'body')).filter(field => field.placeholder !== null && field.name === '');
  await attachJson(testInfo, 'field-names', { panel: fields, placeholderOnlyCount: placeholderOnly.length, placeholderOnly });

  // The locator sees the population the scan saw, then each control has an accessible name as the browser computes it.
  const controls = panel.locator('input, select, textarea, button, [role="switch"]').filter({ visible: true });
  expect(await controls.count()).toBe(fields.length);
  for (let i = 0; i < fields.length; i++) {
    await expect(controls.nth(i), `${i}: ${fields[i].control}`).toHaveAccessibleName(/\S/);
  }
  // Playwright's accessible name accepts a placeholder, so this restriction is not covered by the loop above.
  expect(fields.filter(field => field.placeholder !== null && field.name === '')).toEqual([]);
  // The scan reached every control this slice names, so "no unnamed field" is not about a panel that never expanded.
  const named = fields.map(field => field.name);
  expect(named).toEqual(expect.arrayContaining([
    'Reason (optional)', 'SHUTDOWN', 'Refresh service status', `Lock thread ${thread.title}`,
    'Minimum rank to DM:', 'Minimum rank to play:', 'Message History Search', 'Search',
    'Ambient sound', 'Voice output', 'Wake-word', 'Visual legend', 'Ambient volume', 'Voice',
    'Approve', 'Reject', NOTIFICATION_NAME, 'Mark read', 'Pre-clear', 'Accept',
    'Refresh fault reports', fault.summary, 'Previous faults', 'Next faults',
  ]));
  expect(named.some(name => name.includes('Rebuild the sensor array'))).toBe(true);
});

test('a pending room open still cancels when the Bridge closes', async ({ page }) => {
  const context = held({ detail: 'cancelled before it answered' });
  fixtureMap.set(CONTEXT_KEY, context.fixture);
  try {
    await openApp(page);
    await place(page, { notifications: [notification()] });
    await openBridge(page);
    const panel = bridge(page);
    const open = panel.getByRole('button', { name: NOTIFICATION_NAME, exact: true });
    const card = open.locator('xpath=..');

    await open.focus();
    await page.keyboard.press('Enter');
    await expect(card.getByText('Opening room context...', { exact: true })).toBeVisible();
    await expect(open).toHaveAttribute('aria-busy', 'true');
    await expect(open).toBeFocused();
    expect(context.requests).toHaveLength(1);
    // The premise: the open is registered, so the null below is a cancellation and not a request that never began.
    expect((await appState(page)).navigation).not.toBeNull();

    await page.keyboard.press('Escape');
    await expect(panel).toHaveAttribute('inert', '');
    await expect(page.getByText('Context opening cancelled. Retry to open it from this view.', { exact: true })).toHaveCount(1);
    await expect.poll(async () => (await appState(page)).navigation).toBeNull();
    expect(await appState(page)).toMatchObject({ bridgeOpen: false });
  } finally {
    context.release();
  }
  // The answer to the cancelled read is dropped by the browser; the fixture's own route finishes before the test does.
  await expect.poll(() => isolation.deliveries.some(delivery => delivery.key === CONTEXT_KEY)).toBe(true);
});
