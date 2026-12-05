import { test, expect, type Locator, type Page, type Request, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  mkAgent, installIssue1369Isolation, openEmptyOneToOne,
  type Issue1369IsolationEvidence, type Issue1369IsolationOptions,
} from './_helpers';

/* AD-738f S2b: the profile's voice picker in a real browser (the contract's 9.5, tests B1 and B2).
 *
 * The picker's Vitest file runs it with `audio/voice` mocked; here the real `voice.ts`, the real picker and the
 * browser's own <select> run together against exact fixtures. B1: under `tts.backend: kokoro` the Voice select lists
 * the catalogue S2a's route returns with its licence details, and the chosen id reaches both the voice-profile save
 * (PUT) and the Test audition (POST /api/avatars/tts). B2: under the browser backend the picker has none of the
 * Kokoro additions and Test sends no synthesis request.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1308s2b-band.spec.ts): it answers a
 * request from an exact `METHOD path?search` fixture below or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything
 * else. Each test ends with `escapedHttp`, `escapedSockets` and `browserErrors` empty.
 * Run only with playwright.ad738f.config.ts (port 5201, no proxy).
 *
 * A `beforeAll` warm-up loads the app once, with no backend, and waits for Vite to publish its optimized
 * dependencies: the helper denies a dependency file not yet on disk, which fails a cold tree's first test. */

const generation = '738f0000000000000000000000000001';
const kira = { ...mkAgent('kira', 'Kira', 'medical'), agentType: 'counselor' };

const voicesRoute = 'GET /api/avatars/tts/voices';
const statusRoute = 'GET /api/avatars/tts/status';
const saveRoute = `PUT /api/agent/${kira.id}/voice-profile`;
const synthesisRoute = 'POST /api/avatars/tts';

const kiraProfile = {
  id: kira.id, agentType: kira.agentType, callsign: 'Kira', displayName: 'Kira', rank: 'ensign', agencyLevel: 'ensign',
  department: 'medical', state: 'active', tier: 'domain', pool: 'medical', isCrew: true,
  trust: 0.5, trustHistory: [], confidence: 0.8, personality: {}, specialization: [], hebbianConnections: [],
  proactiveCooldown: null, memoryCount: 0, uptime: 0,
  voiceProfile: { voice_name: '', pitch: 0.9, rate: 0.95, volume: 0.8, wake_phrase: '' },
};

