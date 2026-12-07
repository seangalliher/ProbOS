// AD-941: shared fixtures + helpers for the chat-collaboration e2e specs.
//
// Deterministic and backend-free. Each spec:
//   1. registers the REST mock (`mockChatApi`) BEFORE navigation so the App's
//      mount-time fetches (config / profile / threads) are intercepted;
//   2. navigates + waits for the DEV store seam (`gotoApp`);
//   3. seeds crew into the store (`seedAgents`) through `window.__store`.
//
// `Map`s cannot cross `page.evaluate` as Maps, so every helper passes plain
// arrays and rebuilds the `Map` INSIDE the evaluate (useStore stores `agents`
// and `chatThreads` as `Map`s). No live backend (:18900); no real-data mutation.
//
// AD-1308 S3d: a fixture of `installIssue1369Isolation` normally returns a plain value, answered as 200 JSON (or a
// text/plain `Response`). It may also return `fixtureStatus(status, json)`, answered with that status and JSON body (a
// 404, say), or `fixtureAbort(errorCode)`, which aborts the request with that Playwright error code. Both are recorded
// in `evidence.deliveries`; every other answer takes the path it always took.
// AD-1308 S3e: the options `eventSnapshot` (the generation each `/ws/events` connection is given, or none) and `onEventSocket` (a
// handle on each routed socket) let a test drop the event stream and watch the client reconnect; without them every connection
// gets the one `generation` frame, as before.
import type { BrowserContext, Page, Request, WebSocketRoute } from '@playwright/test';

// ── Fixtures ───────────────────────────────────────────────────────────────

/** A serializable crew agent matching the store's `Agent` shape (the fields the
 *  chat components actually read: id, callsign, isCrew, department). Mirrors the
 *  Vitest `mkAgent` helper so the e2e + unit fixtures agree. */
export interface AgentFixture {
  id: string;
  agentType: string;
  callsign: string;
  displayName: string;
  pool: string;
  state: string;
  confidence: number;
  trust: number;
  tier: string;
  isCrew: boolean;
  position: [number, number, number];
  department: string;
}

export function mkAgent(id: string, callsign: string, department = 'bridge'): AgentFixture {
  return {
    id,
    agentType: 'crew',
    callsign,
    displayName: '',
    pool: 'bridge',
    state: 'active',
    confidence: 1,
    trust: 0.5,
    tier: 'domain',
    isCrew: true,
    position: [0, 0, 0],
    department,
  };
}

export const EZRI = mkAgent('ezri', 'Ezri', 'science');
export const YEO = mkAgent('yeo', 'Yeo', 'bridge');
// A couple of extra crew so the New-chat / add-participant picker has a list.
export const KIRA = mkAgent('kira', 'Kira', 'security');
export const JADZIA = mkAgent('jadzia', 'Jadzia', 'science');

export const CREW: AgentFixture[] = [EZRI, YEO, KIRA, JADZIA];

/** A serializable chat thread matching `AD791aChatThreadView`. */
export interface ThreadFixture {
  id: string;
  title: string;
  participants: string[];
  created_at: number;
  last_active_at: number;
  metadata?: Record<string, unknown>;
  task_id?: string;
}

export function mkThread(
  id: string,
  title: string,
  participants: string[],
  extra: Partial<ThreadFixture> = {},
): ThreadFixture {
  return { id, title, participants, created_at: 0, last_active_at: 0, ...extra };
}

/** A persisted thread message as returned by GET /api/threads/{id}/messages
 *  (`ThreadMessageDTO`: {id, thread_id, author_id, role, body, created_at, metadata}). */
export interface MessageFixture {
  id: string;
  thread_id: string;
  author_id: string;
  role: string;
  body: string;
  created_at: number;
  metadata?: Record<string, unknown>;
}

export function mkMessage(
  id: string,
  threadId: string,
  authorId: string,
  role: string,
  body: string,
  createdAt = 1000,
): MessageFixture {
  return { id, thread_id: threadId, author_id: authorId, role, body, created_at: createdAt, metadata: {} };
}

