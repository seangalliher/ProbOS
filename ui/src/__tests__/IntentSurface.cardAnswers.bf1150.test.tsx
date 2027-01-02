/** BF-1150 (#2034 F316): the main chat shows the vessel's answer to what its cards send. The component and the store are
 * real. `fetch` is doubled: READS and WRITES list its routes, and a request for anything else fails the case.
 * BF-1186 (#2034 F418, F421) adds the E cases (the enriched text) and the X cases (Approve Build).
 * BF-1223 (#2034 F420) adds the K cases (Skip and Reject). */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { IntentSurface } from '../components/IntentSurface';
import { useStore } from '../store/useStore';

type Reply = () => Response | Promise<Response>;
interface Sent { url: string; body: unknown; token: string | null }

const GENERATION = 'e'.repeat(32);
const AGENT_URL = '/api/selfmod/approve';
const DESIGN_URL = '/api/design/approve';
const BUILD_URL = '/api/build/resolve';
const ENRICH_URL = '/api/selfmod/enrich';
const APPROVE_URL = '/api/build/approve';
const WRITES = [AGENT_URL, DESIGN_URL, BUILD_URL, ENRICH_URL, APPROVE_URL];
const READS: Record<string, unknown> = {
  '/api/wardroom/dms': [],
  '/api/capability-requests/actionable': { view: 'actionable', requests: [] },
  '/api/skill-requests?status=pending': { requests: [] },
  '/api/system/extensions': { commercial_loaded: false, providers: [], hooks: [], pre_intent_auth_hooks: [] },
};

const EXPIRED = 'Build not found or expired. Re-run the build.';
const CLEANUP = "Not run: the failed build's cleanup was incomplete, so its checkout is not known to be as the "
  + 'build found it and may hold the git configuration its tests left. Check the checkout against '
  + 'the cleanup notes in the failure report, then abort and start a new build.';
const RETRY = 'Retry targeted tests only';

let sent: Sent[] = [];
let replies: Reply[] = [];
let unexpected: string[] = [];
/** Settles each held reply, so that the teardown can finish one that a failed case left. */
let waiting: Array<(response: Response) => void> = [];
let sequence = 0;

const json = (body: unknown): Response => new Response(JSON.stringify(body), {
  status: 200, headers: { 'Content-Type': 'application/json' },
});
const plain = (text: string, status: number): Response => new Response(text, { status });

async function network(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const url = String(input);
  const method = init?.method ?? 'GET';
  if (method === 'GET' && url in READS) return json(READS[url]);
  if (method === 'POST' && WRITES.includes(url)) {
    sent.push({ url, body: JSON.parse(String(init?.body)), token: new Headers(init?.headers).get('Authorization') });
    const reply = replies.shift();
    if (reply) return reply();
  }
  unexpected.push(`${method} ${url}`);
  throw new TypeError(`no reply planned for ${method} ${url}`);
}

/** A reply that waits until the case, or the teardown, settles it. */
function hold(): { reply: Reply; settle: (response: Response) => void } {
  let settle: (response: Response) => void = () => {};
  const answer = new Promise<Response>((resolve) => { settle = resolve; });
  waiting.push(settle);
  return { reply: () => answer, settle: (response) => settle(response) };
}

async function turns(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 5; turn += 1) await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

function frame(type: string, data: Record<string, unknown>): void {
  sequence += 1;
  const stream = { generation: GENERATION, sequence };
  act(() => { useStore.getState().handleEvent({ type, data, timestamp: 1, stream }); });
}

const lines = (): string[] => useStore.getState().chatHistory.map((message) => message.text);
const lastLine = (): string | undefined => lines().slice(-1)[0];
const page = (): string => document.body.textContent ?? '';
const button = (name: string, index = 0): HTMLElement => screen.getAllByText(name)[index];
const locked = (name: string, index = 0): string | null => button(name, index).getAttribute('aria-disabled');
const press = (name: string, index = 0): void => { fireEvent.click(button(name, index)); };
const openChat = (): void => { fireEvent.click(screen.getByText(/Ask ProbOS/)); };

