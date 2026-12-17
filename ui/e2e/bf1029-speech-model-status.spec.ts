import { test, expect, type Page, type Request, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { EZRI, KIRA, fixtureAbort, installIssue1369Isolation, type Issue1369IsolationEvidence } from './_helpers';

/* BF-1029 (#1964), M3: what only a real browser shows about the speech-model notice.
 *
 * ProfileChatTab says what the in-browser speech model is doing in one status region named "Speech model status", in the corner above the
 * microphone control: resolving, loading, downloading (percent and size), ready, and a model that stands in because the vessel did not name
 * one (ui/src/audio/transformersStt.ts and transformersSttStatus.ts). Vitest holds the store, the model choice and the wording against
 * fakes (transformersStt.bf1029.test.tsx, ProfileChatTab.bf1029.test.tsx); this spec runs the real module, store and composer in Chromium,
 * with a recording fake in place of each speech worker.
 *
 * B1 (fallback, then the vessel answers): GET /api/voice/health is refused and the speech module is armed. The region says that the default
 * model stands in for now, and worker 0 was told to init it. The vessel then answers with small.en: within 6 s the region says that model is
 * loading, worker 0 is shut down, worker 1 is told to init small.en and this browser remembers it. The ready event of worker 1 shows
 * "is ready", and within 6 s the region is gone.
 * B2 (download percent and size; the menu hides it): the vessel answers and a progress event of 351 MB of 780 MB shows "45% of 780 MB" in a
 * span hidden from assistive technology. A right-click on the microphone control opens its mode menu, which hides the region; a second
 * right-click closes it and the region is back.
 *
 * Hard assertions: the region's text, what each fake worker was posted, the remembered model, the hidden span, the region's absence while the
 * menu is open, that the microphone region (bf1022-mic-status) never renders, and the isolation's evidence. That region is the premise: it
 * takes the corner from this notice, and it renders only after a microphone opens, which needs the settings flag
 * perception.vad_engagement_enabled that no fixture here sets (App.tsx), so each case asserts it absent first. Report-only (an annotation
 * and a file beside the test's output): the Chromium version and, in B2, the region's box against the mic button's box and the viewport.
 *
 * Not shown here: the real Hugging Face download and Cache API, real load times, WebGPU and real inference; the model is hundreds of MB and
 * is never fetched in the lab.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see bf1027-one-call-speaker.spec.ts, whose setup is copied here): it
 * answers a request from an exact `METHOD path?search` fixture or passes an enumerated app asset to the Vite server, gives `/ws/events` a
 * synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything else. The cases install no route of
 * their own. The isolation denies `Worker`, so each case gives the speech module a fake worker through its test seam
 * (_setTransformersWorkerOverride, as meeting-avatars.spec.ts does) and then arms it; the fake records what it is posted and a case
 * delivers the worker's events to it. The vessel's answer is the `GET /api/voice/health` fixture, switched by `healthMode`. Run only with
 * playwright.bf1029.config.ts (port 5231, no proxy). The spec runs against Vite's development modules, not a production build. */

const GENERATION = '10290000000000000000000000000001';
const THREAD = '10290000000000000000000000000002';

const TINY = 'Xenova/whisper-tiny.en';
const SMALL = 'Xenova/whisper-small.en';
const MEMORY_KEY = 'hxi_stt_configured_model';
const REGION_NAME = 'Speech model status';
const MIC_REGION_TESTID = 'bf1022-mic-status';
const HEALTH = 'GET /api/voice/health';

// The wording table of the build prompt (section 3.4); \u2026 is the ellipsis.
const FALLBACK_TEXT = `Using ${TINY} for now: the vessel did not say which speech model is configured. Checking again until it answers.`;
const LOADING_TEXT = `Loading speech model ${SMALL}\u2026`;
const READY_TEXT = `Speech model ${SMALL} is ready.`;
const DETAIL_TEXT = ': 45% of 780 MB';
const DOWNLOADING_TEXT = `Downloading speech model ${SMALL}${DETAIL_TEXT}`;

// A fallback's first retry comes 2 s after it starts, and "ready" is said for 4 s.
const WITHIN_MS = 6000;

interface AppWindow extends Window {
  __store: {
    getState: () => {
      connected: boolean;
      agents: Map<string, unknown>;
      setChatThread: (thread: unknown) => void;
      setThreadForAgent: (agentId: string, threadId: string) => void;
      openAgentProfile: (agentId: string) => void;
    };
  };
  // What each fake speech worker was posted (by creation order), the workers, and whether the microphone region ever rendered.
  __bf1029: { posted: unknown[][]; workers: EventTarget[]; micRegionSeen: boolean };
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
  if (!baseURL) throw new Error('The isolated bf1029 config must supply baseURL');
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
    const warmUp = await context.newPage();
    await warmUp.goto('/#desktop', { waitUntil: 'networkidle', timeout: 120_000 });
    await expect.poll(missingDependencyFiles, {
      message: 'Vite has not published its optimized dependencies under node_modules/.vite/deps',
      timeout: 90_000,
    }).toEqual([]);
  } finally {
    await context.close();
  }
});