// The brand that tells a `fixtureStatus` or `fixtureAbort` answer from a plain value: a JSON body cannot carry a symbol.
const FIXTURE_OUTCOME: unique symbol = Symbol('fixtureOutcome');

export interface FixtureStatus { readonly [FIXTURE_OUTCOME]: 'status'; readonly status: number; readonly json: unknown }
export interface FixtureAbort {
  readonly [FIXTURE_OUTCOME]: 'abort';
  readonly errorCode: 'connectionrefused' | 'failed' | 'timedout';
}

/** A fixture answer fulfilled with this status and JSON body, as the server would send it (a 404, say). */
export function fixtureStatus(status: number, json: unknown): FixtureStatus {
  return { [FIXTURE_OUTCOME]: 'status', status, json };
}

/** A fixture answer that aborts the request with this Playwright error code. */
export function fixtureAbort(errorCode: FixtureAbort['errorCode']): FixtureAbort {
  return { [FIXTURE_OUTCOME]: 'abort', errorCode };
}

const isFixtureStatus = (value: unknown): value is FixtureStatus =>
  typeof value === 'object' && value !== null && (value as FixtureStatus)[FIXTURE_OUTCOME] === 'status';
const isFixtureAbort = (value: unknown): value is FixtureAbort =>
  typeof value === 'object' && value !== null && (value as FixtureAbort)[FIXTURE_OUTCOME] === 'abort';

export interface Issue1369IsolationOptions {
  baseURL: string;
  agents: AgentFixture[];
  generation: string;
  assetPaths: () => Set<string>;
  fixtures: ReadonlyMap<string, (request: Request) => unknown | Promise<unknown>>;
  /** AD-1308 S3e: the stream generation that connection `index` (0 first) of `/ws/events` is given in its state snapshot, or
   *  null for no frame (a server that accepted the socket and has not answered). Absent: every connection gets `generation`. */
  eventSnapshot?: (index: number) => string | null;
  /** AD-1308 S3e: each routed `/ws/events` socket, in connection order, after its frame (if any) was sent. */
  onEventSocket?: (socket: WebSocketRoute, index: number) => void;
}

export interface Issue1369IsolationEvidence {
  continued: string[];
  deliveries: { key: string; body: unknown; response: unknown }[];
  deniedHttp: { key: string; url: string; body: unknown }[];
  deniedSockets: string[];
  expectedDeniedSockets: string[];
  escapedHttp: string[];
  escapedSockets: string[];
  snapshots: unknown[];
  browserErrors: string[];
}