async function mount(): Promise<void> {
  render(<IntentSurface />);
  openChat();
  await turns();
}

function showAgent(parameters: Record<string, string> = { device: 'which disk' }): void {
  act(() => {
    useStore.getState().addChatMessage('system', 'I can build one.', {
      selfModProposal: {
        intent_name: 'wipe_disk', intent_description: 'wipe a disk', parameters,
        original_message: 'please wipe the spare disk', status: 'proposed', capability_request_id: 'req-9',
      },
    });
  });
}

function showDesign(): void {
  frame('design_generated', {
    design_id: 'd-1', title: 'Cache the index', summary: 'A cache', rationale: 'It is slow', roadmap_ref: '',
    priority: 'medium', dependencies: [], risks: [], llm_output: '', message: 'A proposal is ready.',
    build_spec: {
      title: 'Cache the index', description: 'Add a cache', target_files: [], reference_files: [], test_files: [],
      ad_number: 0, constraints: [],
    },
  });
}

function showBuild(): void {
  frame('build_failure', {
    build_id: 'b-1', message: 'Build failed',
    report: {
      build_id: 'b-1', ad_number: 0, title: 'Add a cache', branch_name: '', files_written: [], files_modified: [],
      failure_category: 'test_failure', failure_summary: 'Two tests failed.', raw_error: '', failed_tests: [],
      error_locations: [], fix_attempts: 0, fix_descriptions: [], review_result: '', review_issues: [],
      resolution_options: [
        { id: 'retry_targeted', label: RETRY, description: 'Run only tests related to changed files' },
        { id: 'abort', label: 'Abort', description: 'Dismiss the failed build.' },
      ],
    },
  });
}

interface Card {
  name: string;
  show: () => void;
  control: string;
  url: string;
  body: unknown;
  /** The lines that the chat adds before the request. */
  before: string[];
  refusal: unknown;
  refused: string;
  noAnswer: string;
  unconfirmed: string;
  taken: unknown;
  event: { type: string; data: Record<string, unknown>; line: string };
  again: boolean;
}

const CARDS: Card[] = [
  {
    name: 'agent', show: showAgent, control: 'Build Agent', url: AGENT_URL,
    body: {
      intent_name: 'wipe_disk', intent_description: 'wipe a disk', parameters: { device: 'which disk' },
      original_message: 'please wipe the spare disk', capability_request_id: 'req-9',
    },
    before: ['Starting agent design...'],
    refusal: { response: 'Self-modification is not enabled.', status: 'error' },
    refused: 'Agent "wipe_disk": Self-modification is not enabled.',
    noAnswer: 'Agent "wipe_disk": the request got no answer from the vessel. The design may still have started.',
    unconfirmed: 'Agent "wipe_disk": The vessel did not confirm the request (500). The design may still have started.',
    taken: { response: 'Starting agent design...', status: 'started' },
    event: {
      type: 'self_mod_started', data: { message: "Designing agent for 'wipe_disk'..." },
      line: "Designing agent for 'wipe_disk'...",
    },
    again: true,
  },
  {
    name: 'design', show: showDesign, control: '\u2609 Approve & Build', url: DESIGN_URL,
    body: { design_id: 'd-1' },
    before: ['Forwarding "Cache the index" to Scotty...'],
    refusal: { status: 'error', message: 'Design d-1 not found or already processed' },
    refused: 'Design "Cache the index": Design d-1 not found or already processed',
    noAnswer: 'Design "Cache the index": the request got no answer from the vessel. The proposal may still have been forwarded.',
    unconfirmed: 'Design "Cache the index": The vessel did not confirm the request (500). The proposal may still have been forwarded.',
    taken: { status: 'forwarded', design_id: 'd-1', build_id: 'b-2', message: 'Proposal approved' },
    event: {
      type: 'build_progress', line: 'Preparing build context...',
      data: { build_id: 'b-2', step: 'preparing', step_label: 'Preparing build context...', current: 1, total: 3 },
    },
    again: false,
  },
  {
    name: 'build', show: showBuild, control: RETRY, url: BUILD_URL,
    body: { build_id: 'b-1', resolution: 'retry_targeted' },
    before: [],
    refusal: { status: 'error', message: EXPIRED },
    refused: `Build "Add a cache": ${EXPIRED}`,
    noAnswer: `Build "Add a cache": "${RETRY}" got no answer from the vessel. It may still have been carried out.`,
    unconfirmed: `Build "Add a cache": The vessel did not confirm "${RETRY}" (500). It may still have been carried out.`,
    taken: { status: 'ok', resolution: 'retry_targeted', build_id: 'b-1' },
    event: {
      type: 'build_progress', line: 'Retrying build...',
      data: { build_id: 'b-1', step: 'retrying', step_label: 'Retrying build...', current: 1, total: 3 },
    },
    again: false,
  },
];