// What GET /api/avatars/tts/voices answers under `tts.backend: kokoro` (`_kokoro_voices`, src/probos/routers/avatars.py):
// the 28 rows of KOKORO_VOICE_CATALOGUE, the ship's voice, the 15 role voices of KOKORO_ROLE_VOICES and the two notes,
// copied from the route's answer at S2b's base as data, so the spec needs no backend.
const kokoroVoices = {
  backend: 'kokoro',
  enabled: true,
  current: 'af_heart',
  voices: [
    { name: 'af_heart', lang: 'en-US', gender: 'female', grade: 'A', license: 'Apache-2.0' },
    { name: 'af_alloy', lang: 'en-US', gender: 'female', grade: 'C', license: 'Apache-2.0' },
    { name: 'af_aoede', lang: 'en-US', gender: 'female', grade: 'C+', license: 'Apache-2.0' },
    { name: 'af_bella', lang: 'en-US', gender: 'female', grade: 'A-', license: 'Apache-2.0' },
    { name: 'af_jessica', lang: 'en-US', gender: 'female', grade: 'D', license: 'Apache-2.0' },
    { name: 'af_kore', lang: 'en-US', gender: 'female', grade: 'C+', license: 'Apache-2.0' },
    { name: 'af_nicole', lang: 'en-US', gender: 'female', grade: 'B-', license: 'Apache-2.0' },
    { name: 'af_nova', lang: 'en-US', gender: 'female', grade: 'C', license: 'Apache-2.0' },
    { name: 'af_river', lang: 'en-US', gender: 'female', grade: 'D', license: 'Apache-2.0' },
    { name: 'af_sarah', lang: 'en-US', gender: 'female', grade: 'C+', license: 'Apache-2.0' },
    { name: 'af_sky', lang: 'en-US', gender: 'female', grade: 'C-', license: 'Apache-2.0' },
    { name: 'am_adam', lang: 'en-US', gender: 'male', grade: 'F+', license: 'Apache-2.0' },
    { name: 'am_echo', lang: 'en-US', gender: 'male', grade: 'D', license: 'Apache-2.0' },
    { name: 'am_eric', lang: 'en-US', gender: 'male', grade: 'D', license: 'Apache-2.0' },
    { name: 'am_fenrir', lang: 'en-US', gender: 'male', grade: 'C+', license: 'Apache-2.0' },
    { name: 'am_liam', lang: 'en-US', gender: 'male', grade: 'D', license: 'Apache-2.0' },
    { name: 'am_michael', lang: 'en-US', gender: 'male', grade: 'C+', license: 'Apache-2.0' },
    { name: 'am_onyx', lang: 'en-US', gender: 'male', grade: 'D', license: 'Apache-2.0' },
    { name: 'am_puck', lang: 'en-US', gender: 'male', grade: 'C+', license: 'Apache-2.0' },
    { name: 'am_santa', lang: 'en-US', gender: 'male', grade: 'D-', license: 'Apache-2.0' },
    { name: 'bf_alice', lang: 'en-GB', gender: 'female', grade: 'D', license: 'Apache-2.0' },
    { name: 'bf_emma', lang: 'en-GB', gender: 'female', grade: 'B-', license: 'Apache-2.0' },
    { name: 'bf_isabella', lang: 'en-GB', gender: 'female', grade: 'C', license: 'Apache-2.0' },
    { name: 'bf_lily', lang: 'en-GB', gender: 'female', grade: 'D', license: 'Apache-2.0' },
    { name: 'bm_daniel', lang: 'en-GB', gender: 'male', grade: 'D', license: 'Apache-2.0' },
    { name: 'bm_fable', lang: 'en-GB', gender: 'male', grade: 'C', license: 'Apache-2.0' },
    { name: 'bm_george', lang: 'en-GB', gender: 'male', grade: 'C', license: 'Apache-2.0' },
    { name: 'bm_lewis', lang: 'en-GB', gender: 'male', grade: 'D+', license: 'Apache-2.0' },
  ],
  role_voices: {
    counselor: 'af_bella',
    security_officer: 'am_fenrir',
    diagnostician: 'am_michael',
    pathologist: 'bf_emma',
    surgeon: 'af_sarah',
    pharmacist: 'af_kore',
    architect: 'af_nicole',
    data_analyst: 'af_nova',
    research_specialist: 'af_aoede',
    systems_analyst: 'bf_isabella',
    scout: 'am_puck',
    builder: 'bm_george',
    engineering_officer: 'bm_lewis',
    operations_officer: 'bm_fable',
    training_officer: 'am_liam',
  },
  license_note: "Kokoro-82M's weights and voices are Apache-2.0 (hexgrad/Kokoro-82M). Its model card says it was "
    + 'trained on permissive and public-domain audio and on synthetic audio from closed TTS models; it '
    + 'does not say which audio trained which voice.',
  grade_note: "Grade: the model author's estimate of the quality and quantity of a voice's training data "
    + '(VOICES.md), from A (best) to F.',
};
const kokoroStatus = { enabled: true, backend: 'kokoro', sentence_pipelining_enabled: false };
const browserVoices = { backend: 'browser', current: '', voices: [] };
const browserStatus = { enabled: true, backend: 'browser', sentence_pipelining_enabled: false };

