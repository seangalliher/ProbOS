/**
 * AD-1312 S4 (S4-D1, S4-D3, S4-D4, S4-D5, S4-D14, S4-D15), section 6.4: the capability editor's drafts. Each case mounts the editor
 * through its real reader and writer with `fetch` stubbed, so the reads, the route, the method, the headers and the body are what the
 * ship would receive, in the order it would receive them. Presses and keys go through user-event; a held answer is a promise the case
 * settles inside `act`. The editor reads no store (no useStore or useSettingsStore state is mounted), so cleanup, restoring the console
 * spy, unstubbing `fetch` and clearing localStorage restore everything a case touches.
 */
import { Profiler } from 'react';
import { describe, it, expect, afterEach, vi } from 'vitest';
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { CapabilityPanel, type AgentCapability, type MeshIntent } from '../CapabilityPanel';
import { FINISH_FIRST, GONE_TEXT, PRE_READ_FAILED, W5_MESH_DISABLE } from '../../crew/accessDraft';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

type Caps = { tools: AgentCapability[]; skills: AgentCapability[]; mesh_intents: MeshIntent[] };
type Reply = () => Response | Promise<Response>;
interface Call { url: string; method: string; headers: unknown; body: string | null }

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

function held<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve: (value: T) => void = () => undefined;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

const tool = (id: string, name: string, over: Partial<AgentCapability> = {}): AgentCapability => ({
  id, name, granted: true, source: 'grant', origin: 'built_in', permission: 'read', ...over,
});
const mesh = (id: string, over: Partial<MeshIntent> = {}): MeshIntent => ({
  id, name: id, description: `${id} description`, requires_consensus: false, tier: 'core', origin: 'built_in',
  reachable: true, served: false, granted: true, source: 'role_default', ...over,
});

// Section 6.4's fixture: tools file_reader (grant, read, g1) and web_search (restriction, read, g2); skills summarize (grant) and
// translate (restriction); mesh http_fetch (role_default).
const kirkCaps = (): Caps => ({
  tools: [
    tool('file_reader', 'File Reader', { grant_id: 'g1' }),
    tool('web_search', 'Web Search', { granted: false, source: 'restriction', origin: 'mcp', grant_id: 'g2' }),
  ],
  skills: [
    { id: 'summarize', name: 'Summarize', granted: true, source: 'grant' },
    { id: 'translate', name: 'Translate', granted: false, source: 'restriction' },
  ],
  mesh_intents: [mesh('http_fetch')],
});
const spockCaps = (): Caps => ({
  tools: [tool('phaser_control', 'Phaser Control', { grant_id: 'g20' })],
  skills: [],
  mesh_intents: [mesh('http_fetch')],
});
const plus = (caps: Caps, ...records: AgentCapability[]): Caps => ({ ...caps, tools: [...caps.tools, ...records] });

/** The ship: reads answer per crew member in order (the last answer repeats); every POST answers `write`. An unscripted read throws. */
function ship(reads: Record<string, Array<object | Reply>>, write: Reply = () => json({ ok: true })): Call[] {
  const calls: Call[] = [];
  const served = new Map<string, number>();
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const call: Call = {
      url: String(input), method: init?.method ?? 'GET', headers: init?.headers, body: typeof init?.body === 'string' ? init.body : null,
    };
    calls.push(call);
    if (call.method === 'POST') return write();
    const agent = /^\/api\/agent\/([^/]+)\/capabilities$/.exec(call.url)?.[1] ?? '';
    const queue = reads[agent];
    if (queue === undefined) throw new Error(`no read is scripted for ${call.url}`);
    const at = served.get(agent) ?? 0;
    served.set(agent, at + 1);
    const answer = queue[Math.min(at, queue.length - 1)];
    return typeof answer === 'function' ? (answer as Reply)() : json(answer);
  }));
  return calls;
}
const gets = (calls: Call[], agent = 'kirk'): Call[] => calls.filter((call) => call.method === 'GET' && call.url === `/api/agent/${agent}/capabilities`);
const posts = (calls: Call[]): Call[] => calls.filter((call) => call.method === 'POST');