beforeEach(() => {
  sent = [];
  replies = [];
  unexpected = [];
  waiting = [];
  sequence = 0;
  localStorage.clear();
  useStore.setState(useStore.getInitialState(), true);
  useStore.setState({ chatHistory: [], liveGeneration: GENERATION, liveSequence: 0 });
  vi.stubGlobal('fetch', vi.fn(network));
});

afterEach(async ({ task }) => {
  waiting.forEach((settle) => settle(json({}))); // no effect on a reply that its case settled
  await turns();
  // BF-1186: a failed X case can leave a wait for the event's line (1,000 ms). It ends here, before the store is reset.
  if (task.result?.state === 'fail') await pause(1200);
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, '', '/');
  useStore.setState(useStore.getInitialState(), true);
  localStorage.clear();
  expect(unexpected).toEqual([]);
});

describe('BF-1150: a card of the main chat shows the answer of the vessel', () => {
  it.each(CARDS)('A-1 [$name] a refusal is shown in the words of the vessel', async (card) => {
    replies = [() => json(card.refusal)];
    await mount();
    card.show();
    const earlier = lines();

    press(card.control);
    await turns();

    expect(lines()).toEqual([...earlier, ...card.before, card.refused]);
    expect(page()).toContain(card.refused);
    expect(sent).toEqual([{ url: card.url, body: card.body, token: null }]);
  });

  it.each(CARDS.flatMap((card) => [
    { name: `${card.name}, no answer`, card, line: card.noAnswer, reply: () => Promise.reject(new TypeError('Failed to fetch')) },
    { name: `${card.name}, 500`, card, line: card.unconfirmed, reply: () => plain('Internal Server Error', 500) },
  ]))('A-2 [$name] the line says what is not known', async ({ card, line, reply }) => {
    replies = [reply];
    await mount();
    card.show();
    const earlier = lines();

    press(card.control);
    await turns();

    expect(lines()).toEqual([...earlier, ...card.before, line]);
    expect(page()).toContain(line);
  });

  it.each([
    { name: 'not JSON', reply: () => plain('<html></html>', 200) },
    { name: 'an error without words', reply: () => json({ status: 'error' }) },
    { name: 'blank words', reply: () => json({ status: 'error', message: ' ' }) },
  ])('A-3 [$name] an answer that says nothing is named as that', async ({ reply }) => {
    replies = [reply];
    await mount();
    showDesign();

    press('\u2609 Approve & Build');
    await turns();

    expect(lastLine()).toBe('Design "Cache the index": The vessel\'s answer to the request could not be read. '
      + 'The proposal may still have been forwarded.');
  });

  it.each(CARDS)('A-4 [$name] a request that was taken adds no line to that of its event', async (card) => {
    const held = hold();
    replies = [held.reply];
    await mount();
    card.show();
    const earlier = lines();

    press(card.control);
    await turns();
    frame(card.event.type, card.event.data);
    held.settle(json(card.taken));
    await turns();

    expect(sent).toHaveLength(1);
    expect(lines()).toEqual([...earlier, ...card.before, card.event.line]);
  });

  it.each(CARDS)('A-5 [$name] a second press while the request runs sends nothing', async (card) => {
    const held = hold();
    replies = [held.reply];
    await mount();
    card.show();
    const earlier = lines();

    press(card.control);
    press(card.control);
    await turns();

    expect(sent).toHaveLength(1);
    expect(lines()).toEqual([...earlier, ...card.before]);
    expect(locked(card.control)).toBe('true');
    held.settle(json(card.taken));
    await turns();
  });

  it.each(CARDS)('A-6 [$name] a press after the request was taken', async (card) => {
    const taken: Reply = () => json(card.taken);
    replies = card.again ? [taken, taken] : [taken];
    await mount();
    card.show();

    press(card.control);
    await turns();
    expect(locked(card.control)).toBe(card.again ? null : 'true');

    press(card.control);
    await turns();
    expect(sent).toHaveLength(card.again ? 2 : 1);
  });

  it('A-7 after the cleanup refusal, Abort works', async () => {
    replies = [() => json({ status: 'error', message: CLEANUP }), () => json({ status: 'ok', resolution: 'abort' })];
    await mount();
    showBuild();

    press(RETRY);
    await turns();
    expect(lastLine()).toBe(`Build "Add a cache": ${CLEANUP}`);
    expect(locked('Abort')).toBeNull();

    press('Abort');
    await turns();
    expect(sent.map((request) => request.body)).toEqual([
      { build_id: 'b-1', resolution: 'retry_targeted' }, { build_id: 'b-1', resolution: 'abort' },
    ]);
    expect(lastLine()).toBe(`Build "Add a cache": ${CLEANUP}`);
    expect(locked('Abort')).toBe('true');
  });

  it('A-8 two answers in the reverse order each name their card', async () => {
    const design = hold();
    const build = hold();
    replies = [design.reply, build.reply];
    await mount();
    showDesign();
    showBuild();

    press('\u2609 Approve & Build');
    press(RETRY);
    await turns();
    act(() => { useStore.getState().addChatMessage('user', 'Are you there?'); });
    build.settle(json({ status: 'error', message: EXPIRED }));
    await turns();
    design.settle(json({ status: 'error', message: 'Design d-1 not found or already processed' }));
    await turns();

    expect(lines().slice(-3)).toEqual([
      'Are you there?',
      `Build "Add a cache": ${EXPIRED}`,
      'Design "Cache the index": Design d-1 not found or already processed',
    ]);
  });

  it('A-9 the line is there when the chat was collapsed meanwhile', async () => {
    const held = hold();
    replies = [held.reply];
    await mount();
    showDesign();
    press('\u2609 Approve & Build');
    await turns();
    fireEvent.keyDown(screen.getByPlaceholderText('Ask ProbOS...'), { key: 'Escape' });
    expect(page()).not.toContain('Forwarding');

    held.settle(json({ status: 'error', message: 'Design d-1 not found or already processed' }));
    await turns();
    openChat();
    await turns();

    expect(page()).toContain('Forwarding');
    expect(page()).toContain('Design "Cache the index": Design d-1 not found or already processed');
  });

  it('A-10 a retried build that fails again with a report brings a card that works', async () => {
    replies = [
      () => json({ status: 'ok', resolution: 'retry_targeted', build_id: 'b-1' }),
      () => json({ status: 'error', message: EXPIRED }),
    ];
    await mount();
    showBuild();
    press(RETRY);
    await turns();
    showBuild();

    expect([locked(RETRY, 0), locked(RETRY, 1)]).toEqual(['true', null]);
    press(RETRY, 0);
    await turns();
    expect(sent).toHaveLength(1);
    press(RETRY, 1);
    await turns();
    expect(sent).toHaveLength(2);
    expect(lastLine()).toBe(`Build "Add a cache": ${EXPIRED}`);
  });

  it('A-11 the request carries the token of the page', async () => {
    window.history.replaceState(null, '', '/?token=abc');
    replies = [() => json({ status: 'forwarded' })];
    await mount();
    showDesign();

    press('\u2609 Approve & Build');
    await turns();

    expect(sent.map((request) => request.token)).toEqual(['Bearer abc']);
  });

  it('A-12 Build This Agent sends the enriched text and shares the lock of its card', async () => {
    const held = hold();
    const refusal = { response: 'Self-modification is not enabled.', status: 'error' };
    replies = [() => json({ enriched: 'Ask first, then wipe.' }), held.reply, () => json(refusal)];
    await mount();
    showAgent();
    press('Design Agent');
    fireEvent.change(screen.getByPlaceholderText(/DuckDuckGo/), { target: { value: 'ask first' } });
    press('Enrich Spec');
    await turns();

    press('Build Agent');
    await turns();
    expect(locked('\u2B22 Build This Agent')).toBe('true');
    press('\u2B22 Build This Agent');
    await turns();
    expect(sent.map((request) => request.url)).toEqual([ENRICH_URL, AGENT_URL]);
    expect(page()).toContain('Ask first, then wipe.');

    held.settle(json(refusal));
    await turns();
    press('\u2B22 Build This Agent');
    await turns();
    expect(sent).toHaveLength(3);
    expect(sent[2]).toMatchObject({ url: AGENT_URL, body: { intent_description: 'Ask first, then wipe.' } });
  });

  it('A-13 a body that JSON cannot hold is not sent, and the card stays open', async () => {
    const loop: Record<string, unknown> = {};
    loop.self = loop;
    await mount();
    showAgent(loop as Record<string, string>);
    const earlier = lines();

    press('Build Agent');
    await turns();

    expect(lines()).toEqual([...earlier, 'Agent "wipe_disk": The HXI could not send the request.']);
    expect(sent).toEqual([]);
    expect(locked('Build Agent')).toBeNull();
  });
});

