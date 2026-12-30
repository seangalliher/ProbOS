import { test, expect, type Browser, type Locator, type Page, type TestInfo } from '@playwright/test';
import { existsSync, readdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { EZRI, KIRA, fixtureStatus, installIssue1369Isolation, type Issue1369IsolationEvidence } from './_helpers';

/* BF-1064 (#2153), M1: what only a real browser can show about the capability request card's decision buttons.
 *
 * While a decision or a queue read is in flight the card natively disables Approve, Retry fulfilment and Deny. A focused button that
 * becomes disabled can lose focus to `body` (the HTML focus fixup rule), and a request that then leaves the queue never reaches the host's
 * `onRetired`, so keyboard focus stays on `body`. jsdom keeps focus on a disabled element, so only a browser shows it.
 *
 * E1 to E4 focus Approve, start a request (Enter sends the decide POST; in E4 the page starts a queue GET), hold it open at the fixture,
 * sample `document.activeElement` after a double requestAnimationFrame (and again after a pause), release the request, and sample where
 * focus lands. E1 is the Bridge Approvals dialog (a 404 that empties the queue), E2 the Service Record (a 404 and a success), E3 the chat
 * inline card (a 404 and a success), E4 the Service Record under a queue read with no decision. Their assertions on the held focus, the
 * landing and the decide count are the post-fix expectations (every hold sample is Approve, every release lands on its target), made with
 * `expect.soft` so a failing one does not stop the walk before its release.
 *
 * BF-1157 (#2034 F225) adds three cases. E5 (the Service Record) samples a focused field while a queue GET is held and after that read
 * fails. E6 (the Service Record) samples a focused field while a decide POST is held, then goes over the fields with Shift+Tab. E7 (the
 * Approvals dialog) samples Approve and Deny after a failed read. Those samples are soft assertions. E6's Shift+Tab steps and its focus
 * after the 404 are hard, and so is what a field takes or keeps and what a press or Escape does. A hard failure in E5 or E6 before the
 * release leaves the held request to the teardown, which answers it.
 *
 * BF-1173 (#2034 F454) adds two cases in the Approvals dialog, with a request that is approved and waits for its fulfilment. E8 samples
 * the focus after another surface's approval has removed the focused control, and then presses Escape. E9 does it after a press of Deny
 * that finds the request approved, and then presses Enter and Tab. The focus samples are soft assertions. No request is held in either.
 * Their decision rule is section 7 of
 * prompts/bf-1173-a-control-that-leaves-the-capability-request-card-keeps-the-focus-on-the-card.md.
 *
 * Run on the unfixed tree, a failing focus assertion is the measurement; the decision rule is section 5 of
 * prompts/bf-1064-pending-decision-focus.md for E1 to E4 and section 7 of
 * prompts/bf-1157-the-request-cards-fields-and-buttons-keep-their-focus.md for E5 to E7. E5 to E7 report the Chromium version, their
 * samples and the control's attributes. Report-only in E1 to E4 (an annotation and a file beside the test's output): the Chromium version,
 * the focusout events on the card (by phase: press, hold, release), the pressed button's disabled, aria-disabled and aria-busy during the
 * hold, and Approve's box at rest; the measurement file also lists every focusin and every programmatic focus() call with its caller.
 *
 * Backend-free, through the isolation helper of the issue-1369 specs (see ad1312s4-administration.spec.ts, whose setup is copied here):
 * it answers a request from an exact `METHOD path?search` fixture or passes an enumerated app asset to the Vite server, gives
 * `/ws/events` a synthetic `state_snapshot` and the HMR socket a synthetic `connected` frame, and denies everything else. A held request
 * is an async fixture of that map (never `page.route`, whose answers escape the helper's `allowedRequests`). Each test ends with
 * `escapedHttp`, `escapedSockets`, `browserErrors` and `deniedHttp` empty, no write request other than a decision delivered or denied,
 * and the request that anchors the test delivered. The decide POST is the one write: its fixture waits for a promise the test settles.
 * Run only with playwright.bf1064.config.ts (port 5225, no proxy). The spec runs against Vite's development modules, not a production build. */

const generation = '10640000000000000000000000000001';
const telemetry: { profile: Record<string, unknown> } = JSON.parse(
  readFileSync(new URL('./fixtures/issue1370-telemetry.json', import.meta.url), 'utf8'),
);
const ezriProfile = {
  ...telemetry.profile, id: EZRI.id, callsign: 'Ezri', displayName: 'Ezri', rank: 'lieutenant', trust: 0.72, proactiveCooldown: 300,
};

// The chat case: a DM thread with Ezri, the continue request she filed in it, and her notice message. The notice text is a local copy
// of NO_WORK and TAIL in InlineCapabilityApproval.tsx (parseContinueApprovalNotice reads the request id from its end, and the id is a UUID).
const DM_THREAD = '10640000000000000000000000000003';
const CONTINUE_ID = '10640000-0000-4000-8000-000000000003';
const NOTICE = 'I have stopped and need your approval to keep going \u2014 this turn reached its step limit before I had anything to report back. '
  + 'The task is still open. Approve the pending request in the Bridge and I will pick up from exactly where this stopped. '
  + `(Request ${CONTINUE_ID}.)`;

// The blur of a button that became disabled may land after a rendering update: a second hold sample is taken after this pause.
const HOLD_DWELL_MS = 250;

interface AppState {
  connected: boolean;
  agents: Map<string, { callsign: string }>;
  openPersonnelConsole: (agentId?: string) => void;
  openAgentProfile: (agentId: string) => void;
  setThreadForAgent: (agentId: string, threadId: string) => void;
  refreshPendingApprovals: (options?: { queues?: readonly string[] }) => Promise<void>;
}

interface AppWindow extends Window {
  __store: { getState: () => AppState };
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
  if (!baseURL) throw new Error('The isolated bf1064 config must supply baseURL');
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

const QUEUE = 'GET /api/capability-requests/actionable';
const RECORD = `GET /api/crew/${EZRI.id}/record`;
const PROFILE = `GET /api/agent/${EZRI.id}/profile`;
const DECIDE_EZRI = 'POST /api/capability-requests/request-ezri-1/decide';
const DECIDE_CONTINUE = `POST /api/capability-requests/${CONTINUE_ID}/decide`;
const THREAD_MESSAGES = `GET /api/threads/${DM_THREAD}/messages?limit=200`;
const THREAD_READ = `GET /api/threads/${DM_THREAD}`;
const THREAD_ARTIFACTS = `GET /api/artifacts/thread/${DM_THREAD}?limit=1001`;

// GET /api/config, which the app reads when it mounts: a snapshot with no sections is a valid answer (isConfigSnapshot).
const configSnapshot = {
  config: { system: { name: 'Fixture', version: '0.0.0', log_level: 'INFO' } },
  secret_present: {}, sections: [], domain_counts: {}, domain_order: [], section_count: 0,
  config_path: 'fixture.yaml', uptime_seconds: 1, csrf_token: 'fixture',
};

// The Personnel roster (the shape of CrewPersonnelConsole.test.tsx): two people, Ezri first in her department's group.
const personnelRoster = {
  crew: [
    {
      agent_id: EZRI.id, agent_type: 'science_officer', callsign: 'Ezri', post: 'Science Officer',
      department: 'science', rank: 'lieutenant', assigned: true, billet_state: 'billeted',
    },
    {
      agent_id: KIRA.id, agent_type: 'security_chief', callsign: 'Kira', post: 'Security Chief',
      department: 'security', rank: 'commander', assigned: true, billet_state: 'billeted',
    },
  ],
  count: 2,
};

// Ezri's service record, in the members isCrewRecord accepts: a trust, three cognitive skills, a duty, an assignment and a billet.
const ezriRecord = {
  agent_id: EZRI.id, callsign: 'Ezri', department: 'science', rank: 'lieutenant', agency_level: 'lieutenant', trust: 0.7523,
  skill_count: 2, cognitive_skill_count: 3, tool_count: 3, duty_count: 1, episode_count: 4,
  cognitive_skills: [
    { skill_id: 'summarize', name: 'summarize', description: 'Condense a long report' },
    { skill_id: 'triage', name: 'triage', description: 'Rank incoming requests' },
    { skill_id: 'forecast', name: 'forecast', description: 'Project a trend forward' },
  ],
  tools: ['file_reader', 'web_search', 'db_query'],
  duties: [{ duty_id: 'sensor-sweep', description: 'Sweep the sensor array', interval_seconds: 3600, priority: 3 }],
  active_assignments: [{ id: 'assignment-1', title: 'Survey the nebula', status: 'active' }],
  billet: { billet_id: 'science-officer', title: 'Science Officer', qualified: true, missing_qualifications: [] },
  vision_capable: false,
};

// What GET /api/agent/{id}/capabilities lists for Ezri (isCapabilitiesBody): the tool and the skill with a restriction on file, and a
// mesh capability she serves, two she may request and one that is restricted.
const mesh = (id: string, served: boolean, granted: boolean, source: string, requiresConsensus = false) => ({
  id, name: id, description: `Mesh capability ${id}`, requires_consensus: requiresConsensus, tier: 'core', origin: 'built_in',
  reachable: true, served, granted, source,
});
const capabilities = {
  tools: [
    { id: 'file_reader', name: 'file_reader', granted: true, source: 'grant', origin: 'built_in', permission: 'read', grant_id: 'grant-file-reader' },
    { id: 'web_search', name: 'web_search', granted: true, source: 'grant', origin: 'built_in', permission: 'read', grant_id: 'grant-web-search' },
    { id: 'db_query', name: 'db_query', granted: false, source: 'restriction', origin: 'built_in', permission: 'read', grant_id: 'restriction-db-query' },
  ],
  skills: [
    { id: 'summarize', name: 'summarize', granted: true, source: 'dept_default' },
    { id: 'triage', name: 'triage', granted: true, source: 'grant' },
    { id: 'forecast', name: 'forecast', granted: false, source: 'restriction' },
  ],
  mesh_intents: [
    mesh('do_science', true, true, 'role_default'),
    mesh('run_python', false, true, 'role_default'),
    mesh('consensus_write', false, true, 'role_default', true),
    mesh('web_fetch', false, false, 'restriction'),
  ],
};

// Tool certifications (isCertificationsPayload), skills (isSkillsPayload) and the skill registry (isRegistryPayload).
const ezriCertifications = {
  certifications: [
    { grant_id: 'grant-file-reader', tool_id: 'file_reader', permission: 'read', is_restriction: false, reason: 'Standing duty', issued_by: 'captain' },
    { grant_id: 'restriction-db-query', tool_id: 'db_query', permission: 'read', is_restriction: true, reason: 'Under review', issued_by: 'captain' },
  ],
};
const ezriSkills = {
  skills: [
    { skill_id: 'navigation', name: 'Navigation', category: 'core', proficiency: 3, proficiency_label: 'APPLY' },
    { skill_id: 'spectroscopy', name: 'Spectroscopy', category: 'science', proficiency: 2, proficiency_label: 'ASSIST' },
  ],
};
const skillRegistry = {
  skills: [
    { skill_id: 'navigation', name: 'Navigation', category: 'core' },
    { skill_id: 'spectroscopy', name: 'Spectroscopy', category: 'science' },
    { skill_id: 'triage', name: 'Triage', category: 'medical' },
  ],
};

// A pending capability request for Ezri (isCapabilityRequestView: a pending request cannot be retried). Approving a grant is a decision only.
const ezriRequest = {
  id: 'request-ezri-1', agent_id: EZRI.id, kind: 'grant', target: 'web_fetch', rationale: 'Needed to read the survey archive',
  work_item_id: null, status: 'pending', created_at: 1_789_437_000, decided_at: null, decided_by: '', decision_reason: '',
  payload: null, can_retry_fulfilment: false,
};

// BF-1157: the same request as an action, which can carry a standing approval, and the policy that allows one.
const standingRequest = {
  ...ezriRequest, kind: 'action', target: 'browser.click',
  payload: {
    tool_id: 'browser', action: 'click', params: { selector: '#send' }, scope_key: 'example.test', session_id: null, thread_id: 'thread-a',
  },
};
const standingPolicy = { standing_rules_enabled: true, standing_rule_max_ttl_hours: 12, standing_rule_default_ttl_hours: 24 };

// The request behind the notice: the chat card shows only a continue request whose payload names this thread (matchesMessage).
const continueRequest = {
  id: CONTINUE_ID, agent_id: EZRI.id, kind: 'continue', target: 'Continue the survey of the nebula',
  rationale: 'The turn reached its step limit with the task still open', work_item_id: null, status: 'pending',
  created_at: 1_789_437_000, decided_at: null, decided_by: '', decision_reason: '',
  payload: { tool_id: 'dm_agentic', action: 'continue', params: {}, scope_key: '', session_id: null, thread_id: DM_THREAD },
  can_retry_fulfilment: false,
};

// The notice as the thread's transcript read returns it (repairThreadMessages: exactly these keys, role 'agent' for her).
const dmTranscript = {
  thread_id: DM_THREAD,
  messages: [{
    id: 'message-notice-1', thread_id: DM_THREAD, author_id: EZRI.id, role: 'agent', body: NOTICE, created_at: 1_789_437_001, metadata: {},
  }],
};

// The thread itself (readThreadPresence needs its id and a list of participants; AD791aChatThreadView) and its artifacts
// (fetchThreadArtifacts: exactly thread_id and artifacts).
const dmThread = {
  id: DM_THREAD, title: 'Ezri', participants: ['captain', EZRI.id], created_at: 1_789_436_000, last_active_at: 1_789_437_001,
  pinned: false, archived: false, metadata: {},
};
const noArtifacts = { thread_id: DM_THREAD, artifacts: [] };

interface Deferred<T> { promise: Promise<T>; resolve: (value: T) => void }

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(settle => { resolve = settle; });
  return { promise, resolve };
}

type Verdict = 'ok' | 'gone';

// What the fixtures answer, reset by beforeEach: the queue's rows, the promise a decide POST waits for (the test settles it with the
// answer), an optional promise the next queue GET waits for (E4), and how many of each reached the fixture.
let queueRows: unknown[];
let decideGate: Deferred<Verdict>;
let queueGate: Deferred<void> | null;
let decideArrivals: number;
let heldReads: number;
// BF-1157: the held queue GET (the teardown answers it too), whether a queue GET is answered with a 503, and whether the policy is on.
let heldGate: Deferred<void> | null;
let readsFail: boolean;
let standingOn: boolean;

async function queueAnswer(): Promise<unknown> {
  const gate = queueGate;
  if (gate) {
    queueGate = null;
    heldReads += 1;
    await gate.promise;
  }
  return readsFail ? fixtureStatus(503, { detail: 'down' }) : { view: 'actionable', requests: queueRows };
}

// An approval's receipt (parseCapabilityDecision): the same request, fulfilled and decided by the Captain; or the 404 of a request gone.
const decisionAnswer = (row: Record<string, unknown>) => async (): Promise<unknown> => {
  decideArrivals += 1;
  if (await decideGate.promise === 'gone') return fixtureStatus(404, { detail: 'gone' });
  return {
    request: { ...row, status: 'fulfilled', decided_at: 1_789_437_100, decided_by: 'captain', can_retry_fulfilment: false },
    fulfilled: true,
  };
};

// Exact keys only: the first-load entries of ad1312s4-administration.spec.ts (each answers a read that the app, the Bridge, the Ward Room,
// the Work Board or the quarters make when a test opens them), Personnel's reads, and this spec's own: the queue, the two decisions and the
// DM thread's reads (its transcript, the thread and its artifacts). The Metrics, Locker and crew-picker reads of that spec are not made
// by these walks.
function fixtures(): Map<string, () => unknown> {
  const answer = (body: unknown) => () => body;
  return new Map<string, () => unknown>([
    ['GET /api/config/avatars-enabled', answer({ enabled: false })],
    [PROFILE, answer(ezriProfile)],
    [`GET /api/agent/${EZRI.id}/chat/history`, answer({ memories: [] })],
    ['GET /api/hearing/state', answer(emptyHearing)],
    ['GET /api/recreation/active', answer({ game: null })],
    ['GET /api/build/queue', answer({ status: 'ok', items: [], active_count: 0 })],
    [QUEUE, queueAnswer],
    [DECIDE_EZRI, decisionAnswer(ezriRequest)],
    [DECIDE_CONTINUE, decisionAnswer(continueRequest)],
    [THREAD_MESSAGES, answer(dmTranscript)],
    [THREAD_READ, answer(dmThread)],
    [THREAD_ARTIFACTS, answer(noArtifacts)],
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
    ['GET /api/threads?include_archived=false&limit=100', answer({ threads: [] })],
    ['GET /api/threads/summaries', answer({ summaries: {} })],
    ['GET /api/system/extensions', answer({ commercial_loaded: false, providers: [], hooks: [], pre_intent_auth_hooks: [] })],
    ['GET /api/perception/budget', answer({
      session_id: 'fixture', calls_this_session: {}, calls_today: {}, total_session: 0, total_today: 0,
      session_ceiling_estimate: 0, next_allowed_in_seconds: 0, consumer_wired: false,
    })],
    ['GET /api/voice/health', answer({ primary_stt: 'browser', engine: 'browser', backend_available: false, healthy: false })],
    ['GET /api/lessons/status', answer({ enabled: false, agents: [], timeline_id: null, lesson: null })],
    ['GET /api/templates', answer({ templates: [] })],
    [`GET /api/work-items?assigned_to=${EZRI.id}&limit=101`, answer(emptyWorkPage)],
    [`GET /api/work-items?assigned_to=${EZRI.id}&status=done&limit=11`, answer(emptyWorkPage)],
    ['GET /api/config', () => (standingOn
      ? { ...configSnapshot, config: { ...configSnapshot.config, approval_inbox: standingPolicy } } : configSnapshot)],
    ['GET /api/system/services', answer({ services: [] })],
    ['GET /api/crew/roster', answer(personnelRoster)],
    [RECORD, answer(ezriRecord)],
    [`GET /api/agent/${EZRI.id}/capabilities`, answer(capabilities)],
    [`GET /api/crew/${EZRI.id}/tools`, answer(ezriCertifications)],
    [`GET /api/crew/${EZRI.id}/skills`, answer(ezriSkills)],
    ['GET /api/skills/registry', answer(skillRegistry)],
    [`GET /api/crew/${EZRI.id}/standing-orders`, answer({ tiers: [] })],
    [`GET /api/crew/${EZRI.id}/directives`, answer({ directives: [] })],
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
  if (!baseURL) throw new Error('The isolated bf1064 config must supply baseURL');
  queueRows = [ezriRequest];
  decideGate = deferred<Verdict>();
  queueGate = null;
  decideArrivals = 0;
  heldReads = 0;
  heldGate = null;
  readsFail = false;
  standingOn = false;
  isolation = await installIssue1369Isolation(context, {
    baseURL, agents: [EZRI, KIRA], generation, assetPaths, fixtures: fixtures(),
  });
  // The welcome card covers the whole window on a first visit; every test starts as a returning user.
  await context.addInitScript(() => localStorage.setItem('hxi_seen_intro', 'true'));
});

const WRITE_REQUEST = /^(POST|PUT|PATCH|DELETE) /;
const DECIDE_REQUEST = /^POST \/api\/capability-requests\/[^/]+\/decide$/;

test.afterEach(async ({}, testInfo) => {
  // A request still held at a fixture is answered before the context closes.
  decideGate.resolve('gone');
  heldGate?.resolve();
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
    [...delivered, ...denied].filter(key => WRITE_REQUEST.test(key) && !DECIDE_REQUEST.test(key)),
    'no write request other than a decision was delivered or denied',
  ).toEqual([]);
});

const decideDeliveries = (): number => isolation.deliveries.filter(delivery => DECIDE_REQUEST.test(delivery.key)).length;

const rosterHolds = (page: Page, agentId: string) => page.evaluate(
  id => (window as unknown as AppWindow).__store.getState().agents.has(id), agentId,
);

const launcher = (page: Page): Locator => page.locator('#bridge-launcher');
const bridge = (page: Page): Locator => page.locator('#bridge-panel');
const personnelConsole = (page: Page): Locator => page.locator('[data-testid="personnel-console"]');

async function openApp(page: Page): Promise<void> {
  await page.goto('/#desktop');
  // The first test of a run waits for Vite to transform and pre-bundle the app.
  await expect.poll(
    () => page.evaluate(() => (window as unknown as AppWindow).__store?.getState().connected === true),
    { timeout: 45_000 },
  ).toBe(true);
  await expect.poll(() => rosterHolds(page, EZRI.id)).toBe(true);
}

// The Approvals dialog, opened from the Bridge by keyboard.
async function openApprovals(page: Page): Promise<Locator> {
  await openApp(page);
  await launcher(page).focus();
  await expect(launcher(page)).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(bridge(page), 'the Bridge is open').not.toHaveAttribute('inert');
  const row = bridge(page).getByTestId('bridge-approval-row');
  await expect(row, 'the Bridge lists the pending request').toHaveCount(1);
  await row.focus();
  await expect(row).toBeFocused();
  await page.keyboard.press('Enter');
  const dialog = page.getByTestId('approvals-center-panel');
  await expect(dialog, 'the Approvals dialog is open and holds focus').toBeFocused();
  return dialog;
}

// Ezri's service record with her pending request listed in its section.
async function openServiceRecord(page: Page): Promise<{ region: Locator; approve: Locator }> {
  await openApp(page);
  await page.evaluate(id => (window as unknown as AppWindow).__store.getState().openPersonnelConsole(id), EZRI.id);
  const region = personnelConsole(page).getByRole('region', { name: 'Pending capability requests' });
  await expect(region.getByTestId('capability-request-card'), "the record lists Ezri's pending request").toHaveCount(1);
  return { region, approve: region.getByRole('button', { name: 'Approve', exact: true }) };
}

// A double requestAnimationFrame (a rendering update has run since the request reached the fixture), then the element that holds focus:
// its aria-label, else its tag name. A pause first, when given.
const sampleFocus = (page: Page, pauseMs = 0): Promise<string> => page.evaluate(
  pause => new Promise<string>(resolve => {
    const read = (): void => {
      const active = document.activeElement;
      resolve(active?.getAttribute('aria-label') ?? active?.tagName ?? 'none');
    };
    const frames = (): void => { requestAnimationFrame(() => requestAnimationFrame(read)); };
    if (pause > 0) setTimeout(frames, pause); else frames();
  }),
  pauseMs,
);

interface FocusOut { phase: string; target: string; to: string | null }
interface FocusIn { phase: string; target: string }
interface FocusCall { phase: string; target: string; caller: string }

// Records the focusout events whose target lies inside a request card (the card or its status), every focusin of the document, and every
// programmatic focus() call with its first stack frames, each tagged with the phase the test is in.
const recordFocusOut = (page: Page): Promise<void> => page.evaluate(() => {
  const state = { phase: 'press', events: [] as FocusOut[], arrivals: [] as FocusIn[], calls: [] as FocusCall[] };
  (window as unknown as { __bf1064: typeof state }).__bf1064 = state;
  const describe = (node: EventTarget | null): string | null => (
    node instanceof Element ? node.getAttribute('aria-label') ?? node.tagName : null
  );
  document.addEventListener('focusout', event => {
    const { target } = event;
    if (target instanceof Element && target.closest('[data-testid="capability-request-card"], [data-testid="capability-decision-feedback"]')) {
      state.events.push({ phase: state.phase, target: describe(target) ?? 'none', to: describe(event.relatedTarget) });
    }
  }, true);
  document.addEventListener('focusin', event => {
    state.arrivals.push({ phase: state.phase, target: describe(event.target) ?? 'none' });
  }, true);
  const nativeFocus = HTMLElement.prototype.focus;
  HTMLElement.prototype.focus = function (this: HTMLElement, options?: FocusOptions): void {
    const frames = (new Error().stack ?? '').split('\n').slice(2, 5).map(line => line.trim().replace(/^at /, '').replace(/\?t=\d+/g, ''));
    state.calls.push({ phase: state.phase, target: describe(this) ?? 'none', caller: frames.join(' < ') });
    nativeFocus.call(this, options);
  };
});

const setPhase = (page: Page, phase: string): Promise<void> => page.evaluate(
  name => { (window as unknown as { __bf1064: { phase: string } }).__bf1064.phase = name; }, phase,
);

const readFocusOut = (page: Page): Promise<FocusOut[]> => page.evaluate(
  () => (window as unknown as { __bf1064: { events: FocusOut[] } }).__bf1064.events,
);

const readFocusIn = (page: Page): Promise<FocusIn[]> => page.evaluate(
  () => (window as unknown as { __bf1064: { arrivals: FocusIn[] } }).__bf1064.arrivals,
);

const readFocusCalls = (page: Page): Promise<FocusCall[]> => page.evaluate(
  () => (window as unknown as { __bf1064: { calls: FocusCall[] } }).__bf1064.calls,
);

interface Attributes { disabled: boolean; ariaDisabled: string | null; ariaBusy: string | null }

// The focusout events by phase: press (from the key press until the held request reached the fixture), hold and release.
const byPhase = (events: FocusOut[]): Record<string, unknown> => ({
  press: events.filter(event => event.phase === 'press').length,
  hold: events.filter(event => event.phase === 'hold').length,
  release: events.filter(event => event.phase === 'release').length,
  events,
});

const attributesOf = (target: Locator): Promise<Attributes> => target.evaluate(element => ({
  disabled: (element as HTMLButtonElement | HTMLInputElement).disabled,
  ariaDisabled: element.getAttribute('aria-disabled'),
  ariaBusy: element.getAttribute('aria-busy'),
}));

// The two hold samples (right after the request reached the fixture, and after the pause) and the pressed control's attributes between them.
async function sampleHold(page: Page, pressed: Locator): Promise<{ hold: string[]; attributes: Attributes }> {
  const first = await sampleFocus(page);
  const attributes = await attributesOf(pressed);
  const second = await sampleFocus(page, HOLD_DWELL_MS);
  return { hold: [first, second], attributes };
}

// Holds the next queue GET at the fixture: starts a read through the store (the call a poll makes) and waits until it arrives.
async function holdQueueRead(page: Page, name: string): Promise<Deferred<void>> {
  const gate = deferred<void>();
  queueGate = gate;
  heldGate = gate;
  await page.evaluate(() => {
    void (window as unknown as AppWindow).__store.getState().refreshPendingApprovals({ queues: ['capability'] });
  });
  await expect.poll(() => heldReads, { message: `${name}: the queue read reached the fixture and is held` }).toBe(1);
  return gate;
}

// One report line per test, and its file beside the test's output.
async function publish(testInfo: TestInfo, browser: Browser, name: string, measurement: Record<string, unknown>): Promise<void> {
  const chromium = browser.version();
  await reportOnly(testInfo, 'chromium-version', chromium);
  await attachJson(testInfo, 'measurement', { chromium, ...measurement });
  console.log(`BF1064 ${name} ${JSON.stringify({ chromium, ...measurement })}`);
}

interface Leg {
  name: string;
  approve: Locator;
  pressed: string;
  verdict: Verdict;
  target: string;
  settled: () => Promise<void>;
}

// Focus Approve, press Enter, hold the decide POST at the fixture and sample focus, release it (a 404 with the queue emptied, or a
// receipt), wait until the app has reconciled and sample where focus lands. The three hard assertions are soft: the walk reaches its release.
async function walk(page: Page, browser: Browser, testInfo: TestInfo, leg: Leg): Promise<void> {
  await expect(leg.approve, `${leg.name}: Approve is idle before it is pressed`).toBeEnabled();
  const approveBox = await leg.approve.boundingBox();
  await leg.approve.focus();
  await expect(leg.approve, `${leg.name}: Approve holds focus before it is pressed`).toBeFocused();
  await recordFocusOut(page);
  await page.keyboard.press('Enter');
  await expect.poll(() => decideArrivals, { message: `${leg.name}: the decide POST reached the fixture` }).toBe(1);
  await setPhase(page, 'hold');
  const { hold, attributes } = await sampleHold(page, leg.approve);
  if (leg.verdict === 'gone') queueRows = [];
  await setPhase(page, 'release');
  decideGate.resolve(leg.verdict);
  await leg.settled();
  const landing = await sampleFocus(page);
  const focusout = await readFocusOut(page);
  const focusin = await readFocusIn(page);
  const focusCalls = await readFocusCalls(page);
  expect.soft(hold, `FOCUS ${leg.name} hold: every sample is the pressed button`).toEqual(hold.map(() => leg.pressed));
  expect.soft(landing, `FOCUS ${leg.name} release: focus lands on its target`).toBe(leg.target);
  expect.soft(decideArrivals, `DECIDE ${leg.name}: one decide POST reached the fixture`).toBe(1);
  expect.soft(decideDeliveries(), `DECIDE ${leg.name}: one decide POST was answered`).toBe(1);
  await reportOnly(testInfo, 'focusout on the card during the hold', JSON.stringify(byPhase(focusout)));
  await reportOnly(testInfo, 'pressed button attributes during the hold', JSON.stringify(attributes));
  await reportOnly(testInfo, 'approve box at rest', JSON.stringify(approveBox));
  await publish(testInfo, browser, leg.name, {
    pressed: leg.pressed, verdict: leg.verdict, hold, landing, target: leg.target, attributes, approveBox, focusout, focusin, focusCalls,
    decidePosts: decideArrivals,
  });
}

test('E1 Bridge Approvals dialog: a keyboard press of Approve keeps focus while the decide POST is held, and a 404 that empties the queue lands focus on Refresh capability requests', async ({ page, browser }, testInfo) => {
  anchor = DECIDE_EZRI;
  const dialog = await openApprovals(page);
  await walk(page, browser, testInfo, {
    name: 'E1', approve: dialog.getByRole('button', { name: 'Approve', exact: true }), pressed: 'Approve', verdict: 'gone',
    target: 'Refresh capability requests',
    settled: () => expect(dialog.getByTestId('capability-request-card'), 'E1: the request left the dialog').toHaveCount(0),
  });
});

test('E2a Service Record: a keyboard press of Approve keeps focus while the decide POST is held, and a 404 that empties the queue lands focus on the Pending capability requests region', async ({ page, browser }, testInfo) => {
  anchor = DECIDE_EZRI;
  const { region, approve } = await openServiceRecord(page);
  await walk(page, browser, testInfo, {
    name: 'E2a', approve, pressed: 'Approve', verdict: 'gone', target: 'Pending capability requests',
    settled: () => expect(region.getByTestId('capability-request-card'), 'E2a: the request left the record').toHaveCount(0),
  });
});

test('E2b Service Record: a keyboard press of Approve keeps focus while the decide POST is held, and a success lands focus on the request status', async ({ page, browser }, testInfo) => {
  anchor = DECIDE_EZRI;
  const { region, approve } = await openServiceRecord(page);
  await walk(page, browser, testInfo, {
    name: 'E2b', approve, pressed: 'Approve', verdict: 'ok', target: 'Request request-ezri-1 status',
    settled: () => expect(region.getByRole('status', { name: 'Request request-ezri-1 status' }), 'E2b: the receipt is shown').toBeVisible(),
  });
});

// The chat's inline card: a DM thread with Ezri whose transcript holds her notice, and the continue request it names in the queue.
async function openChatCard(page: Page): Promise<{ approve: Locator; status: Locator }> {
  queueRows = [continueRequest];
  await openApp(page);
  await page.evaluate(({ agent, thread }) => {
    const state = (window as unknown as AppWindow).__store.getState();
    state.setThreadForAgent(agent, thread);
    state.openAgentProfile(agent);
  }, { agent: EZRI.id, thread: DM_THREAD });
  return {
    approve: page.getByRole('button', { name: `Approve for request ${CONTINUE_ID}`, exact: true }),
    status: page.getByRole('status', { name: `Request ${CONTINUE_ID} status` }),
  };
}

test('E3a Chat inline card: a keyboard press of Approve keeps focus while the decide POST is held, and a 404 that empties the queue lands focus on the request status', async ({ page, browser }, testInfo) => {
  anchor = DECIDE_CONTINUE;
  const { approve, status } = await openChatCard(page);
  await walk(page, browser, testInfo, {
    name: 'E3a', approve, pressed: `Approve for request ${CONTINUE_ID}`, verdict: 'gone', target: `Request ${CONTINUE_ID} status`,
    settled: () => expect(status, 'E3a: the card shows its status').toBeVisible(),
  });
});

test('E3b Chat inline card: a keyboard press of Approve keeps focus while the decide POST is held, and a success lands focus on the request status', async ({ page, browser }, testInfo) => {
  anchor = DECIDE_CONTINUE;
  const { approve, status } = await openChatCard(page);
  await walk(page, browser, testInfo, {
    name: 'E3b', approve, pressed: `Approve for request ${CONTINUE_ID}`, verdict: 'ok', target: `Request ${CONTINUE_ID} status`,
    settled: () => expect(status, 'E3b: the card shows its receipt').toBeVisible(),
  });
});

test('E4 Service Record poll: a queue read held with Approve focused keeps focus on it, and the read that finds the queue empty lands focus on the Pending capability requests region', async ({ page, browser }, testInfo) => {
  anchor = RECORD;
  const { region, approve } = await openServiceRecord(page);
  await expect(approve, 'E4: Approve is idle before the read starts').toBeEnabled();
  const approveBox = await approve.boundingBox();
  await approve.focus();
  await expect(approve, 'E4: Approve holds focus before the read starts').toBeFocused();
  await recordFocusOut(page);
  const gate = await holdQueueRead(page, 'E4');
  await setPhase(page, 'hold');
  const { hold, attributes } = await sampleHold(page, approve);
  queueRows = [];
  await setPhase(page, 'release');
  gate.resolve();
  await expect(region.getByTestId('capability-request-card'), 'E4: the request left the record').toHaveCount(0);
  const landing = await sampleFocus(page);
  const focusout = await readFocusOut(page);
  const focusin = await readFocusIn(page);
  const focusCalls = await readFocusCalls(page);
  expect.soft(hold, 'FOCUS E4 hold: every sample is the pressed button').toEqual(hold.map(() => 'Approve'));
  expect.soft(landing, 'FOCUS E4 release: focus lands on its target').toBe('Pending capability requests');
  expect.soft(decideArrivals, 'DECIDE E4: a read sends no decide POST').toBe(0);
  expect.soft(decideDeliveries(), 'DECIDE E4: no decide POST was answered').toBe(0);
  await reportOnly(testInfo, 'focusout on the card during the hold', JSON.stringify(byPhase(focusout)));
  await reportOnly(testInfo, 'pressed button attributes during the hold', JSON.stringify(attributes));
  await reportOnly(testInfo, 'approve box at rest', JSON.stringify(approveBox));
  await publish(testInfo, browser, 'E4', {
    pressed: 'Approve', hold, landing, target: 'Pending capability requests', attributes, approveBox, focusout, focusin, focusCalls,
    decidePosts: decideArrivals,
  });
});

// BF-1157: the card's three fields, by their accessible names.
const REASON = 'decision reason';
const STANDING = 'Grant standing approval';
const LIFETIME = 'Standing lifetime in hours';
const field = (region: Locator, label: string): Locator => region.locator(`[aria-label="${label}"]`);

// The service record with a request that may carry a standing approval, its standing choice made and its lifetime shown.
async function openStandingRequest(page: Page): Promise<{ region: Locator; approve: Locator }> {
  queueRows = [standingRequest];
  standingOn = true;
  const opened = await openServiceRecord(page);
  const standing = field(opened.region, STANDING);
  await expect(standing, 'the policy allows a standing approval').toBeEnabled();
  await standing.focus();
  await page.keyboard.press('Space');
  await expect(standing).toBeChecked();
  await expect(field(opened.region, LIFETIME)).toHaveValue('12');
  return opened;
}

for (const leg of [
  { name: 'reason', label: REASON, keys: ['o', 'k'], took: (region: Locator) => expect(field(region, REASON)).toHaveValue('ok') },
  { name: 'standing choice', label: STANDING, keys: ['Space'], took: (region: Locator) => expect(field(region, STANDING)).not.toBeChecked() },
  { name: 'lifetime', label: LIFETIME, keys: ['ArrowDown'], took: (region: Locator) => expect(field(region, LIFETIME)).toHaveValue('11') },
]) {
  test(`E5 Service Record: the ${leg.name} keeps focus and takes input while a queue read is held, and keeps focus when the read fails`, async ({ page, browser }, testInfo) => {
    anchor = RECORD;
    const { region } = await openStandingRequest(page);
    const target = field(region, leg.label);
    await target.focus();
    await expect(target, `E5 ${leg.name}: it holds focus before the read starts`).toBeFocused();
    const gate = await holdQueueRead(page, `E5 ${leg.name}`);
    const { hold, attributes } = await sampleHold(page, target);
    await publish(testInfo, browser, `E5 ${leg.name}`, { hold, attributes });
    expect.soft(hold, `FOCUS E5 ${leg.name} hold: every sample is the field`).toEqual(hold.map(() => leg.label));
    for (const key of leg.keys) await page.keyboard.press(key);
    await leg.took(region);
    readsFail = true;
    gate.resolve();
    await expect(region.getByRole('status', { name: 'Pending capability requests status' }), `E5 ${leg.name}: the read failed`)
      .toContainText('Unavailable.');
    expect.soft(await sampleFocus(page, HOLD_DWELL_MS), `FOCUS E5 ${leg.name}: the failed read leaves the focus`).toBe(leg.label);
    expect(decideArrivals, `DECIDE E5 ${leg.name}: a read sends no decide POST`).toBe(0);
  });
}

for (const leg of [{ name: 'reason', label: REASON }, { name: 'lifetime', label: LIFETIME }]) {
  test(`E6 Service Record: the ${leg.name} keeps focus when a decision starts, Shift+Tab reaches the three fields while the decide POST is held, their values hold still, and they can be changed after a 404`, async ({ page, browser }, testInfo) => {
    anchor = DECIDE_EZRI;
    const { region, approve } = await openStandingRequest(page);
    await field(region, REASON).focus();
    await page.keyboard.type('checked');
    const target = field(region, leg.label);
    await target.focus();
    await expect(target, `E6 ${leg.name}: it holds focus before the decision starts`).toBeFocused();
    // A dispatched click starts the decision without moving the focus to Approve.
    await approve.dispatchEvent('click');
    await expect.poll(() => decideArrivals, { message: `E6 ${leg.name}: the decide POST reached the fixture` }).toBe(1);
    const { hold, attributes } = await sampleHold(page, target);
    await publish(testInfo, browser, `E6 ${leg.name}`, { hold, attributes });
    expect.soft(hold, `FOCUS E6 ${leg.name} hold: every sample is the field`).toEqual(hold.map(() => leg.label));
    await approve.focus();
    for (const step of [
      { label: LIFETIME, keys: ['9', 'ArrowDown'] }, { label: STANDING, keys: ['Space'] }, { label: REASON, keys: ['x'] },
    ]) {
      await page.keyboard.press('Shift+Tab');
      expect(await sampleFocus(page), `FOCUS E6 ${leg.name}: Shift+Tab reaches the field`).toBe(step.label);
      for (const key of step.keys) await page.keyboard.press(key);
    }
    await expect(field(region, LIFETIME)).toHaveValue('12');
    await expect(field(region, STANDING)).toBeChecked();
    await expect(field(region, REASON)).toHaveValue('checked');
    decideGate.resolve('gone');
    await expect(region.getByRole('alert'), `E6 ${leg.name}: the decision failed`).toContainText('no longer actionable');
    expect(await sampleFocus(page, HOLD_DWELL_MS), `FOCUS E6 ${leg.name}: the failed decision leaves the focus`).toBe(REASON);
    await page.keyboard.press('End');
    await page.keyboard.press('!');
    await expect(field(region, REASON)).toHaveValue('checked!');
    expect(isolation.deliveries.filter(delivery => DECIDE_REQUEST.test(delivery.key)).map(delivery => delivery.body))
      .toEqual([{ approve: true, reason: 'checked', grant_standing: true, standing_ttl_hours: 12 }]);
  });
}

for (const label of ['Approve', 'Deny']) {
  test(`E7 Bridge Approvals dialog: ${label} keeps focus when a queue read fails, a press sends nothing, and Escape still closes the dialog`, async ({ page, browser }, testInfo) => {
    anchor = QUEUE;
    const dialog = await openApprovals(page);
    const button = dialog.getByRole('button', { name: label, exact: true });
    await button.focus();
    await expect(button, `E7 ${label}: it holds focus before the read starts`).toBeFocused();
    const gate = await holdQueueRead(page, `E7 ${label}`);
    readsFail = true;
    gate.resolve();
    await expect(dialog.getByRole('status', { name: 'Capability requests status' }), `E7 ${label}: the read failed`).toContainText('Unavailable.');
    const { hold, attributes } = await sampleHold(page, button);
    await publish(testInfo, browser, `E7 ${label}`, { hold, attributes });
    expect.soft(hold, `FOCUS E7 ${label}: every sample is the button`).toEqual(hold.map(() => label));
    await page.keyboard.press('Enter');
    await expect(dialog.getByTestId('capability-request-card').getByRole('alert')).toHaveCount(0);
    expect(decideArrivals, `DECIDE E7 ${label}: the press sent nothing`).toBe(0);
    await page.keyboard.press('Escape');
    await expect(dialog, `E7 ${label}: Escape closed the dialog`).toHaveCount(0);
  });
}

// BF-1173: the continue request after it was approved and while it waits for its fulfilment, and the card's line that says so.
const approvedRequest = {
  ...continueRequest, status: 'approved', decided_at: 1_789_437_100, decided_by: 'captain', can_retry_fulfilment: true,
};
const WAITING = 'Approved - awaiting fulfilment';

// What has the focus, by its own text: neither the waiting line nor the dialog has an aria-label.
const focusedText = (page: Page): Promise<string> => page.evaluate(() => (
  document.activeElement === document.body ? 'BODY' : document.activeElement?.textContent?.trim() ?? 'none'
));

// Two samples: after a double requestAnimationFrame, and again after the pause.
async function sampleText(page: Page): Promise<string[]> {
  await sampleFocus(page);
  const first = await focusedText(page);
  await sampleFocus(page, HOLD_DWELL_MS);
  return [first, await focusedText(page)];
}

// The Approvals dialog with the pending continue request, which may carry a standing approval.
async function openContinueRequest(page: Page): Promise<{ dialog: Locator; card: Locator }> {
  queueRows = [continueRequest];
  standingOn = true;
  const dialog = await openApprovals(page);
  return { dialog, card: dialog.getByTestId('capability-request-card') };
}

for (const label of [REASON, STANDING, 'Deny']) {
  test(`E8 Bridge Approvals dialog: another surface approves while ${label} has the focus, the waiting line takes it, and Escape closes the dialog`, async ({ page, browser }, testInfo) => {
    anchor = QUEUE;
    const { dialog, card } = await openContinueRequest(page);
    const control = field(card, label);
    await expect(control, `E8 ${label}: it can be used before the approval`).toBeEnabled();
    await control.focus();
    await expect(control, `E8 ${label}: it holds focus before the approval`).toBeFocused();
    queueRows = [approvedRequest];
    await page.evaluate(async () => {
      await (window as unknown as AppWindow).__store.getState().refreshPendingApprovals({ queues: ['capability'] });
    });
    await expect(card.getByRole('button', { name: 'Retry fulfilment', exact: true }), `E8 ${label}: the card has stayed`).toBeVisible();
    await expect(control, `E8 ${label}: the control has left`).toHaveCount(0);
    const samples = await sampleText(page);
    await publish(testInfo, browser, `E8 ${label}`, { samples });
    expect.soft(samples, `FOCUS E8 ${label}: every sample is the waiting line`).toEqual([WAITING, WAITING]);
    await page.keyboard.press('Escape');
    await expect(dialog, `E8 ${label}: Escape closed the dialog`).toHaveCount(0);
    expect(decideArrivals, `DECIDE E8 ${label}: nothing was sent`).toBe(0);
  });
}

test('E9 Bridge Approvals dialog: a press of Deny finds the request approved, the waiting line takes the focus, Enter sends nothing, and Tab goes to the first control of the dialog', async ({ page, browser }, testInfo) => {
  anchor = QUEUE;
  const { card } = await openContinueRequest(page);
  await field(card, REASON).focus();
  await page.keyboard.type('not now');
  await expect(field(card, REASON), 'E9: a reason is there').toHaveValue('not now');
  const deny = field(card, 'Deny');
  await expect(deny, 'E9: Deny can be used').toBeEnabled();
  await deny.focus();
  await expect(deny, 'E9: Deny holds focus before it is pressed').toBeFocused();
  queueRows = [approvedRequest];
  await page.keyboard.press('Enter');
  await expect(card.getByRole('alert'), 'E9: the card says that the request changed').toContainText('Capability request changed');
  await expect(deny, 'E9: Deny has left').toHaveCount(0);
  const samples = await sampleText(page);
  await publish(testInfo, browser, 'E9', { samples });
  expect.soft(samples, 'FOCUS E9: every sample is the waiting line').toEqual([WAITING, WAITING]);
  await page.keyboard.press('Enter');
  await sampleFocus(page, HOLD_DWELL_MS);
  expect(decideArrivals, 'DECIDE E9: neither press sent a decision').toBe(0);
  await page.keyboard.press('Tab');
  const afterTab = await sampleFocus(page);
  await reportOnly(testInfo, 'E9 focus after Tab', afterTab);
  expect.soft(afterTab, 'FOCUS E9: Tab goes to the first control of the dialog').toBe('Close Approvals');
});
