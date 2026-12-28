/** BF-1150 (#2034 F316): the main chat shows the vessel's answer to what its cards send. The component and the store are
 * real. `fetch` is doubled: READS and WRITES list its routes, and a request for anything else fails the case. */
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
const WRITES = [AGENT_URL, DESIGN_URL, BUILD_URL, ENRICH_URL];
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

afterEach(async () => {
  waiting.forEach((settle) => settle(json({}))); // no effect on a reply that its case settled
  await turns();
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