export async function installIssue1369Isolation(
  context: BrowserContext, options: Issue1369IsolationOptions,
): Promise<Issue1369IsolationEvidence> {
  const base = new URL(options.baseURL);
  if (base.protocol !== 'http:' || base.hostname !== '127.0.0.1' || !base.port) {
    throw new Error('Issue1369 isolation requires an explicit loopback HTTP port');
  }
  const origin = base.origin;
  const socketOrigin = origin.replace('http:', 'ws:');
  const evidence: Issue1369IsolationEvidence = {
    continued: [], deliveries: [], deniedHttp: [], deniedSockets: [], expectedDeniedSockets: [],
    escapedHttp: [], escapedSockets: [], snapshots: [], browserErrors: [],
  };
  const allowedRequests = new Set<Request>();
  const routedSockets = new Set<string>();
  let eventConnections = 0;
  const assets = options.assetPaths();
  await context.addInitScript(() => {
    const browser = window as unknown as {
      __issue1369: { initialStorage: string[]; blockedCapabilities: string[]; installed: boolean };
    };
    browser.__issue1369 = { initialStorage: Object.keys(localStorage), blockedCapabilities: [], installed: false };
    const deny = (name: string): never => {
      browser.__issue1369.blockedCapabilities.push(name);
      throw new DOMException(`${name} disabled by issue1369 isolation`, 'NotAllowedError');
    };
    if (navigator.mediaDevices) {
      for (const name of ['getUserMedia', 'getDisplayMedia']) {
        Object.defineProperty(navigator.mediaDevices, name, { configurable: true, value: async () => deny(name) });
      }
      Object.defineProperty(navigator.mediaDevices, 'enumerateDevices', { configurable: true, value: async () => [] });
    }
    for (const name of ['getUserMedia', 'webkitGetUserMedia', 'mozGetUserMedia']) {
      Object.defineProperty(navigator, name, { configurable: true, value: () => deny(name) });
    }
    for (const name of ['Worker', 'SharedWorker', 'AudioContext', 'webkitAudioContext', 'RTCPeerConnection']) {
      Object.defineProperty(window, name, { configurable: true, value: class { constructor() { deny(name); } } });
    }
    class DeniedRecognition extends EventTarget {
      onerror: ((event: Event) => void) | null = null;
      start(): void {
        browser.__issue1369.blockedCapabilities.push('SpeechRecognition.start');
        const event = new Event('error');
        Object.defineProperty(event, 'error', { value: 'not-allowed' });
        queueMicrotask(() => { this.onerror?.(event); this.dispatchEvent(event); });
      }
      stop(): void {}
      abort(): void {}
    }
    for (const name of ['SpeechRecognition', 'webkitSpeechRecognition']) {
      Object.defineProperty(window, name, { configurable: true, value: DeniedRecognition });
    }
    if (window.speechSynthesis) {
      Object.defineProperty(window.speechSynthesis, 'speak', {
        configurable: true, value: () => { browser.__issue1369.blockedCapabilities.push('speechSynthesis.speak'); },
      });
    }
    Object.defineProperty(HTMLMediaElement.prototype, 'play', {
      configurable: true, value: async () => deny('HTMLMediaElement.play'),
    });
    if (navigator.serviceWorker) {
      Object.defineProperty(navigator.serviceWorker, 'register', {
        configurable: true, value: async () => deny('serviceWorker.register'),
      });
    }
    browser.__issue1369.installed = true;
  });
  await context.route('**/*', async route => {
    const request = route.request();
    const url = new URL(request.url());
    const key = `${request.method()} ${url.pathname}${url.search}`;
    let body: unknown = null;
    try { body = request.postDataJSON(); } catch { body = request.postData(); }
    if (url.origin === origin && request.resourceType() !== 'media') {
      const fixture = options.fixtures.get(key);
      if (fixture) {
        const response = await fixture(request);
        if (isFixtureStatus(response)) {
          allowedRequests.add(request);
          // Playwright adds the JSON content type only for a truthy body, and null, false, 0 and '' are JSON too.
          await route.fulfill({ status: response.status, contentType: 'application/json', json: response.json });
          evidence.deliveries.push({ key, body, response: { status: response.status, json: response.json } });
          return;
        }
        if (isFixtureAbort(response)) {
          evidence.deliveries.push({ key, body, response: { aborted: response.errorCode } });
          await route.abort(response.errorCode);
          return;
        }
        const textResponse = response instanceof Response;
        if (response !== undefined && (!textResponse || (request.method() === 'GET'
          && response.status === 200 && response.headers.get('content-type') === 'text/plain'))) {
          allowedRequests.add(request);
          if (textResponse) {
            const text = await response.text();
            await route.fulfill({ contentType: 'text/plain', body: text });
            evidence.deliveries.push({ key, body, response: { contentType: 'text/plain', text } });
          } else {
            await route.fulfill({ json: response });
            evidence.deliveries.push({ key, body, response });
          }
          return;
        }
      }
      if (request.method() === 'GET' && !url.pathname.startsWith('/api/')) {
        if (!assets.has(url.pathname) && url.pathname.startsWith('/node_modules/.vite/deps/')) {
          for (const path of options.assetPaths()) assets.add(path);
        }
        if (assets.has(url.pathname)
          && [...url.searchParams.keys()].every(key => ['v', 't', 'import', 'url'].includes(key))) {
          allowedRequests.add(request);
          evidence.continued.push(request.url());
          await route.continue();
          return;
        }
      }
    }
    evidence.deniedHttp.push({ key, url: request.url(), body });
    await route.abort('blockedbyclient');
  });
  await context.routeWebSocket(/.*/, socket => {
    const url = new URL(socket.url());
    routedSockets.add(socket.url());
    if (url.origin === socketOrigin && url.pathname === '/ws/events' && !url.search) {
      const index = eventConnections++;
      const streamGeneration = options.eventSnapshot ? options.eventSnapshot(index) : options.generation;
      socket.onMessage(() => {});
      if (streamGeneration !== null) {
        const frame = {
          type: 'state_snapshot', timestamp: 1_789_437_344,
          stream: { generation: streamGeneration, sequence: 1 },
          data: {
            agents: options.agents.map(agent => ({
              id: agent.id, agent_type: agent.agentType, callsign: agent.callsign,
              display_name: agent.displayName, pool: agent.pool, state: agent.state,
              confidence: agent.confidence, trust: agent.trust, tier: agent.tier,
              isCrew: agent.isCrew, department: agent.department,
            })),
            connections: [], pools: [], system_mode: 'active', tc_n: 0, routing_entropy: 0, fresh_boot: false,
          },
        };
        socket.send(JSON.stringify(frame));
        evidence.snapshots.push(frame);
      }
      options.onEventSocket?.(socket, index);
    } else if (url.origin === socketOrigin && url.pathname === '/'
      && [...url.searchParams.keys()].every(key => key === 'token')) {
      socket.onMessage(() => {});
      socket.send(JSON.stringify({ type: 'connected' }));
    } else {
      const expected = url.origin === socketOrigin && !url.search
        && url.pathname === '/api/agent/avatar-telemetry/stream';
      (expected ? evidence.expectedDeniedSockets : evidence.deniedSockets).push(socket.url());
      socket.close({ code: 1008, reason: 'Denied by issue1369 isolation' });
    }
  });
  context.on('response', response => {
    if (!allowedRequests.has(response.request())) evidence.escapedHttp.push(response.url());
  });
  const observePage = (page: Page): void => {
    page.on('websocket', socket => {
      socket.on('framereceived', () => {
        if (!routedSockets.has(socket.url())) evidence.escapedSockets.push(socket.url());
      });
    });
    page.on('pageerror', error => { evidence.browserErrors.push(error.message); });
  };
  context.pages().forEach(observePage);
  context.on('page', observePage);
  return evidence;
}