const emptyHearing = { agents: [], input: null };

const telemetry: { profile: Record<string, unknown> } = JSON.parse(
  readFileSync(new URL('./fixtures/issue1370-telemetry.json', import.meta.url), 'utf8'),
);
const ezriProfile = { ...telemetry.profile, id: EZRI.id, callsign: 'Ezri', displayName: 'Ezri', rank: 'lieutenant', trust: 0.72 };

// GET /api/config, which the app reads when it mounts: a snapshot with no sections is a valid answer (isConfigSnapshot).
const configSnapshot = {
  config: { system: { name: 'Fixture', version: '0.0.0', log_level: 'INFO' } },
  secret_present: {}, sections: [], domain_counts: {}, domain_order: [], section_count: 0,
  config_path: 'fixture.yaml', uptime_seconds: 1, csrf_token: 'fixture',
};

// The 1:1 thread with Ezri, as the store holds it and as GET /api/threads/{id} answers it (AD791aChatThreadView): no call is live.
const dmThread = {
  id: THREAD, title: 'Ezri', participants: ['captain', EZRI.id], created_at: 1_789_436_000, last_active_at: 1_789_437_001,
  pinned: false, archived: false, metadata: {},
};

// What GET /api/voice/health answers: the vessel's speech settings, or a refused connection (the vessel did not answer). Reset to
// 'answer' by beforeEach; the speech module and the composer both read the one fixture.
type HealthMode = 'answer' | 'abort';
let healthMode: HealthMode;
const healthAnswer = (): unknown => healthMode === 'answer'
  ? { primary_stt: 'transformers', engine: 'transformers', backend_available: true, healthy: true, model: SMALL }
  : fixtureAbort('connectionrefused');

// Exact keys only: the first-load reads of bf1027-one-call-speaker.spec.ts (the app, and the 1:1 chat when a test opens Ezri's thread;
// reads only, this spec writes nothing) and the vessel's speech settings. A read without a fixture is denied and fails the test.
function fixtures(): Map<string, (request: Request) => unknown> {
  const answer = (body: unknown) => () => body;
  return new Map<string, (request: Request) => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    [`GET /api/agent/${EZRI.id}/profile`, answer(ezriProfile)],
    [`GET /api/agent/${EZRI.id}/chat/history`, answer({ memories: [] })],
    ['GET /api/hearing/state', answer(emptyHearing)],
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/capability-requests/actionable', answer({ view: 'actionable', requests: [] })],
    ['GET /api/skill-requests?status=pending', answer({ requests: [] })],
    [`GET /api/threads/${THREAD}/messages?limit=200`, answer({ thread_id: THREAD, messages: [] })],
    [`GET /api/threads/${THREAD}`, answer(dmThread)],
    [`GET /api/artifacts/thread/${THREAD}?limit=1001`, answer({ thread_id: THREAD, artifacts: [] })],
    ['GET /api/wardroom/dms', answer([])],
    ['GET /api/threads?include_archived=false&limit=100', answer({ threads: [] })],
    ['GET /api/threads/summaries', answer({ summaries: {} })],
    ['GET /api/system/extensions', answer({ commercial_loaded: false, providers: [], hooks: [], pre_intent_auth_hooks: [] })],
    ['GET /api/perception/budget', answer({
      session_id: 'fixture', calls_this_session: {}, calls_today: {}, total_session: 0, total_today: 0,
      session_ceiling_estimate: 0, next_allowed_in_seconds: 0, consumer_wired: false,
    })],
    [HEALTH, healthAnswer],
    ['GET /api/lessons/status', answer({ enabled: false, agents: [], timeline_id: null, lesson: null })],
    ['GET /api/config', answer(configSnapshot)],
    ['GET /api/avatars/tts/status', answer({ enabled: true, backend: 'kokoro', sentence_pipelining_enabled: false })],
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
let page: Page;

// The page is created before the isolation is installed: its init scripts read localStorage, which the blank document of a new page denies.
test.beforeEach(async ({ context, baseURL }) => {
  if (!baseURL) throw new Error('The isolated bf1029 config must supply baseURL');
  healthMode = 'answer';
  page = await context.newPage();
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [EZRI, KIRA], generation: GENERATION, assetPaths, fixtures: fixtures(),
  });
  // The welcome card covers the whole window on a first visit; every test starts as a returning user.
  await context.addInitScript(() => localStorage.setItem('hxi_seen_intro', 'true'));
});