async function pause(ms: number): Promise<void> {
  await act(async () => { await new Promise((resolve) => setTimeout(resolve, ms)); });
}

describe('BF-1186: the enriched text stays until the vessel takes the request', () => {
  const BUILD_THIS = '\u2B22 Build This Agent';
  const SPEC = 'Ask first, then wipe.';
  const STARTED = { response: 'Starting agent design...', status: 'started' };
  const guidance = (): HTMLElement => screen.getByPlaceholderText(/DuckDuckGo/);
  const enriched = (text: string): Reply => () => json({
    enriched: text, intent_name: 'wipe_disk', intent_description: 'wipe a disk', parameters: { device: 'which disk' },
    status: 'ok',
  });

  // The command line does not cancel its timers when it unmounts: focus (50 ms), thread scroll (100 ms) and blur (150 ms).
  // They end here after every E case, passed or failed: this hook runs before the shared teardown unmounts the chat.
  afterEach(async () => { await pause(200); });

  /** Opens the card's enriched text. The replies to Enrich Spec and to what follows are planned. */
  async function showSpec(...later: Reply[]): Promise<void> {
    replies = [enriched(SPEC), ...later];
    await mount();
    await pause(60); // the opened chat focuses its input after 50 ms
    showAgent();
    press('Design Agent');
    fireEvent.change(guidance(), { target: { value: 'ask first' } });
    press('Enrich Spec');
    await turns();
  }

  it.each([
    {
      name: 'a refusal', line: 'Agent "wipe_disk": Self-modification is not enabled.',
      reply: () => json({ response: 'Self-modification is not enabled.', status: 'error' }),
    },
    {
      name: 'a server error', reply: () => plain('Internal Server Error', 500),
      line: 'Agent "wipe_disk": The vessel did not confirm the request (500). The design may still have started.',
    },
    {
      name: 'not JSON', reply: () => plain('<html></html>', 200),
      line: 'Agent "wipe_disk": The vessel\'s answer to the request could not be read. The design may still have started.',
    },
    {
      name: 'no answer', reply: () => Promise.reject(new TypeError('Failed to fetch')),
      line: 'Agent "wipe_disk": the request got no answer from the vessel. The design may still have started.',
    },
  ])('E-1 [$name] the text and the guidance stay, and the line says why', async ({ line, reply }) => {
    await showSpec(reply);

    press(BUILD_THIS);
    await turns();

    expect(lastLine()).toBe(line);
    expect(page()).toContain(SPEC);
    expect(locked(BUILD_THIS)).toBeNull();
    press('Edit');
    expect(guidance()).toHaveValue('ask first');
  });

  it('E-2 the text and the focus stay while the request runs, and leave when the vessel took it', async () => {
    const held = hold();
    await showSpec(held.reply);
    act(() => { button(BUILD_THIS).focus(); });

    press(BUILD_THIS);
    await turns();
    expect(page()).toContain(SPEC);
    expect(locked(BUILD_THIS)).toBe('true');
    expect(button(BUILD_THIS)).toHaveFocus();

    held.settle(json(STARTED));
    await turns();
    expect(page()).not.toContain(SPEC);
    expect(screen.queryByPlaceholderText(/DuckDuckGo/)).toBeNull();
    expect(button('Design Agent')).toHaveFocus();
    press('Design Agent');
    expect(guidance()).toHaveValue('');
  });

  it('E-3 a focus elsewhere is not moved when the text leaves', async () => {
    const held = hold();
    await showSpec(held.reply);
    press(BUILD_THIS);
    await turns();
    const line = screen.getByPlaceholderText('Ask ProbOS...');
    act(() => { line.focus(); });

    held.settle(json(STARTED));
    await turns();

    expect(page()).not.toContain(SPEC);
    expect(line).toHaveFocus();
  });

  it.each([
    { name: 'Edit, the same text', away: 'Edit', text: SPEC },
    { name: 'Cancel, another text', away: 'Cancel', text: 'Ask twice, then wipe.' },
  ])('E-4 [$name] a text made while the request runs is not touched', async ({ away, text }) => {
    const held = hold();
    await showSpec(held.reply, enriched(text));
    press(BUILD_THIS);
    await turns();
    press(away);
    press('Design Agent'); // opens the form after Cancel; after Edit it is open already
    fireEvent.change(guidance(), { target: { value: 'ask twice' } });
    press('Enrich Spec');
    await turns();
    act(() => { button('Edit').focus(); });

    held.settle(json(STARTED));
    await turns();

    expect(sent.map((request) => request.url)).toEqual([ENRICH_URL, AGENT_URL, ENRICH_URL]);
    expect(page()).toContain(text);
    expect(button('Edit')).toHaveFocus();
    press('Edit');
    expect(guidance()).toHaveValue('ask twice');
  });

  it('E-5 the text and the focus leave also when the chat was collapsed and opened meanwhile', async () => {
    const held = hold();
    await showSpec(held.reply);
    press(BUILD_THIS);
    await turns();
    fireEvent.keyDown(screen.getByPlaceholderText('Ask ProbOS...'), { key: 'Escape' });
    expect(page()).not.toContain(SPEC);
    openChat();
    await pause(60); // the opened chat focuses its input after 50 ms
    act(() => { button(BUILD_THIS).focus(); });

    held.settle(json(STARTED));
    await turns();

    expect(page()).not.toContain(SPEC);
    expect(button('Design Agent')).toHaveFocus();
  });
});