// ── REST mock ────────────────────────────────────────────────────────────────

export interface MockChatApiOptions {
  threads?: ThreadFixture[];
  messagesByThread?: Record<string, MessageFixture[]>;
  roomSummaries?: Record<string, unknown>;
  crewDetailsByParent?: Record<string, unknown>;
  stepsByParent?: Record<string, unknown[]>;
  artifactsByThread?: Record<string, unknown[]>;
  /** The thread returned by POST /api/threads (the new group). */
  createdThread?: ThreadFixture;
}

const JSON_HEADERS = { 'Content-Type': 'application/json' };

/** Mock the `/api/**` REST surface with a single route that branches on method
 *  + pathname. The chat endpoints the specs assert are fulfilled with valid
 *  shapes; every OTHER `/api` endpoint the full App touches on mount is
 *  ABORTED — i.e. it behaves exactly as if no backend were present, which
 *  drives each component down its Tier-2 honest-degrade path (keeping its safe
 *  default state) instead of feeding it a malformed body that would crash a
 *  non-optional property access during mount. WebSocket (`/ws`) is not
 *  intercepted (it simply never connects, which the App already tolerates). */
export async function mockChatApi(page: Page, opts: MockChatApiOptions = {}): Promise<void> {
  const threads = opts.threads ?? [];
  const messagesByThread = opts.messagesByThread ?? {};
  const threadsById = new Map(threads.map((t) => [t.id, t]));

  await page.route('**/api/**', async (route) => {
    const req = route.request();
    const method = req.method();
    const path = new URL(req.url()).pathname;

    const fulfill = (body: unknown): Promise<void> =>
      route.fulfill({ status: 200, headers: JSON_HEADERS, body: JSON.stringify(body) });

    let parsedBody: Record<string, unknown> = {};
    if (method === 'POST' || method === 'PATCH') {
      try {
        parsedBody = (req.postDataJSON() as Record<string, unknown>) ?? {};
      } catch {
        parsedBody = {};
      }
    }

    if (path === '/api/threads/summaries' && method === 'GET') {
      return fulfill({ summaries: opts.roomSummaries ?? {} });
    }

    let m = path.match(/^\/api\/crew-tasks\/([^/]+)$/);
    if (m && method === 'GET') {
      const parentId = decodeURIComponent(m[1]);
      const detail = opts.crewDetailsByParent?.[parentId];
      return detail === undefined
        ? route.fulfill({ status: 404, headers: JSON_HEADERS, body: '{}' })
        : fulfill({ session: detail });
    }

    m = path.match(/^\/api\/work-items\/([^/]+)\/steps$/);
    if (m && method === 'GET') {
      const parentId = decodeURIComponent(m[1]);
      return fulfill({
        steps: opts.stepsByParent?.[parentId] ?? [],
        gate_completion: false,
      });
    }

    m = path.match(/^\/api\/artifacts\/thread\/([^/]+)$/);
    if (m && method === 'GET') {
      const threadId = decodeURIComponent(m[1]);
      return fulfill({
        thread_id: threadId,
        artifacts: opts.artifactsByThread?.[threadId] ?? [],
      });
    }

    // GET /api/threads/{id}/messages -> {thread_id, messages}
    m = path.match(/^\/api\/threads\/([^/]+)\/messages$/);
    if (m && method === 'GET') {
      const id = decodeURIComponent(m[1]);
      return fulfill({ thread_id: id, messages: messagesByThread[id] ?? [] });
    }

    // POST /api/threads/{id}/messages -> appended message dict (+ empty fan-out)
    if (m && method === 'POST') {
      const id = decodeURIComponent(m[1]);
      return fulfill({
        id: `srv-${Date.now()}`,
        thread_id: id,
        ...parsedBody,
        per_agent_replies: [],
      });
    }

    // POST /api/threads/{id}/participants -> updated thread
    m = path.match(/^\/api\/threads\/([^/]+)\/participants$/);
    if (m && method === 'POST') {
      const id = decodeURIComponent(m[1]);
      const base = threadsById.get(id) ?? mkThread(id, 'Room', []);
      const agentId = typeof parsedBody.agent_id === 'string' ? parsedBody.agent_id : '';
      const participants = base.participants.includes(agentId)
        ? base.participants
        : [...base.participants, agentId];
      return fulfill({ ...base, participants, last_active_at: 1 });
    }

    // PATCH /api/threads/{id} -> merged thread (meeting_active / rename)
    m = path.match(/^\/api\/threads\/([^/]+)$/);
    if (m && method === 'PATCH') {
      const id = decodeURIComponent(m[1]);
      const base = threadsById.get(id) ?? mkThread(id, 'Room', []);
      const metadata = { ...(base.metadata ?? {}) } as Record<string, unknown>;
      if ('meeting_active' in parsedBody) metadata.meeting_active = parsedBody.meeting_active;
      const title = typeof parsedBody.title === 'string' ? parsedBody.title : base.title;
      const merged = { ...base, title, metadata, last_active_at: 1 };
      threadsById.set(id, merged);
      return fulfill(merged);
    }

    // GET /api/threads -> {threads};  POST /api/threads -> created thread DIRECT
    if (/^\/api\/threads$/.test(path)) {
      if (method === 'POST') {
        return fulfill(opts.createdThread ?? mkThread('created', 'New group chat', []));
      }
      return fulfill({ threads });
    }

    // Every other endpoint the full App mounts (config / perception budget /
    // wardroom dms / profile / history / inputs / ...): abort, so the component
    // takes its no-backend degrade path rather than receiving a wrong-shaped
    // body. A blanket `{}`/`[]` here crashes mount (e.g. VisionBudgetBadge reads
    // `calls_today.vision`; the dm sidebar `.map`s the response).
    return route.abort();
  });
}