const WRITE_REQUEST = /^(POST|PUT|PATCH|DELETE) /;

test.afterEach(async ({}, testInfo) => {
  const delivered = isolation.deliveries.map(delivery => delivery.key);
  const denied = isolation.deniedHttp.map(entry => entry.key);
  await attachJson(testInfo, 'isolation', {
    deniedHttp: denied,
    deniedSockets: isolation.deniedSockets,
    deliveries: delivered,
    // How each read of the vessel's speech settings was answered, in order: `aborted` is the vessel not answering.
    healthReads: isolation.deliveries.filter(delivery => delivery.key === HEALTH).map(delivery => delivery.response),
  });
  expect(isolation.escapedHttp).toEqual([]);
  expect(isolation.escapedSockets).toEqual([]);
  expect(isolation.browserErrors).toEqual([]);
  expect(denied, 'no read was denied: every read the journey made has a fixture').toEqual([]);
  // A check over an empty record proves nothing: the journey reached the fixtured server before the record is read.
  expect(delivered, `the journey reached the fixtured server at ${HEALTH}`).toContain(HEALTH);
  expect(
    [...delivered, ...denied].filter(key => WRITE_REQUEST.test(key)),
    'no write request was delivered or denied',
  ).toEqual([]);
});

const region = () => page.getByRole('status', { name: REGION_NAME });
const micButton = () => page.getByRole('button', { name: 'Voice input', exact: true });
const micRegion = () => page.getByTestId(MIC_REGION_TESTID);

async function openApp(): Promise<void> {
  await page.goto('/#desktop');
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  await expect.poll(
    () => page.evaluate(id => (window as unknown as AppWindow).__store.getState().agents.has(id), EZRI.id),
  ).toBe(true);
}

// Ezri's 1:1 as the server holds it (no call live), opened the way bf1027-one-call-speaker.spec.ts opens a chat: the composer and its
// microphone control show.
async function openChat(): Promise<void> {
  await openApp();
  await page.evaluate(({ thread, agent }) => {
    const state = (window as unknown as AppWindow).__store.getState();
    state.setChatThread(thread);
    state.setThreadForAgent(agent, thread.id);
    state.openAgentProfile(agent);
  }, { thread: dmThread, agent: EZRI.id });
  await expect(page.getByPlaceholder('Message...'), 'the chat composer shows').toBeVisible();
  await expect(micButton(), 'the composer shows the microphone control').toBeVisible();
}

// The vessel answers (or not), the speech module gets a recording fake in place of each worker the isolation denies, and it is armed the
// way the composer and the call arm it. The page also starts watching for the microphone region: a mutation observer over every node
// added, so that "never rendered" covers every moment of the case and not only the moments a test looks.
async function armSpeech(mode: HealthMode): Promise<void> {
  healthMode = mode;
  await page.evaluate(async selector => {
    const speech = await import('/src/audio/transformersStt.ts');
    const probe = { posted: [] as unknown[][], workers: [] as EventTarget[], micRegionSeen: false };
    (window as unknown as AppWindow).__bf1029 = probe;
    probe.micRegionSeen = document.querySelector(selector) !== null;
    new MutationObserver(records => {
      for (const record of records) {
        for (const node of record.addedNodes) {
          if (node instanceof Element && (node.matches(selector) || node.querySelector(selector) !== null)) probe.micRegionSeen = true;
        }
      }
    }).observe(document.documentElement, { childList: true, subtree: true });
    speech._setTransformersWorkerOverride(() => {
      const index = probe.workers.length;
      const worker = new EventTarget() as EventTarget & { postMessage: (message: unknown) => void; terminate: () => void };
      probe.posted[index] = [];
      worker.postMessage = message => { probe.posted[index].push(message); };
      worker.terminate = () => {};
      probe.workers.push(worker);
      return worker;
    });
    speech.armTransformersStt();
  }, `[data-testid="${MIC_REGION_TESTID}"]`);
}

const posted = (): Promise<unknown[][]> => page.evaluate(() => (window as unknown as AppWindow).__bf1029.posted);
const micRegionEverShown = (): Promise<boolean> => page.evaluate(() => (window as unknown as AppWindow).__bf1029.micRegionSeen);
const remembered = (): Promise<string | null> => page.evaluate(key => localStorage.getItem(key), MEMORY_KEY);