describe('BF-1186: Approve Build shows the refusal of the vessel once', () => {
  const APPROVE = '\u2B22 Approve Build';
  // The words of APPROVE_REFUSED in src/probos/routers/build.py.
  const REFUSED = '/api/build/approve no longer runs a build (BF-897). Queue the build instead (/api/build/enqueue): '
    + 'it runs in its own worktree, and its branch is kept for delivery.';
  const BEFORE = 'Executing build: Add a cache...';
  const FROM_ANSWER = `Build "Add a cache": ${REFUSED}`;
  const FROM_EVENT = `Build not executed: ${REFUSED}`;
  const CHANGES = [{ path: 'src/cache.py', content: 'CACHE = {}\n', mode: 'create', after_line: null }];
  const refusal = (): Response => json({ status: 'error', build_id: 'b-7', message: REFUSED });

  async function showProposal(): Promise<string[]> {
    await mount();
    frame('build_generated', {
      build_id: 'b-7', title: 'Add a cache', description: 'A small cache', ad_number: 0, file_changes: CHANGES,
      change_count: 1, llm_output: '', builder_source: 'native',
      message: "Generated 1 file(s) for 'Add a cache' \u2014 review and approve to apply.",
    });
    return lines();
  }

  const refusalEvent = (): void => frame('build_failure', {
    build_id: 'b-7', message: FROM_EVENT, error: REFUSED, not_executed: true,
  });

  /** Waits until the answer's wait for the event's line (1,000 ms) is over. Each case ends its waits before it asserts. */
  async function waitOver(): Promise<void> {
    await turns();
    await pause(1200);
  }

  it('X-1 without the event, the answer gives the words of the vessel, also when a user and an agent quote its line', async () => {
    replies = [refusal];
    const earlier = await showProposal();

    press(APPROVE);
    act(() => {
      useStore.getState().addChatMessage('user', FROM_EVENT);
      useStore.getState().addChatMessage('agent', FROM_EVENT);
    });
    await waitOver();

    expect(lines()).toEqual([...earlier, BEFORE, FROM_EVENT, FROM_EVENT, FROM_ANSWER]);
    expect(sent).toEqual([{
      url: APPROVE_URL, token: null,
      body: { build_id: 'b-7', file_changes: CHANGES, title: 'Add a cache', description: 'A small cache', ad_number: 0 },
    }]);
    expect(locked(APPROVE)).toBeNull();
  });

  it.each([
    { name: 'before the answer', first: true },
    { name: 'after the answer', first: false },
  ])('X-2 [$name] the line of the event stands alone', async ({ first }) => {
    const held = hold();
    replies = [held.reply];
    const earlier = await showProposal();

    press(APPROVE);
    await turns();
    if (first) refusalEvent();
    held.settle(refusal());
    await turns();
    if (!first) refusalEvent();
    await waitOver();

    expect(lines()).toEqual([...earlier, BEFORE, FROM_EVENT]);
  });

  it.each([
    {
      name: 'a server error', reply: () => plain('Internal Server Error', 500),
      line: 'Build "Add a cache": The vessel did not confirm the request (500). It is not known whether the build ran.',
    },
    {
      name: 'not JSON', reply: () => plain('<html></html>', 200),
      line: 'Build "Add a cache": The vessel\'s answer to the request could not be read. It is not known whether the build ran.',
    },
    {
      name: 'no answer', reply: () => Promise.reject(new TypeError('Failed to fetch')),
      line: 'Build "Add a cache": the request got no answer from the vessel. It is not known whether the build ran.',
    },
  ])('X-3 [$name] the line says what is not known', async ({ line, reply }) => {
    replies = [reply];
    const earlier = await showProposal();

    press(APPROVE);
    await waitOver();

    expect(lines()).toEqual([...earlier, BEFORE, line]);
  });

  it('X-4 the event of an earlier press does not stand for a later answer', async () => {
    replies = [refusal, refusal];
    const earlier = await showProposal();

    press(APPROVE);
    refusalEvent();
    await waitOver();
    press(APPROVE);
    await waitOver();

    expect(lines()).toEqual([...earlier, BEFORE, FROM_EVENT, BEFORE, FROM_ANSWER]);
  });

  it('X-5 the button sends one request until the answer is handled, the wait for the line of the event included', async () => {
    const held = hold();
    replies = [held.reply, held.reply, held.reply];
    await showProposal();

    press(APPROVE);
    press(APPROVE);
    await turns();
    const running = locked(APPROVE);
    held.settle(refusal());
    await turns();
    press(APPROVE);
    const waiting = locked(APPROVE);
    await waitOver();

    expect(sent).toHaveLength(1);
    expect([running, waiting, locked(APPROVE)]).toEqual(['true', 'true', null]);
  });
});

