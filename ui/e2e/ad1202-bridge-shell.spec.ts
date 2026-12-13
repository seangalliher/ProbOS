import { test, expect, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import {
  mkAgent, installIssue1369Isolation,
  type Issue1369IsolationEvidence, type Issue1369IsolationOptions,
} from './_helpers';

/* AD-1202 slice 1a: what only a real browser can show about the Bridge shell.
 *
 * jsdom ignores `inert`, layout and inherited styles, so the claims the unit tests cannot make are made
 * here: a closed surface leaves the Tab order, focus goes into the Bridge and comes back, the migrated
 * controls are at least 24x24 CSS px and keep the panel's typeface, every visible Settings field has an
 * accessible name, and Communications Expand loads the Ward Room's channels.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs: only the exact `METHOD path?search`
 * fixtures below are answered, every other request and every socket is denied, and each test ends by
 * asserting that nothing escaped. Run only with playwright.ad1202.config.ts (port 5193, no proxy).
 *
 * The first run in a tree that has never run this spec can fail its first test (the 45 s wait in openApp)
 * while the others pass; a second run passed every time it was tried. The cause is not known: a longer
 * wait did not help (110 s poll, 150 s timeout), and deleting node_modules/.vite did not reproduce it. */

const generation = '12020000000000000000000000000001';
const alpha = mkAgent('alpha', 'Alpha', 'science');
const nowSeconds = Math.floor(Date.now() / 1000);

interface AppState {
  connected: boolean;
  bridgeOpen: boolean;
  wardRoomChannels: { id: string; name: string }[];
  wardRoomActiveChannel: string | null;
  wardRoomView: string;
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

// One pending capability request, shaped as ApprovalsInBridge.test.tsx shapes it, so the Bridge shows
// its approval row and Refresh button.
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

const channels = ['chan-general', 'chan-ops'].map((id, index) => ({
  id,
  name: index === 0 ? 'General' : 'Operations',
  channel_type: 'ship',
  department: '',
  created_by: 'system',
  created_at: nowSeconds,
  archived: false,
  description: '',
}));

type Field = { field_id: string; label: string; kind: string; enum_values: string[]; description: string; hot_reload: boolean };

function field(fieldId: string, label: string, kind: string, extra: Partial<Field> = {}): Field {
  return { field_id: fieldId, label, kind, enum_values: [], description: '', hot_reload: false, ...extra };
}

// A hand-written ConfigSnapshot with one field of each kind FieldRow renders: naming is decided per
// kind, so this exercises every branch the full snapshot does. No real values and no secrets. The
// sections that fetch on their own (perception, proactive, connectors) are left out.
const configSnapshot = {
  config: {
    system: { name: 'Fixture', version: '0.0.0', log_level: 'INFO' },
    memory: { max_episodes: 100, relevance_threshold: 0.5, consolidation: true },
    cloud_pickers: { drive: { client_secret: null } },
  },
  secret_present: { 'cloud_pickers.drive.client_secret': true },
  sections: [
    {
      section_id: 'system', label: 'System', glyph: '◇', domain: 'Core', description: 'Process identity.',
      fields: [
        field('system.name', 'Process name', 'text'),
        field('system.version', 'Version', 'readonly'),
        field('system.log_level', 'Log level', 'enum', { enum_values: ['INFO', 'DEBUG'], description: 'Verbosity of the log' }),
      ],
    },
    {
      section_id: 'memory', label: 'Memory', glyph: '◈', domain: 'Core', description: 'Episodic memory.',
      fields: [
        field('memory.max_episodes', 'Max episodes', 'int', { description: 'Episodes kept in long-term memory.' }),
        field('memory.relevance_threshold', 'Relevance threshold', 'float'),
        field('memory.consolidation', 'Consolidation', 'bool', { description: 'Merge old episodes while idle' }),
      ],
    },
    {
      section_id: 'cloud_pickers', label: 'Cloud Pickers', glyph: '↑', domain: 'Connectivity', description: 'Pickers.',
      fields: [field('cloud_pickers.drive.client_secret', 'Drive client secret', 'secret_present_only')],
    },
  ],
  domain_counts: { Core: 2, Connectivity: 1 },
  domain_order: ['Core', 'Connectivity'],
  section_count: 3,
  config_path: 'fixture.yaml',
  uptime_seconds: 1,
  csrf_token: 'fixture',
};

// Exact keys only. An empty hearing state is a valid answer that renders nothing (D14); a denied one
// would put a problem panel over the open Bridge.
function fixtures(): Issue1369IsolationOptions['fixtures'] {
  const answer = (body: unknown) => () => body;
  return new Map<string, () => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    ['GET /api/capability-requests/actionable', answer({ view: 'actionable', requests: [capabilityRow] })],
    ['GET /api/skill-requests?status=pending', answer({ requests: [] })],
    ['GET /api/faults?limit=50&offset=0', answer({ faults: [], total: 0, limit: 50, offset: 0 })],
    ['GET /api/wardroom/channels', answer({ channels })],
    ['GET /api/wardroom/notifications?agent_id=captain', answer({ unread: {} })],
    ['GET /api/wardroom/dms', answer([])],
    ['GET /api/config', answer(configSnapshot)],
    ['GET /api/hearing/state', answer({ agents: [], input: null })],
    // No active game: a denied read would raise the Tic-Tac-Toe error panel over the page.
    ['GET /api/recreation/active', answer({ game: null })],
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
  if (!baseURL) throw new Error('The isolated ad1202 config must supply baseURL');
  isolation = await installIssue1369Isolation(context, { baseURL, agents: [alpha], generation, assetPaths, fixtures: fixtures() });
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
  await expect(page.getByTestId('bridge-approval-row')).toHaveCount(1);
}

const launcher = (page: Page): Locator => page.locator('#bridge-launcher');
const bridge = (page: Page): Locator => page.locator('#bridge-panel');

const appState = (page: Page) => page.evaluate(() => {
  const { bridgeOpen, wardRoomChannels, wardRoomActiveChannel, wardRoomView } = (window as unknown as AppWindow).__store.getState();
  return { bridgeOpen, channels: wardRoomChannels.map(channel => channel.id), activeChannel: wardRoomActiveChannel, view: wardRoomView };
});

// One unread notification, so the Bridge header shows "Mark all read".
const placeUnreadNotification = (page: Page) => page.evaluate(created => {
  (window as unknown as AppWindow).__store.setState({
    notifications: [{
      id: 'note-1', agent_id: 'alpha', agent_type: 'crew', department: 'science', notification_type: 'info',
      title: 'Fixture note', detail: 'Unread.', action_url: '', created_at: created, acknowledged: false,
    }],
  });
}, nowSeconds);

async function expandCommunications(page: Page): Promise<void> {
  const section = bridge(page).getByRole('button', { name: /^Communications \(\d+\)$/ });
  await section.click();
  await expect(section).toHaveAttribute('aria-expanded', 'true');
}

// Every station section open. A section mounts its body, and so its rows, only while it is expanded.
async function expandStations(page: Page): Promise<void> {
  const stations = await bridge(page).locator('[data-station]').evaluateAll(rows => rows.map(row => row.getAttribute('data-station')));
  expect(stations.length, 'the Bridge shows no station section').toBeGreaterThan(0);
  for (const station of stations) {
    const disclosure = bridge(page).locator(`[data-station="${station}"] button[aria-expanded]`).first();
    if (await disclosure.getAttribute('aria-expanded') === 'false') await disclosure.click();
    await expect(disclosure).toHaveAttribute('aria-expanded', 'true');
  }
}

// The Bridge's station rows: the id of every action with an `onInvoke` in buildBridgeStations
// (ui/src/components/bridge/stations.tsx), sorted. Update it when a station gains or loses an action.
const stationActionIds = [
  'behavioral-metrics-toggle', 'browser-workstation-toggle', 'chats-toggle', 'crew-action', 'engineering-system',
  'knowledge-browser-toggle', 'mcp-apps-toggle', 'mcp-servers-toggle', 'notebooks-toggle', 'personnel-toggle',
  'ships-locker-toggle', 'spatial-explorer-toggle', 'topnav-settings', 'ward-room-action', 'workstation-toggle',
];

interface FocusStop {
  element: string;
  rect: { left: number; top: number; right: number; bottom: number; width: number; height: number };
  insideViewport: boolean;
  inertOrHidden: boolean;
  reachable: boolean;
  coveredBy: string | null;
}

// The focused element as the 14-step walk records it, or null when focus is on the page itself (it wrapped).
async function readFocus(page: Page): Promise<FocusStop | null> {
  return page.evaluate(() => {
    const el = document.activeElement;
    if (!el || el === document.body || el === document.documentElement) return null;
    const describe = (node: Element): string => {
      const name = node.getAttribute('aria-label') || node.textContent?.trim().slice(0, 30) || '';
      const id = node.id ? `#${node.id}` : '';
      const testId = node.getAttribute('data-testid');
      return `${node.tagName.toLowerCase()}${id}${testId ? `[${testId}]` : ''} "${name}"`;
    };
    const box = el.getBoundingClientRect();
    const tolerance = 0.5;
    const hit = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
    const reachable = hit !== null && el.contains(hit);
    return {
      element: describe(el),
      rect: { left: box.left, top: box.top, right: box.right, bottom: box.bottom, width: box.width, height: box.height },
      insideViewport: box.left >= -tolerance && box.top >= -tolerance
        && box.right <= window.innerWidth + tolerance && box.bottom <= window.innerHeight + tolerance,
      inertOrHidden: el.closest('[inert], [aria-hidden="true"]') !== null,
      reachable,
      coveredBy: reachable || hit === null ? null : describe(hit),
    };
  });
}

// Tab `steps` times from the Crew pill, recording what holds focus after each press.
async function tabWalk(page: Page, steps: number): Promise<Array<{ step: number; focus: FocusStop | null }>> {
  await page.getByTestId('crew-collab-pill').focus();
  const walk: Array<{ step: number; focus: FocusStop | null }> = [];
  for (let step = 1; step <= steps; step += 1) {
    await page.keyboard.press('Tab');
    walk.push({ step, focus: await readFocus(page) });
  }
  return walk;
}

const strays = (walk: Array<{ step: number; focus: FocusStop | null }>) =>
  walk.filter(({ focus }) => focus !== null && (!focus.insideViewport || focus.inertOrHidden));

test('with every panel closed, 14 Tab steps never land outside the viewport', async ({ page }, testInfo) => {
  await openApp(page);

  // The premise: the three surfaces are closed and inert, and the Bridge does hold controls the walk could reach.
  const closed = await page.evaluate(() => {
    const tabbable = 'button, input, select, textarea, a[href], [tabindex]:not([tabindex="-1"])';
    return Object.fromEntries(['bridge-panel', 'wardroom-panel', 'personnel-console'].map(testId => {
      const root = document.querySelector(`[data-testid="${testId}"]`);
      return [testId, {
        inert: root?.hasAttribute('inert') ?? false,
        ariaHidden: root?.getAttribute('aria-hidden') ?? null,
        tabbable: root?.querySelectorAll(tabbable).length ?? 0,
      }];
    }));
  });
  for (const [surface, state] of Object.entries(closed)) {
    expect(state, surface).toMatchObject({ inert: true, ariaHidden: 'true' });
  }
  expect(closed['bridge-panel'].tabbable).toBeGreaterThan(0);

  // Report only: the view switcher's CANVAS tab sits under the Crew pill (follow-up F4) when it renders at all.
  const canvasTab = await page.evaluate(() => {
    const tab = Array.from(document.querySelectorAll('button')).find(button => button.textContent?.trim() === 'CANVAS');
    if (!tab) return null;
    const box = tab.getBoundingClientRect();
    const hit = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
    return { reachable: hit !== null && tab.contains(hit), coveredBy: hit?.getAttribute('data-testid') ?? hit?.tagName ?? null };
  });

  const walk = await tabWalk(page, 14);
  await attachJson(testInfo, 'tab-walk', { closed, canvasTab, walk });

  // Focus that wraps leaves the page (body) and passes. The walk must still have reached real controls,
  // and every control it reached is on screen and outside any inert or hidden subtree.
  expect(walk.filter(({ focus }) => focus !== null).length).toBeGreaterThan(0);
  expect(strays(walk)).toEqual([]);

  // The probe can fail: with the Bridge's inert and aria-hidden taken off, the same walk reaches its off-screen controls.
  await page.evaluate(() => {
    document.getElementById('bridge-panel')?.removeAttribute('inert');
    document.getElementById('bridge-panel')?.removeAttribute('aria-hidden');
  });
  const leaked = await tabWalk(page, 14);
  await attachJson(testInfo, 'tab-walk-without-inert', leaked);
  expect(strays(leaked).length).toBeGreaterThan(0);
});

test('the open Bridge focuses its heading; Escape closes it and returns focus to the launcher', async ({ page }) => {
  await openApp(page);
  const panel = bridge(page);
  const toggle = launcher(page);
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');

  await toggle.focus();
  await page.keyboard.press('Enter');
  await expect(panel.getByRole('heading', { name: 'Bridge', exact: true })).toBeFocused();
  await expect(panel).not.toHaveAttribute('inert');
  // The open panel covers the launcher: it leaves the Tab order but stays a named, expanded control.
  await expect(toggle).toHaveAttribute('tabindex', '-1');
  await expect(toggle).toHaveAttribute('aria-expanded', 'true');

  await page.keyboard.press('Tab');
  await expect(panel.locator(':focus')).toHaveCount(1);

  await page.keyboard.press('Escape');
  await expect.poll(async () => (await appState(page)).bridgeOpen).toBe(false);
  await expect(panel).toHaveAttribute('inert', '');
  await expect(toggle).toBeFocused();

  // Closing from its own button returns focus the same way.
  await page.keyboard.press('Enter');
  await expect(panel).not.toHaveAttribute('inert');
  await panel.getByRole('button', { name: 'Close Bridge', exact: true }).focus();
  await page.keyboard.press('Enter');
  await expect(toggle).toBeFocused();
  await expect(panel).toHaveAttribute('inert', '');
});

test('every migrated control is at least 24x24 CSS px and keeps the panel font', async ({ page }, testInfo) => {
  await openApp(page);
  const panel = bridge(page);
  const measure = (locator: Locator) => locator.evaluateAll(elements => elements.map(element => {
    const box = element.getBoundingClientRect();
    return {
      control: element.getAttribute('aria-label') || element.textContent?.trim().slice(0, 40) || element.tagName,
      testId: element.getAttribute('data-testid'),
      width: box.width,
      height: box.height,
      bottom: box.bottom,
      fontFamily: getComputedStyle(element).fontFamily,
    };
  }));
  const stationRows = panel.locator('button[data-testid][aria-label^="Open "]:not([data-testid="bridge-approval-row"])');

  // The launcher is measured before the Bridge covers it, and must clear the hearing block's top edge (44).
  const measured: Record<string, Awaited<ReturnType<typeof measure>>> = { launcher: await measure(launcher(page)) };
  expect(measured.launcher).toHaveLength(1);
  expect(measured.launcher[0].bottom).toBeLessThanOrEqual(40);

  await placeUnreadNotification(page);
  await launcher(page).click();
  await expect(panel).not.toHaveAttribute('inert');
  await expandCommunications(page);

  const viewportWidth = await page.evaluate(() => window.innerWidth);
  await expect.poll(() => panel.evaluate(element => element.getBoundingClientRect().right)).toBe(viewportWidth);
  expect(await panel.evaluate(element => element.getBoundingClientRect().width)).toBe(Math.min(380, viewportWidth));

  // The premise of the font check: a bare <button> in this panel does not already inherit its face.
  const bareFace = await panel.evaluate(element => {
    const bare = document.createElement('button');
    element.appendChild(bare);
    const face = getComputedStyle(bare).fontFamily;
    bare.remove();
    return face;
  });
  expect(bareFace.startsWith('"JetBrains Mono"')).toBe(false);

  Object.assign(measured, {
    'Close Bridge': await measure(panel.getByRole('button', { name: 'Close Bridge', exact: true })),
    'Mark all read': await measure(panel.getByRole('button', { name: 'Mark all read', exact: true })),
    'section disclosures': await measure(panel.locator('button[aria-expanded]')),
    'section Expand buttons': await measure(panel.locator('button[aria-label^="Expand "][aria-label$=" to full view"]')),
    'approval row': await measure(panel.getByTestId('bridge-approval-row')),
    'Refresh approval queues': await measure(panel.getByRole('button', { name: 'Refresh approval queues', exact: true })),
  });
  await page.screenshot({ path: fileURLToPath(new URL(`../test-results/ad1202/bridge-open-${testInfo.project.name}.png`, import.meta.url)) });

  // The other station sections open only now, so that no body they mount (BridgeSystem, BridgeEnvironment
  // and others, whose controls are not migrated) enters a group measured above. Then every row is measured,
  // and the rows are the registry's actions, no more and no fewer.
  await expandStations(page);
  measured['station rows'] = await measure(stationRows);
  await attachJson(testInfo, 'controls', measured);
  expect(measured['station rows'].map(row => row.testId).sort()).toEqual(stationActionIds);

  // A group that matched nothing would pass the size check vacuously.
  for (const [group, found] of Object.entries(measured)) {
    expect(found.length, `${group} matched no control`).toBeGreaterThan(0);
  }
  const offenders = Object.entries(measured).flatMap(([group, found]) => found
    .filter(control => control.width < 24 || control.height < 24 || !control.fontFamily.startsWith('"JetBrains Mono"'))
    .map(control => ({ group, ...control })));
  expect(offenders).toEqual([]);
});

interface FieldName { control: string; name: string; placeholder: string | null; inSettings: boolean; hiddenByInert: boolean }

// Every visible input, select, textarea, pressed-state button and switch (a bool field is a switch since AD-1312 S3-D2) with the accessible name the re-take
// measured: aria-labelledby, aria-label or a <label>. An option button inside a group whose own name
// resolves is also named by its own text. A placeholder is not a name.
const scanFields = (page: Page): Promise<FieldName[]> => page.evaluate(() => {
  const textOf = (id: string): string => document.getElementById(id)?.textContent?.trim() ?? '';
  const labelledByName = (element: Element | null): string =>
    (element?.getAttribute('aria-labelledby') ?? '').split(/\s+/).filter(Boolean).map(textOf).join(' ').trim();
  const nameOf = (element: Element): string => {
    const labels = Array.from((element as HTMLInputElement).labels ?? []).map(label => label.textContent?.trim() ?? '').join(' ').trim();
    const group = element.tagName === 'BUTTON' ? element.closest('[role="group"][aria-labelledby]') : null;
    const optionText = labelledByName(group) !== '' ? element.textContent?.trim() ?? '' : '';
    return labelledByName(element) || element.getAttribute('aria-label')?.trim() || labels || optionText;
  };
  const settings = document.querySelector('[data-testid="settings-panel"]');
  return Array.from(document.querySelectorAll('input, select, textarea, button[aria-pressed], [role="switch"]'))
    .filter(element => {
      const box = element.getBoundingClientRect();
      return box.width > 0 && box.height > 0;
    })
    .map(element => ({
      control: element.getAttribute('data-testid') || element.textContent?.trim() || element.tagName.toLowerCase(),
      name: nameOf(element),
      placeholder: element.getAttribute('placeholder'),
      inSettings: settings?.contains(element) ?? false,
      hiddenByInert: element.closest('[inert]') !== null,
    }));
});

test('every visible Settings field has an accessible name', async ({ page }, testInfo) => {
  await openApp(page, '#desktop&view=settings');
  const settings = page.getByTestId('settings-panel');
  await expect(settings.getByTestId('settings-search')).toBeVisible();

  // The premise: this scan reports a field that has only a placeholder.
  await page.evaluate(() => {
    const bare = document.createElement('input');
    bare.placeholder = 'Placeholder only';
    document.querySelector('[data-testid="settings-panel"]')?.appendChild(bare);
  });
  expect((await scanFields(page)).filter(field => field.placeholder === 'Placeholder only'))
    .toMatchObject([{ name: '', inSettings: true }]);
  await page.evaluate(() => document.querySelector('input[placeholder="Placeholder only"]')?.remove());

  // The premise: an option button in a group whose label does not resolve is not named by its text.
  await page.evaluate(() => {
    const group = document.createElement('div');
    group.setAttribute('role', 'group');
    group.setAttribute('aria-labelledby', 'no-such-label');
    const option = document.createElement('button');
    option.setAttribute('aria-pressed', 'false');
    option.textContent = 'Orphan option';
    group.appendChild(option);
    document.querySelector('[data-testid="settings-panel"]')?.appendChild(group);
  });
  expect((await scanFields(page)).filter(field => field.control === 'Orphan option'))
    .toMatchObject([{ name: '', inSettings: true }]);
  await page.evaluate(() => document.querySelector('[aria-labelledby="no-such-label"]')?.remove());

  const sections: Record<string, FieldName[]> = {};
  for (const { section_id: id, label } of configSnapshot.sections) {
    await settings.getByTestId(`settings-section-${id}`).click();
    await expect(settings.getByRole('heading', { level: 2, name: label, exact: true })).toBeVisible();
    sections[id] = (await scanFields(page)).filter(field => field.inSettings);
  }
  // Report only: the same scan over the whole document names the fields outside Settings that remain.
  const outsideSettings = (await scanFields(page)).filter(field => !field.inSettings);
  await attachJson(testInfo, 'settings-names', { sections, outsideSettings });

  const unnamed = Object.entries(sections).flatMap(([section, fields]) => fields
    .filter(field => field.name === '')
    .map(field => ({ section, ...field })));
  expect(unnamed).toEqual([]);
  // The walk reached the search box and every kind of field, so "no unnamed field" is not about an empty panel.
  expect(Object.values(sections).flat().map(field => field.control)).toEqual(expect.arrayContaining([
    'settings-search', 'field-text-system.name', 'INFO', 'DEBUG',
    'field-number-memory.max_episodes', 'field-number-memory.relevance_threshold', 'field-bool-memory.consolidation',
  ]));
});

test('Communications Expand loads channels', async ({ page }) => {
  await openApp(page);
  await launcher(page).click();
  await expect(bridge(page)).not.toHaveAttribute('inert');
  await expandCommunications(page);
  // Nothing has loaded the channels yet, so what follows is the Expand button's doing.
  expect(await appState(page)).toMatchObject({ channels: [], activeChannel: null });
  await bridge(page).getByRole('button', { name: 'Expand Communications to full view', exact: true }).click();

  await expect.poll(() => appState(page)).toMatchObject({
    channels: ['chan-general', 'chan-ops'], activeChannel: 'chan-general', view: 'channels',
  });
  const wardRoom = page.getByTestId('wardroom-panel');
  await expect(wardRoom).not.toHaveAttribute('inert');
  await expect(wardRoom).toContainText(channels[0].name);
  expect(isolation.deliveries.filter(delivery => delivery.key === 'GET /api/wardroom/channels')).toHaveLength(1);
});