// A message of the speech worker's own stream, delivered to one fake worker as the real worker's would be.
const deliver = (worker: number, data: unknown): Promise<void> => page.evaluate(
  ({ index, message }) => {
    (window as unknown as AppWindow).__bf1029.workers[index].dispatchEvent(new MessageEvent('message', { data: message }));
  },
  { index: worker, message: data },
);

interface Box { x: number; y: number; width: number; height: number }
const overlaps = (a: Box, b: Box): boolean => a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;

test('B1 the vessel does not answer: the default model stands in and the region says so; when the vessel answers, the configured model replaces it', async ({ browser }, testInfo) => {
  // A cold Vite start can take most of 45 s before the app connects.
  test.setTimeout(120_000);
  await openChat();
  await armSpeech('abort');
  await expect(micRegion(), 'the microphone region stays out of the way').toHaveCount(0);
  await expect(region(), 'the default model stands in and the region says why').toHaveText(FALLBACK_TEXT);
  expect(await posted(), 'worker 0 was told to init the default model').toEqual([[{ type: 'init', model: TINY }]]);

  healthMode = 'answer';
  await expect(region(), 'within 6 s of the vessel answering, the region says the configured model loads').toHaveText(LOADING_TEXT, { timeout: WITHIN_MS });
  expect(await posted(), 'worker 0 was shut down and worker 1 was told to init the configured model').toEqual([
    [{ type: 'init', model: TINY }, { type: 'shutdown' }],
    [{ type: 'init', model: SMALL }],
  ]);
  expect(await remembered(), 'this browser remembers the configured model').toBe(SMALL);

  await deliver(1, { type: 'progress', event: { status: 'ready', name: SMALL } });
  await expect(region(), 'the configured model is ready').toHaveText(READY_TEXT);
  await expect(region(), 'within 6 s the ready line is gone').toHaveCount(0, { timeout: WITHIN_MS });
  expect(await micRegionEverShown(), 'the microphone region never rendered').toBe(false);
  await reportOnly(testInfo, 'chromium-version', browser.version());
});

test('B2 a download shows its percent and size, hidden from assistive technology; the open mic menu hides the region', async ({ browser }, testInfo) => {
  test.setTimeout(120_000);
  await openChat();
  await armSpeech('answer');
  await expect(micRegion(), 'the microphone region stays out of the way').toHaveCount(0);
  await expect(region(), 'the vessel named the model and it loads').toHaveText(LOADING_TEXT);
  expect(await posted(), 'worker 0 was told to init the configured model').toEqual([[{ type: 'init', model: SMALL }]]);

  // A sized file: its first event has loaded below total, so it moves the fraction and the total is the size.
  await deliver(0, {
    type: 'progress',
    event: { status: 'progress', name: SMALL, file: 'onnx/encoder_model_quantized.onnx', loaded: 351_000_000, total: 780_000_000 },
  });
  await expect(region(), 'the region names the download, its percent and its size').toHaveText(DOWNLOADING_TEXT);
  const detail = region().locator('span[aria-hidden="true"]');
  await expect(detail, 'the percent and size are in a span hidden from assistive technology').toHaveText(DETAIL_TEXT);

  const regionBox = await region().boundingBox();
  const micBox = await micButton().boundingBox();
  const viewport = page.viewportSize();
  const measurement = {
    regionBox, micBox, viewport,
    overlap: regionBox && micBox ? overlaps(regionBox, micBox) : null,
    rightEdgeInsideViewport: regionBox && viewport ? regionBox.x + regionBox.width <= viewport.width : null,
  };

  await micButton().click({ button: 'right' });
  await expect(page.getByTestId('profile-chat-mic-mode-menu'), 'a right-click opens the mic menu').toBeVisible();
  await expect(region(), 'the open menu hides the region').toHaveCount(0);
  await micButton().click({ button: 'right' });
  await expect(page.getByTestId('profile-chat-mic-mode-menu'), 'a second right-click closes the mic menu').toHaveCount(0);
  await expect(region(), 'with the menu closed the region is back').toHaveText(DOWNLOADING_TEXT);
  expect(await micRegionEverShown(), 'the microphone region never rendered').toBe(false);

  await reportOnly(testInfo, 'chromium-version', browser.version());
  await reportOnly(testInfo, 'region box and mic button box', JSON.stringify({ regionBox, micBox }));
  await reportOnly(testInfo, 'viewport', JSON.stringify(viewport));
  await reportOnly(testInfo, 'region overlaps the mic button', String(measurement.overlap));
  await reportOnly(testInfo, 'region right edge inside the viewport', String(measurement.rightEdgeInsideViewport));
  console.log(`BF1029 B2 ${JSON.stringify(measurement)}`);
});