const panelFor = (agentId: string): React.JSX.Element => <CapabilityPanel agentId={agentId} callsign={agentId === 'kirk' ? 'Kirk' : 'Spock'} />;
const mount = (agentId = 'kirk'): ReturnType<typeof render> => render(panelFor(agentId));
const loaded = (): Promise<HTMLElement> => screen.findByTestId('capability-panel');
const strip = (): HTMLElement => screen.getByTestId('cap-draft');
const applyButton = (): HTMLElement => screen.getByTestId('cap-draft-confirm');
const discardButton = (): HTMLElement => screen.getByTestId('cap-draft-cancel');
const stripStatus = (): string => within(strip()).getByRole('status').textContent ?? '';
const textOf = (testId: string): string => screen.getByTestId(testId).textContent ?? '';
const draftTexts = (): Array<string | null> => Array.from(strip().querySelectorAll('dd'), (node) => node.textContent);
const openers = (): HTMLElement[] => Array.from(document.querySelectorAll<HTMLElement>('[data-access-opener]'));
const fail: Reply = () => { throw new TypeError('network down'); };
/** One macrotask: every microtask chain a held answer set going (parse, setter, next call) has run to its end when this resolves. */
const turn = (): Promise<void> => new Promise((resolve) => { setTimeout(resolve, 0); });

/** Records, once per committed render of the panel, whether the strip is on screen: the render-phase clear discards renders React never commits. */
const logged = (log: boolean[], element: React.JSX.Element): React.JSX.Element => (
  <Profiler id="capability-panel" onRender={() => { log.push(document.querySelector('[data-testid="cap-draft"]') !== null); }}>
    {element}
  </Profiler>
);

// Typed here, not imported, so a reworded W1 fails the cases that compare it.
const W1 = 'Adds a restriction at none and revokes every record of this tool already on file for this crew member, Tool Certifications records included. It lowers the tool to none.';
// Typed here, not imported, so a reworded S1 fails the cases that compare it.
const EXPLICIT_ONLY_TEXT = 'Explicit records only; the effective permission is not reported';