// ── Store seeding (through the DEV `window.__store` seam) ─────────────────────

/** Navigate to the app and wait for the DEV store seam to be installed.
 *  `window.__store = useStore` is set at module import under `import.meta.env.DEV`
 *  (useStore.ts:2654), so it exists as soon as the bundle loads — before React
 *  mounts — which is all the seeding helpers need. The first-run WelcomeOverlay
 *  (a full-screen `inset:0; zIndex:100` click-catcher gated on
 *  `!localStorage.hxi_seen_intro`) is pre-dismissed so it never intercepts the
 *  spec's clicks. */
export async function gotoApp(page: Page): Promise<void> {
  // Set the "seen intro" flag BEFORE any page script runs so the store
  // initializes showIntro=false and the overlay never renders.
  await page.addInitScript(() => {
    try {
      localStorage.setItem('hxi_seen_intro', 'true');
    } catch {
      /* localStorage unavailable */
    }
  });
  await page.goto('/');
  await page.waitForFunction(() => Boolean((window as unknown as { __store?: unknown }).__store));
  // Belt-and-suspenders: clear the intro flag in the live store too.
  await page.evaluate(() => {
    const store = (window as unknown as {
      __store: { getState: () => { setShowIntro?: (v: boolean) => void } };
    }).__store;
    store.getState().setShowIntro?.(false);
  });
}