interface AppWindow extends Window {
  __store: {
    getState: () => { connected: boolean; agents: Map<string, unknown> };
  };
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
  if (!baseURL) throw new Error('The isolated ad738f config must supply baseURL');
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

// What the voices and status routes answer now: read when the request arrives, so each test serves its own backend.
let voicesNow: unknown = browserVoices;
let statusNow: unknown = browserStatus;
function serve(voices: unknown, status: unknown): void {
  voicesNow = voices;
  statusNow = status;
}

// Exact keys only. The first nine are the contract's: the reads the page makes when a test opens the profile, the
// picker's voices read, Test's status probe, and the two requests B1 sends (the voice-profile save and the synthesis
// POST). The last three were `deniedHttp` entries of this spec's first run, answered with the empty state as in
// ad1308s2b-band.spec.ts: the app's approval poll reads both request queues (denied, a queue reads as unavailable) and
// the Info tab refreshes the Ward Room DM list when it mounts. The first run also listed `GET /api/config`,
// `/api/lessons/status`, `/api/perception/budget`, `/api/system/extensions` and `/api/voice/health`; they stay denied,
// as in that spec: none is a read of the Voice section.
function fixtures(): Issue1369IsolationOptions['fixtures'] {
  const answer = (body: unknown) => () => body;
  return new Map<string, (request: Request) => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    [`GET /api/agent/${kira.id}/profile`, answer(kiraProfile)],
    [`GET /api/agent/${kira.id}/chat/history`, answer({ memories: [] })],
    ['GET /api/hearing/state', answer({ agents: [], input: null })],
    ['GET /api/recreation/active', answer({ game: null })],
    [voicesRoute, () => voicesNow],
    [statusRoute, () => statusNow],
    [saveRoute, request => request.postDataJSON()],
    [synthesisRoute, answer({ backend: 'disabled', audio_attachment_id: null, mime: null, visemes: [], duration_ms: 0 })],
    ['GET /api/capability-requests/actionable', answer({ view: 'actionable', requests: [] })],
    ['GET /api/skill-requests?status=pending', answer({ requests: [] })],
    ['GET /api/wardroom/dms', answer([])],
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
  if (!baseURL) throw new Error('The isolated ad738f config must supply baseURL');
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [kira], generation, assetPaths, fixtures: fixtures(),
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
const blockedCapabilities = (page: Page) => page.evaluate(
  () => (window as unknown as { __issue1369: { blockedCapabilities: string[] } }).__issue1369.blockedCapabilities,
);

const room = (page: Page): Locator => page.getByRole('region', { name: 'Kira', exact: true });
const voiceSelect = (page: Page): Locator => page.getByRole('combobox', { name: 'Voice selector', exact: true });
const voiceDetails = (page: Page): Locator => page.locator('[data-testid="ad738f-voice-details"]');
const testButton = (page: Page): Locator => room(page).getByRole('button', { name: 'Test', exact: true });

// A request a fixture answered.
const delivered = (key: string) => isolation.deliveries.filter(delivery => delivery.key === key);
// A request the page made, whether a fixture answered it or the helper denied it.
const requested = (key: string): number =>
  delivered(key).length + isolation.deniedHttp.filter(entry => entry.key === key).length;

async function openProfile(page: Page): Promise<void> {
  await page.goto('/#desktop');
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  await expect.poll(() => rosterHolds(page, kira.id)).toBe(true);
  await openEmptyOneToOne(page, kira.id);
  await expect(room(page)).toBeVisible();
  await room(page).getByRole('button', { name: 'Profile', exact: true }).click();
  await expect(voiceSelect(page)).toBeVisible();
}

test('kokoro: the picker lists the catalogue with licences and the chosen id travels', async ({ page }) => {
  serve(kokoroVoices, kokoroStatus);
  await openProfile(page);

  const select = voiceSelect(page);
  const options = select.locator('option');
  await expect(options).toHaveCount(29);
  await expect(options.first()).toHaveText('Role voice (af_bella)');
  await expect(voiceDetails(page)).toContainText('License: Apache-2.0');

  // The premise of the choice: bf_emma is listed, the empty choice is selected, and nothing has been saved or spoken.
  await expect(select.locator('option[value="bf_emma"]')).toHaveCount(1);
  await expect(select).toHaveValue('');
  expect(requested(saveRoute)).toBe(0);
  expect(requested(synthesisRoute)).toBe(0);

  await select.selectOption({ value: 'bf_emma' });
  await expect(select).toHaveValue('bf_emma');
  await expect.poll(() => delivered(saveRoute).length).toBe(1);
  expect(delivered(saveRoute)[0].body).toEqual({
    voice_name: 'bf_emma', pitch: 0.9, rate: 0.95, volume: 0.8, wake_phrase: '', proposal_rationale: '',
  });

  await expect(testButton(page)).toBeVisible();
  await testButton(page).click();
  await expect.poll(() => delivered(synthesisRoute).length).toBe(1);
  expect(delivered(synthesisRoute)[0].body).toMatchObject({ voice_name: 'bf_emma', agent_id: kira.id });
});

test('browser: the picker is as before and Test sends no synthesis request', async ({ page }) => {
  serve(browserVoices, browserStatus);
  await openProfile(page);

  // The voices read was answered with the browser answer. The absences are read again after Test, a later point than
  // that delivery.
  await expect.poll(() => delivered(voicesRoute).length).toBeGreaterThan(0);
  expect(delivered(voicesRoute)[0].response).toEqual(browserVoices);
  const select = voiceSelect(page);
  const expectAsBefore = async (): Promise<void> => {
    await expect(select.locator('option').first()).toHaveText('(global default)');
    await expect(voiceDetails(page)).toHaveCount(0);
    await expect(select).not.toHaveAttribute('aria-describedby', /.*/);
  };
  await expectAsBefore();

  expect(requested(statusRoute)).toBe(0);
  await expect(testButton(page)).toBeVisible();
  await testButton(page).click();
  // The click ran the audition: the one-time status probe (a read) was answered and the browser's own speech was asked
  // to speak. The request Test makes under a server backend is the POST to /api/avatars/tts: none was made.
  await expect.poll(() => delivered(statusRoute).length).toBeGreaterThan(0);
  await expect.poll(() => blockedCapabilities(page)).toContain('speechSynthesis.speak');
  expect(requested(synthesisRoute)).toBe(0);
  await expectAsBefore();
});