describe('CapabilityPanel drafts (AD-1312 S4, 6.4)', () => {
  it('6.4-1 pressing "Grant…" on a skill opens cap-draft after its row, expands that opener and blocks every other opener', async () => {
    const user = userEvent.setup();
    const calls = ship({ kirk: [kirkCaps()] });
    mount();
    await loaded();

    // Premise: five openers exist (two tools, two skills, one mesh capability), none is expanded or blocked, no draft is open, one read was made.
    expect(openers()).toHaveLength(5);
    expect(openers().every((opener) => opener.getAttribute('aria-expanded') === 'false' && !opener.hasAttribute('aria-disabled'))).toBe(true);
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    expect(calls).toHaveLength(1);

    const opener = screen.getByTestId('cap-toggle-skill-translate');
    expect(opener.textContent).toBe('Grant…');
    await user.click(opener);

    const draft = strip();
    expect(screen.getByTestId('cap-row-skill-translate').nextElementSibling).toBe(draft.parentElement);
    expect(document.activeElement).toBe(discardButton());
    expect(opener.getAttribute('aria-expanded')).toBe('true');
    expect(draft.parentElement?.id).toBeTruthy();
    expect(opener.getAttribute('aria-controls')).toBe(draft.parentElement?.id);
    const others = openers().filter((other) => other !== opener);
    expect(others).toHaveLength(4);
    for (const other of others) {
      expect(other.getAttribute('aria-disabled')).toBe('true');
      expect(other.getAttribute('title')).toBe(FINISH_FIRST);
    }
    expect(calls).toHaveLength(1);
  });

  it('6.4-2 a tool "Restrict…" draft on file_reader reads Kirk, the item, the records now, the change, S1 and W1, line by line', async () => {
    const user = userEvent.setup();
    ship({ kirk: [kirkCaps()] });
    mount();
    await loaded();
    expect(textOf('cap-toggle-tool-file_reader')).toBe('Restrict…');

    await user.click(screen.getByTestId('cap-toggle-tool-file_reader'));
    expect(Array.from(strip().querySelectorAll('dt'), (node) => node.textContent))
      .toEqual(['Crew member', 'Item', 'Now', 'Change', 'Source', 'What the ship does']);
    expect(draftTexts()).toEqual(['Kirk', 'File Reader (tool)', 'Granted explicitly · read', 'A restriction at none', EXPLICIT_ONLY_TEXT, W1]);
  });

  it('6.4-3 Escape in the strip is prevented for the parent, discards the draft, focuses the opener and sends nothing', async () => {
    const user = userEvent.setup();
    const calls = ship({ kirk: [kirkCaps()] });
    const seen: Array<{ key: string; prevented: boolean }> = [];
    render(
      <div onKeyDown={(event) => { seen.push({ key: event.key, prevented: event.defaultPrevented }); }}>
        {panelFor('kirk')}
      </div>,
    );
    await loaded();
    const opener = screen.getByTestId('cap-toggle-skill-translate');
    await user.click(opener);
    // Premise: focus is in the strip, so the key reaches it, and the parent listener is the one that records it.
    expect(document.activeElement).toBe(discardButton());

    await user.keyboard('{Escape}');
    expect(seen.filter((entry) => entry.key === 'Escape')).toEqual([{ key: 'Escape', prevented: true }]);
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    expect(document.activeElement).toBe(opener);
    expect(calls).toHaveLength(1);
  });

  it('6.4-4 Apply reads, writes once and reads again; no row changes before the answer; the POST is today\'s route, headers and body', async () => {
    const user = userEvent.setup();
    const reply = held<Response>();
    // The first re-read keeps the old restriction, a shape the route no longer gives a tool after #2155; it stands for the generic surviving-opener path, and 6.4-17 is the route's shape.
    const after = plus(kirkCaps(), tool('web_search', 'Web Search', { origin: 'mcp', grant_id: 'g3' }));
    const calls = ship({ kirk: [kirkCaps(), kirkCaps(), after] }, () => reply.promise);
    mount();
    await loaded();

    const opener = screen.getByTestId('cap-toggle-tool-web_search');
    expect(opener.textContent).toBe('Grant…');
    expect(textOf('cap-state-tool-web_search')).toBe('Off');
    await user.click(opener);
    await user.click(applyButton());
    await waitFor(() => expect(posts(calls)).toHaveLength(1));

    // The first GET is the editor's own read; Apply then reads, writes, and (after the answer) reads again.
    expect(calls.map((call) => call.method)).toEqual(['GET', 'GET', 'POST']);
    const post = posts(calls)[0];
    expect(post.url).toBe('/api/agent/kirk/capabilities/set');
    expect(Object.fromEntries(new Headers(post.headers as HeadersInit))).toEqual({ 'content-type': 'application/json' });
    expect(post.body).toBe('{"kind":"tool","id":"web_search","enabled":true,"reason":"Captain enabled capability"}');

    // The write is in flight: no row has changed, and Apply is busy and still focused.
    expect(textOf('cap-state-tool-web_search')).toBe('Off');
    expect(screen.queryByTestId('cap-state-tool-web_search-2')).toBeNull();
    expect(applyButton().getAttribute('aria-busy')).toBe('true');
    expect(document.activeElement).toBe(applyButton());

    await act(async () => { reply.resolve(json({ ok: true })); });
    await screen.findByTestId('cap-draft-outcome');
    expect(calls.map((call) => call.method)).toEqual(['GET', 'GET', 'POST', 'GET']);
    expect(textOf('cap-draft-outcome')).toBe('Applied. The ship lists a new grant at read.');
    expect(textOf('cap-state-tool-web_search-2')).toBe('On');
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    expect(document.activeElement).toBe(screen.getByTestId('cap-toggle-tool-web_search'));

    // Review round 1 (finding 1): the re-read drops the draft's own row, so its opener goes in the same commit and the region takes focus.
    cleanup();
    const replaced: Caps = { ...kirkCaps(), tools: [kirkCaps().tools[0], tool('web_search', 'Web Search', { origin: 'mcp', grant_id: 'g5' })] };
    const secondCalls = ship({ kirk: [kirkCaps(), kirkCaps(), replaced] });
    mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-tool-web_search'));
    await user.click(applyButton());
    await screen.findByTestId('cap-draft-outcome');
    expect(secondCalls.map((call) => call.method)).toEqual(['GET', 'GET', 'POST', 'GET']);
    expect(screen.getByTestId('cap-toggle-tool-web_search')).toBeTruthy();
    expect(screen.getByRole('region', { name: 'Capabilities editor' })).toHaveFocus();
    expect(screen.queryByTestId('cap-draft')).toBeNull();
  });

  it('6.4-5 a skill grant whose re-read still reads restricted says T8 (sent, no change); with no answer it says T9 (no change) and the strip stays', async () => {
    const user = userEvent.setup();
    ship({ kirk: [kirkCaps()] });
    mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-skill-translate'));
    await user.click(applyButton());
    expect((await screen.findByTestId('cap-draft-outcome')).textContent).toBe('Sent, but a fresh read shows no change.');
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    cleanup();

    // The POST is rejected instead (no answer), with the same re-read.
    ship({ kirk: [kirkCaps()] }, fail);
    mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-skill-translate'));
    await user.click(applyButton());
    await waitFor(() => expect(stripStatus()).toBe('No answer, and a fresh read shows no change.'));
    expect(screen.queryByTestId('cap-draft-outcome')).toBeNull();
    expect(applyButton().hasAttribute('aria-disabled')).toBe(false);
    expect(applyButton().hasAttribute('aria-busy')).toBe(false);
  });

  it('6.4-6 a 404, 422 or 503 is refused with its sentence before any re-read, focus stays on Apply, and a second Apply after the 503 succeeds', async () => {
    const user = userEvent.setup();
    const answers: Response[] = [
      json({ detail: 'Skill not found: translate' }, 404),
      json({ detail: [{ loc: ['body', 'id'], msg: 'field required' }] }, 422),
      json({ detail: 'skill_grant_store_unavailable' }, 503),
    ];
    const granted: Caps = { ...kirkCaps(), skills: [kirkCaps().skills[0], { id: 'translate', name: 'Translate', granted: true, source: 'grant' }] };
    // Reads: the editor's, then one fresh read per Apply (four), then the re-read after the last Apply's write.
    const calls = ship({ kirk: [kirkCaps(), kirkCaps(), kirkCaps(), kirkCaps(), kirkCaps(), granted] }, () => answers.shift() ?? json({ ok: true }));
    mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-skill-translate'));

    await user.click(applyButton());
    await waitFor(() => expect(stripStatus()).toBe('Refused: Skill not found: translate. Nothing changed.'));
    expect(posts(calls)).toHaveLength(1);
    expect(gets(calls)).toHaveLength(2);
    expect(document.activeElement).toBe(applyButton());
    expect(screen.getByTestId('cap-draft')).toBeInTheDocument();

    await user.click(applyButton());
    await waitFor(() => expect(stripStatus()).toBe('Refused as malformed. Nothing changed.'));
    expect(document.activeElement).toBe(applyButton());

    await user.click(applyButton());
    await waitFor(() => expect(stripStatus()).toBe('Unavailable: skill_grant_store_unavailable. Nothing changed; Apply can be tried again.'));
    expect(gets(calls)).toHaveLength(4);
    expect(document.activeElement).toBe(applyButton());

    await user.click(applyButton());
    expect((await screen.findByTestId('cap-draft-outcome')).textContent).toBe('Applied. The ship now reports: On (Granted explicitly).');
    expect(posts(calls)).toHaveLength(4);
  });

  it('6.4-7 a rejected POST with a re-read that lists the new restriction says T9 and closes the strip; an unchanged re-read leaves it open', async () => {
    const user = userEvent.setup();
    // BF-1061 (#2155): the route's Off row is a restriction at none, so that is the row the re-read lists.
    const restricted = plus(kirkCaps(), tool('file_reader', 'File Reader', { granted: false, source: 'restriction', permission: 'none', grant_id: 'g5' }));
    ship({ kirk: [kirkCaps(), kirkCaps(), restricted] }, fail);
    mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-tool-file_reader'));
    await user.click(applyButton());
    expect((await screen.findByTestId('cap-draft-outcome')).textContent).toBe('No answer, but a fresh read shows the change applied.');
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    cleanup();

    ship({ kirk: [kirkCaps()] }, fail);
    mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-tool-file_reader'));
    await user.click(applyButton());
    await waitFor(() => expect(stripStatus()).toBe('No answer, and a fresh read shows no change.'));
    expect(screen.getByTestId('cap-draft')).toBeInTheDocument();
    expect(screen.queryByTestId('cap-draft-outcome')).toBeNull();
    expect(applyButton().hasAttribute('aria-disabled')).toBe(false);
  });

  it('6.4-8 a 500 says the ship answered HTTP 500 with the re-read\'s verdict; a skill that still reads restricted gives the same sentence', async () => {
    const user = userEvent.setup();
    ship({ kirk: [kirkCaps()] }, () => json({ detail: 'boom' }, 500));
    mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-tool-web_search'));
    await user.click(applyButton());
    await waitFor(() => expect(stripStatus()).toBe('The ship answered HTTP 500, and a fresh read shows no change.'));
    cleanup();

    ship({ kirk: [kirkCaps()] }, () => json({ detail: 'boom' }, 500));
    mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-skill-translate'));
    await user.click(applyButton());
    await waitFor(() => expect(stripStatus()).toBe('The ship answered HTTP 500, and a fresh read shows no change.'));
  });

  it('6.4-9 a fresh read that lists a second record of the tool sends nothing, says T1, disables Apply and focuses Discard', async () => {
    const user = userEvent.setup();
    const second = plus(kirkCaps(), tool('file_reader', 'File Reader', { granted: false, source: 'restriction', grant_id: 'g9' }));
    const calls = ship({ kirk: [kirkCaps(), second] });
    mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-tool-file_reader'));
    // Premise: Apply is available while the draft matches what the ship reports.
    expect(applyButton().hasAttribute('aria-disabled')).toBe(false);
    expect(screen.queryByTestId('cap-draft-stale')).toBeNull();

    await user.click(applyButton());
    await waitFor(() => expect(screen.getByTestId('cap-draft-stale')).toBeInTheDocument());
    expect(posts(calls)).toHaveLength(0);
    expect(textOf('cap-draft-stale')).toBe('Now Granted explicitly · read; Restricted · read; this draft was made from Granted explicitly · read.');
    expect(applyButton().getAttribute('aria-disabled')).toBe('true');
    expect(document.activeElement).toBe(discardButton());

    // A press on the disabled Apply sends nothing, and reads nothing.
    await user.click(applyButton());
    expect(posts(calls)).toHaveLength(0);
    expect(gets(calls)).toHaveLength(2);
  });

  it('6.4-10 a fresh read without the skill sends nothing, says T2 after the mesh list with Discard focused, and Discard focuses the region', async () => {
    const user = userEvent.setup();
    const gone: Caps = { ...kirkCaps(), skills: kirkCaps().skills.filter((skill) => skill.id !== 'translate') };
    const calls = ship({ kirk: [kirkCaps(), gone] });
    mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-skill-translate'));
    // Premise: the strip starts under its row, and its row exists.
    expect(screen.getByTestId('cap-row-skill-translate').nextElementSibling).toBe(strip().parentElement);

    await user.click(applyButton());
    await waitFor(() => expect(screen.getByTestId('cap-draft-gone')).toBeInTheDocument());
    expect(posts(calls)).toHaveLength(0);
    expect(textOf('cap-draft-gone')).toBe(GONE_TEXT);
    expect(screen.queryByTestId('cap-toggle-skill-translate')).toBeNull();
    const region = screen.getByRole('region', { name: 'Capabilities editor' });
    expect(region.contains(strip())).toBe(true);
    expect(screen.getByTestId('mesh-row-http_fetch').compareDocumentPosition(strip()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(document.activeElement).toBe(discardButton());

    await user.click(discardButton());
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    expect(document.activeElement).toBe(region);
    // Premise: openers are still rendered, so none being aria-disabled is a reading of them.
    expect(openers().length).toBeGreaterThan(0);
    expect(openers().some((opener) => opener.hasAttribute('aria-disabled'))).toBe(false);
  });

  it('6.4-11 a fresh read that fails says T3, sends nothing and leaves focus on Apply', async () => {
    const user = userEvent.setup();
    const calls = ship({ kirk: [kirkCaps(), () => json({ detail: 'registry down' }, 503)] });
    mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-skill-translate'));
    await user.click(applyButton());
    await waitFor(() => expect(stripStatus()).toBe(PRE_READ_FAILED));
    expect(gets(calls)).toHaveLength(2);
    expect(posts(calls)).toHaveLength(0);
    expect(document.activeElement).toBe(applyButton());
  });

  it("6.4-12 Kirk's late fresh read lands nowhere once Spock is shown: no strip under Spock, no POST, no focus taken, Spock's rows kept", async () => {
    const user = userEvent.setup();
    const kirkFresh = held<Response>();
    const calls = ship({ kirk: [kirkCaps(), () => kirkFresh.promise], spock: [spockCaps()] });
    const log: boolean[] = [];
    const view = render(logged(log, panelFor('kirk')));
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-tool-file_reader'));
    await user.click(applyButton());
    await waitFor(() => expect(gets(calls)).toHaveLength(2));
    // Premise: Kirk's strip was on screen in the last committed render, and his fresh read is the one held.
    expect(log[log.length - 1]).toBe(true);
    const committed = log.length;

    view.rerender(logged(log, panelFor('spock')));
    expect(log.length).toBeGreaterThan(committed);
    expect(log.slice(committed).every((present) => !present)).toBe(true);
    await screen.findByTestId('cap-row-tool-phaser_control');

    await act(async () => { kirkFresh.resolve(json(kirkCaps())); await turn(); });
    expect(posts(calls)).toHaveLength(0);
    expect(screen.getByTestId('cap-row-tool-phaser_control')).toBeInTheDocument();
    expect(screen.queryByTestId('cap-row-tool-file_reader')).toBeNull();
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    cleanup();

    // Second run: Spock's own draft is open with focus on its Apply when Kirk's late read lands, with file_reader's records changed.
    const lateFresh = held<Response>();
    const changed = plus(kirkCaps(), tool('file_reader', 'File Reader', { granted: false, source: 'restriction', grant_id: 'g9' }));
    const lateCalls = ship({ kirk: [kirkCaps(), () => lateFresh.promise], spock: [spockCaps()] });
    const second = mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-tool-file_reader'));
    await user.click(applyButton());
    await waitFor(() => expect(gets(lateCalls)).toHaveLength(2));
    second.rerender(panelFor('spock'));
    await user.click(await screen.findByTestId('cap-toggle-tool-phaser_control'));
    act(() => { applyButton().focus(); });
    // Premise: the strip on screen is Spock's, and focus is on its Apply.
    expect(draftTexts()[0]).toBe('Spock');
    expect(document.activeElement).toBe(applyButton());

    await act(async () => { lateFresh.resolve(json(changed)); await turn(); });
    expect(document.activeElement).toBe(applyButton());
    expect(stripStatus()).toBe('');
    expect(posts(lateCalls)).toHaveLength(0);
  });

  it('6.4-13 two records of one tool are two rows with their own openers and no key warning, in the editor and in inspect mode', async () => {
    const user = userEvent.setup();
    const errors = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    const sameKey = (): number => errors.mock.calls.filter((args) => args.some((arg) => String(arg).includes('same key'))).length;

    // Premise: the spy hears a duplicate-key warning, so a zero below is not a spy that cannot.
    render(<ul>{['a', 'a'].map((key, index) => <li key={key}>{index}</li>)}</ul>);
    expect(sameKey()).toBeGreaterThan(0);
    cleanup();
    errors.mockClear();

    const twoRecords: Caps = {
      ...kirkCaps(),
      tools: [
        tool('file_writer', 'File Writer', { permission: 'write', grant_id: 'g3' }),
        tool('file_writer', 'File Writer', { granted: false, source: 'restriction', permission: 'read', grant_id: 'g4' }),
      ],
    };
    const reread = held<Response>();
    const third = { ...twoRecords, tools: [...twoRecords.tools, tool('file_writer', 'File Writer', { permission: 'read', grant_id: 'g5' })] };
    const calls = ship({ kirk: [twoRecords, twoRecords, () => reread.promise] });
    mount();
    await loaded();

    expect(document.querySelectorAll('[data-testid="cap-row-tool-file_writer"]')).toHaveLength(2);
    expect(textOf('cap-toggle-tool-file_writer')).toBe('Restrict…');
    expect(textOf('cap-toggle-tool-file_writer-2')).toBe('Grant…');
    expect(textOf('cap-state-tool-file_writer')).toBe('On');
    expect(textOf('cap-state-tool-file_writer-2')).toBe('Off');
    expect(textOf('cap-source-tool-file_writer')).toBe('Granted explicitly · write');
    expect(textOf('cap-source-tool-file_writer-2')).toBe('Restricted · read');

    await user.click(screen.getByTestId('cap-toggle-tool-file_writer'));
    expect(draftTexts()[2]).toBe('Granted explicitly · write; Restricted · read');
    await user.click(screen.getByTestId('cap-toggle-tool-file_writer'));
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    await user.click(screen.getByTestId('cap-toggle-tool-file_writer-2'));
    expect(draftTexts()[2]).toBe('Granted explicitly · write; Restricted · read');

    // Apply on the second record: after the write is answered and before the re-read, nothing has changed.
    await user.click(applyButton());
    await waitFor(() => expect(posts(calls)).toHaveLength(1));
    expect(posts(calls)[0].body).toBe('{"kind":"tool","id":"file_writer","enabled":true,"reason":"Captain enabled capability"}');
    await waitFor(() => expect(gets(calls)).toHaveLength(3));
    expect(document.querySelectorAll('[data-testid="cap-row-tool-file_writer"]')).toHaveLength(2);
    expect(textOf('cap-state-tool-file_writer')).toBe('On');
    expect(textOf('cap-state-tool-file_writer-2')).toBe('Off');
    expect(screen.queryByTestId('cap-toggle-tool-file_writer-3')).toBeNull();

    await act(async () => { reread.resolve(json(third)); });
    await screen.findByTestId('cap-draft-outcome');
    expect(document.querySelectorAll('[data-testid="cap-row-tool-file_writer"]')).toHaveLength(3);
    expect(textOf('cap-state-tool-file_writer-3')).toBe('On');
    expect(sameKey()).toBe(0);
    cleanup();

    ship({ kirk: [twoRecords] });
    render(<CapabilityPanel agentId="kirk" mode="inspect" />);
    await loaded();
    expect(document.querySelectorAll('[data-testid="cap-row-tool-file_writer"]')).toHaveLength(2);
    expect(sameKey()).toBe(0);
  });

  it('6.4-14 a 503 read says so, Retry focuses the region before the status unmounts and reads again; a malformed row is a failed read', async () => {
    const user = userEvent.setup();
    const calls = ship({ kirk: [() => json({ detail: 'registry down' }, 503), kirkCaps()] });
    mount();
    expect((await screen.findByRole('status', { name: 'Capabilities status' })).textContent).toBe('Capabilities: Unavailable. Retry the request.');
    expect(screen.queryByTestId('capability-panel')).toBeNull();
    const region = screen.getByRole('region', { name: 'Capabilities editor' });

    await user.click(screen.getByRole('button', { name: 'Retry Capabilities' }));
    expect(document.activeElement).toBe(region);
    await loaded();
    expect(gets(calls)).toHaveLength(2);
    expect(document.activeElement).toBe(region);
    cleanup();

    // Through the real reader: a tool whose name is an object is a failed read with no render error.
    const errors = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    ship({ kirk: [kirkCaps()] });
    mount();
    await loaded();
    expect(errors).not.toHaveBeenCalled();
    cleanup();

    ship({ kirk: [{ ...kirkCaps(), tools: [{ ...tool('file_reader', 'File Reader'), name: { first: 'File' } }] }] });
    mount();
    expect((await screen.findByRole('status', { name: 'Capabilities status' })).textContent).toBe('Capabilities: Request failed. Retry the request.');
    expect(screen.queryByTestId('capability-panel')).toBeNull();
    expect(errors).not.toHaveBeenCalled();
  });

  it('6.4-15 a mesh "Disable…" draft says Disabled for this crew member and W5, POSTs kind capability, and shows the state read back', async () => {
    const user = userEvent.setup();
    const disabled: Caps = { ...kirkCaps(), mesh_intents: [mesh('http_fetch', { granted: false, source: 'restriction' })] };
    const calls = ship({ kirk: [kirkCaps(), kirkCaps(), disabled] });
    mount();
    await loaded();
    expect(textOf('mesh-state-http_fetch')).toBe('Enabled');
    expect(textOf('mesh-toggle-http_fetch')).toBe('Disable…');

    await user.click(screen.getByTestId('mesh-toggle-http_fetch'));
    expect(draftTexts()[3]).toBe('Disabled for this crew member');
    expect(draftTexts()[5]).toBe(W5_MESH_DISABLE);
    await user.click(applyButton());
    expect((await screen.findByTestId('cap-draft-outcome')).textContent).toBe('Applied. The ship now reports: Disabled for this crew member.');

    expect(posts(calls)).toHaveLength(1);
    expect(posts(calls)[0].url).toBe('/api/agent/kirk/capabilities/set');
    expect(posts(calls)[0].body).toBe('{"kind":"capability","id":"http_fetch","enabled":false,"reason":"Captain disabled capability"}');
    expect(textOf('mesh-state-http_fetch')).toBe('Disabled');
    expect(textOf('mesh-toggle-http_fetch')).toBe('Enable…');

    // Review round 2: the pre-read already removed the opener (served rows have none), and the re-read fails before that commit.
    cleanup();
    const servedRead: Caps = { ...kirkCaps(), mesh_intents: [mesh('http_fetch', { served: true })] };
    const fetchCapabilities = vi.fn().mockResolvedValueOnce(kirkCaps()).mockResolvedValueOnce(servedRead).mockRejectedValueOnce(new Error('down'));
    const setCapability = vi.fn().mockResolvedValue({ status: 200, detail: null, body: { ok: true } });
    render(<CapabilityPanel agentId="kirk" callsign="Kirk" deps={{ fetchCapabilities, setCapability }} />);
    await loaded();
    await user.click(screen.getByTestId('mesh-toggle-http_fetch'));
    await user.click(applyButton());
    await waitFor(() => expect(fetchCapabilities).toHaveBeenCalledTimes(3));
    expect(setCapability).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.queryByTestId('mesh-toggle-http_fetch')).toBeNull());
    expect(screen.getByRole('region', { name: 'Capabilities editor' })).toHaveFocus();
    expect(screen.queryByTestId('cap-draft')).toBeNull();
  });

  it("6.4-16 Kirk's late POST and re-read leave Spock's rows and outcome line alone, and Kirk's outcome line shows when Kirk returns", async () => {
    const user = userEvent.setup();
    const reply = held<Response>();
    const after = plus(kirkCaps(), tool('web_search', 'Web Search', { origin: 'mcp', grant_id: 'g3' }));
    const calls = ship({ kirk: [kirkCaps(), kirkCaps(), after], spock: [spockCaps()] }, () => reply.promise);
    const view = mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-tool-web_search'));
    await user.click(applyButton());
    await waitFor(() => expect(posts(calls)).toHaveLength(1));

    view.rerender(panelFor('spock'));
    await screen.findByTestId('cap-row-tool-phaser_control');
    await act(async () => { reply.resolve(json({ ok: true })); });
    // Kirk's re-read was made, so the continuation ran to its end while Spock's rows were on screen.
    await waitFor(() => expect(gets(calls)).toHaveLength(3));
    await act(async () => { await turn(); });

    expect(screen.getByTestId('cap-row-tool-phaser_control')).toBeInTheDocument();
    expect(screen.queryByTestId('cap-row-tool-web_search')).toBeNull();
    expect(screen.queryByTestId('cap-draft-outcome')).toBeNull();
    expect(screen.queryByTestId('cap-draft')).toBeNull();

    view.rerender(panelFor('kirk'));
    expect((await screen.findByTestId('cap-draft-outcome')).textContent).toBe('Applied. The ship lists a new grant at read.');
  });

  it('6.4-17 "Restrict…" on one of two old file_reader records lists both, POSTs enabled false and applies as one restriction at none; the old shape says no change', async () => {
    const user = userEvent.setup();
    // The records an old Off and then an old On left: a restriction at read and a grant at read.
    const stacked: Caps = {
      ...kirkCaps(),
      tools: [
        tool('file_reader', 'File Reader', { granted: false, source: 'restriction', permission: 'read', grant_id: 'g6' }),
        tool('file_reader', 'File Reader', { permission: 'read', grant_id: 'g1' }),
      ],
    };
    // BF-1061 (#2155): the Off revokes both, and the fresh read lists one restriction at none, the tuple test_stored_stacked_tool_rows_collapse_on_the_next_off asserts.
    const collapsed: Caps = {
      ...kirkCaps(),
      tools: [tool('file_reader', 'File Reader', { granted: false, source: 'restriction', permission: 'none', grant_id: 'g-new' })],
    };
    const calls = ship({ kirk: [stacked, stacked, collapsed] });
    mount();
    await loaded();
    expect(document.querySelectorAll('[data-testid="cap-row-tool-file_reader"]')).toHaveLength(2);
    expect(textOf('cap-state-tool-file_reader')).toBe('Off');
    expect(textOf('cap-state-tool-file_reader-2')).toBe('On');
    expect(textOf('cap-toggle-tool-file_reader-2')).toBe('Restrict…');

    await user.click(screen.getByTestId('cap-toggle-tool-file_reader-2'));
    expect(draftTexts()).toEqual([
      'Kirk', 'File Reader (tool)', 'Restricted · read; Granted explicitly · read', 'A restriction at none', EXPLICIT_ONLY_TEXT, W1,
    ]);
    await user.click(applyButton());
    expect((await screen.findByTestId('cap-draft-outcome')).textContent).toBe('Applied. The ship lists a new restriction at none.');
    expect(posts(calls)).toHaveLength(1);
    expect(posts(calls)[0].body).toBe('{"kind":"tool","id":"file_reader","enabled":false,"reason":"Captain disabled capability"}');
    expect(screen.queryByTestId('cap-draft')).toBeNull();
    expect(document.querySelectorAll('[data-testid="cap-row-tool-file_reader"]')).toHaveLength(1);
    expect(textOf('cap-state-tool-file_reader')).toBe('Off');
    expect(screen.getByRole('region', { name: 'Capabilities editor' })).toHaveFocus();
    cleanup();

    // The old route's shape: both old records stay and the new restriction is at read, which the route no longer writes.
    const oldShape: Caps = {
      ...stacked,
      tools: [...stacked.tools, tool('file_reader', 'File Reader', { granted: false, source: 'restriction', permission: 'read', grant_id: 'g-old' })],
    };
    ship({ kirk: [stacked, stacked, oldShape] });
    mount();
    await loaded();
    await user.click(screen.getByTestId('cap-toggle-tool-file_reader-2'));
    await user.click(applyButton());
    expect((await screen.findByTestId('cap-draft-outcome')).textContent).toBe('Sent, but a fresh read shows no change.');
    expect(screen.queryByTestId('cap-draft')).toBeNull();
  });
});