/** Seed the crew roster. Builds the `agents` Map INSIDE the evaluate (Maps
 *  cannot cross `page.evaluate`). */
export async function seedAgents(page: Page, agents: AgentFixture[]): Promise<void> {
  await page.evaluate((arr) => {
    const store = (window as unknown as { __store: { setState: (s: unknown) => void } }).__store;
    store.setState({ agents: new Map(arr.map((a: AgentFixture) => [a.id, a])) });
  }, agents);
}

/** Seed `chatThreads` (the Map read by GroupChatHeader / MeetingView / the
 *  meetingActive selector) and open the CHATS panel. The panel's row list is
 *  driven by its own `listThreads()` fetch (mock GET /api/threads), so this is
 *  for the post-open thread context. */
export async function seedThreads(page: Page, threads: ThreadFixture[]): Promise<void> {
  await page.evaluate((arr) => {
    const store = (window as unknown as { __store: { setState: (s: unknown) => void } }).__store;
    store.setState({
      chatThreads: new Map(arr.map((t: ThreadFixture) => [t.id, t])),
      chatsOpen: true,
    });
  }, threads);
}

/** Open the CHATS panel (the `openChats` action sets `chatsOpen`, which triggers
 *  the panel's listThreads fetch -> the mocked GET /api/threads). */
export async function openChats(page: Page): Promise<void> {
  await page.evaluate(() => {
    const store = (window as unknown as {
      __store: { getState: () => { openChats: () => void } };
    }).__store;
    store.getState().openChats();
  });
}

/** Open an agent's profile chat tab with no active thread (a fresh/empty 1:1) —
 *  drives ProfileChatTab's `!activeThreadId` branch (EmptyChatAddPeople). */
export async function openEmptyOneToOne(page: Page, agentId: string): Promise<void> {
  await page.evaluate((id) => {
    const store = (window as unknown as {
      __store: { getState: () => { openAgentProfile: (id: string) => void } };
    }).__store;
    store.getState().openAgentProfile(id);
  }, agentId);
}

/** Open a GROUP chat directly via the store (hydrate the thread + the AD-937
 *  group override) WITHOUT opening the CHATS panel — so the panel never
 *  overlaps the in-chat header controls (e.g. the meeting toggle). */
export async function openGroupChat(page: Page, hostId: string, thread: ThreadFixture): Promise<void> {
  await page.evaluate(
    ({ host, t }) => {
      const store = (window as unknown as {
        __store: {
          getState: () => {
            setChatThread: (t: unknown) => void;
            openGroupChatThread: (host: string, id: string) => void;
          };
        };
      }).__store;
      const st = store.getState();
      st.setChatThread(t);
      st.openGroupChatThread(host, t.id);
    },
    { host: hostId, t: thread },
  );
}