describe('BF-1223: Skip and Reject say only what the press did', () => {
  const REST = 'This sent nothing to the vessel, and a request that was already sent is not taken back.';

  const PRESSES = [
    { name: 'agent', show: showAgent, approve: 'Build Agent', control: '\u2014 Skip', line: `Agent proposal skipped here. ${REST}` },
    { name: 'design', show: showDesign, approve: '\u2609 Approve & Build', control: 'Reject', line: `Design proposal rejected here. ${REST}` },
    {
      name: 'build', approve: '\u2B22 Approve Build', control: 'Reject', line: `Build proposal rejected here. ${REST}`,
      show: () => frame('build_generated', {
        build_id: 'b-7', title: 'Add a cache', description: 'A small cache', ad_number: 0, change_count: 1, llm_output: '',
        file_changes: [{ path: 'src/cache.py', content: 'CACHE = {}\n', mode: 'create', after_line: null }],
        builder_source: 'native', message: "Generated 1 file(s) for 'Add a cache' \u2014 review and approve to apply.",
      }),
    },
  ];
  /** The two cards whose request the vessel can take, each with what CARDS says about that request. */
  const TAKEN = [{ ...PRESSES[0], card: CARDS[0] }, { ...PRESSES[1], card: CARDS[1] }];

  /** How often `fetch` was called, the reads that `network` answers without a record included. */
  const asked = (): number => vi.mocked(fetch).mock.calls.length;

  afterEach(async () => { await pause(200); }); // the timers of the opened chat end here, as after the E cases

  /** Opens the chat with the card and checks the start: one such button, an open approval, no write. Returns the lines. */
  async function start({ show, control, approve }: (typeof PRESSES)[number]): Promise<string[]> {
    await mount();
    show();
    expect(screen.getAllByText(control)).toHaveLength(1);
    expect(locked(approve)).toBeNull();
    expect(sent).toEqual([]);
    return lines();
  }

  it.each(PRESSES)('K-1 [$name] on a card that sent nothing, each press adds its line and sends nothing', async (entry) => {
    const { control, line } = entry;
    const earlier = await start(entry);
    const before = asked();

    press(control);
    press(control);
    await turns();

    expect(lines()).toEqual([...earlier, line, line]);
    expect(page()).toContain(line);
    expect(asked()).toBe(before);
    expect(sent).toEqual([]);
  });

  it.each(TAKEN)('K-2 [$name] after the vessel took the request, the line does not deny it', async (entry) => {
    const { control, line, card } = entry;
    const request = { url: card.url, body: card.body, token: null };
    const approve = card.again ? null : 'true';
    replies = [() => json(card.taken)];
    const earlier = await start(entry);
    press(card.control);
    await turns();
    expect(sent).toEqual([request]);
    expect(lines()).toEqual([...earlier, ...card.before]);
    expect(locked(card.control)).toBe(approve);
    const before = asked();

    press(control);
    await turns();

    expect(lines()).toEqual([...earlier, ...card.before, line]);
    expect(asked()).toBe(before);
    expect(sent).toEqual([request]);
    expect(locked(card.control)).toBe(approve);
  });

  it('K-3 while Build Agent waits for its answer, Skip adds its line and the request goes on', async () => {
    const [entry] = TAKEN;
    const { control, line, card } = entry;
    const held = hold();
    replies = [held.reply];
    const earlier = await start(entry);
    press(card.control);
    await turns();
    expect(sent).toHaveLength(1);
    expect(locked(card.control)).toBe('true');
    const before = asked();

    press(control);
    await turns();

    expect(lines()).toEqual([...earlier, ...card.before, line]);
    expect(asked()).toBe(before);
    expect(locked(card.control)).toBe('true');
    held.settle(json(card.taken));
    await turns();
    expect(locked(card.control)).toBeNull();
    expect(sent).toHaveLength(1);
  });

  it.each(TAKEN)('K-4 [$name] after the press, the card can still send its request', async (entry) => {
    const { control, card } = entry;
    replies = [() => json(card.taken)];
    await start(entry);
    const before = asked();

    press(control);
    await turns();
    expect(asked()).toBe(before);
    expect(sent).toEqual([]);
    expect(locked(card.control)).toBeNull();

    press(card.control);
    await turns();
    expect(sent).toEqual([{ url: card.url, body: card.body, token: null }]);
  });
});
