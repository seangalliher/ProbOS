/**
 * AD-1312 S4 (S4-D3, S4-D4, S4-D5, S4-D9), section 6.6: Tool Certifications' certify, restrict and revoke drafts. Each case mounts the
 * real view with `fetch` stubbed per exact URL with real `Response` objects, so the reads, the route, the method, the headers and the
 * body are what the ship would receive, in the order it would receive them. Presses and keys go through user-event; a held answer is a
 * promise the case settles inside `act`. The view reads no store, so cleanup, restoring the console, unstubbing `fetch` and clearing
 * localStorage restore everything a case touches. Every certify draft below opens after the selected member's tools read has
 * answered (a record row or tool-cert-empty renders); the revoke-then-certify leg of 6.6-5 waits for the second member's read.
 */
import { Profiler } from 'react';
import { describe, it, expect, afterEach, vi } from 'vitest';
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import ToolCertifications from '../ToolCertifications';
import { EXPLICIT_ONLY, GONE_TEXT, shipDoes, W10_CERT_RESTRICT, W11_REVOKE, type AccessDraft } from '../../crew/accessDraft';

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
});

type Reply = () => Response | Promise<Response>;
interface Call { url: string; method: string; headers: unknown; body: string | null }

const json = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status });

function held<T>(): { promise: Promise<T>; resolve: (value: T) => void } {
  let resolve: (value: T) => void = () => undefined;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

const CATALOG = [
  { tool_id: 'file_reader', name: 'File Reader', tool_type: 'deterministic_function', description: 'Read files.', domain: 'engineering', department: 'engineering', enabled: true },
  { tool_id: 'web_search', name: 'Web Search', tool_type: 'remote_api', description: 'Search the web.', domain: '*', department: 'science', enabled: true },
];
const ROSTER = [
  { agent_id: 'a1', callsign: 'Data', post: 'Operations', department: 'engineering' },
  { agent_id: 'a2', callsign: 'Worf', post: 'Security', department: 'tactical' },
];
const cert = (grantId: string, toolId: string, permission: string, isRestriction = false): object => ({
  grant_id: grantId, tool_id: toolId, permission, is_restriction: isRestriction, reason: 'Duty', issued_by: 'captain',
});
const tools = (agentId: string, ...certifications: object[]): object => ({ agent_id: agentId, certifications, count: certifications.length });

/**
 * The ship: the catalog and the roster answer at once; each crew member's tools answer their scripted replies in order (the last one
 * repeats); a POST or a DELETE answers `write`. An unscripted read answers 404.
 */
function ship(reads: Record<string, Array<object | Reply>>, write: Reply = () => json({ ok: true })): Call[] {
  const calls: Call[] = [];
  const served = new Map<string, number>();
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const call: Call = {
      url: String(input), method: init?.method ?? 'GET', headers: init?.headers, body: typeof init?.body === 'string' ? init.body : null,
    };
    calls.push(call);
    if (call.method !== 'GET') return write();
    if (call.url === '/api/tools') return json({ tools: CATALOG, count: CATALOG.length });
    if (call.url === '/api/crew/roster') return json({ crew: ROSTER, count: ROSTER.length });
    const queue = reads[call.url];
    if (queue === undefined) return json({ detail: 'not stubbed' }, 404);
    const at = served.get(call.url) ?? 0;
    served.set(call.url, at + 1);
    const answer = queue[Math.min(at, queue.length - 1)];
    return typeof answer === 'function' ? (answer as Reply)() : json(answer);
  }));
  return calls;
}

const toolsUrl = (agentId: string): string => `/api/crew/${agentId}/tools`;
const gets = (calls: Call[], agentId: string): Call[] => calls.filter((call) => call.method === 'GET' && call.url === toolsUrl(agentId));
const writes = (calls: Call[]): Call[] => calls.filter((call) => call.method !== 'GET');
const strip = (): HTMLElement => screen.getByTestId('tool-cert-draft');
const applyButton = (): HTMLElement => screen.getByTestId('tool-cert-draft-confirm');
const discardButton = (): HTMLElement => screen.getByTestId('tool-cert-draft-cancel');
const draftTexts = (): Array<string | null> => Array.from(strip().querySelectorAll('dd'), (node) => node.textContent);
const region = (): HTMLElement => screen.getByRole('region', { name: 'Tool qualifications' });
const choose = (user: ReturnType<typeof userEvent.setup>, agentId: string): Promise<void> => (
  user.selectOptions(screen.getByTestId('tool-agent-select'), agentId)
);
/** One macrotask: every microtask chain a held answer set going (parse, setter, next call) has run to its end when this resolves. */
const turn = (): Promise<void> => new Promise((resolve) => { setTimeout(resolve, 0); });

/** Mounts the view, waits for the catalog and roster, and selects Data (a1). */
async function mountWith(user: ReturnType<typeof userEvent.setup>, agentId = 'a1'): Promise<void> {
  render(<ToolCertifications />);
  await screen.findByText('File Reader');
  await screen.findByRole('option', { name: /Data/ });
  await choose(user, agentId);
}

/** What shipDoes says for a certify draft: W9 names the permission it raises to. */
const certifyDoes = (permission: string, isRestriction: boolean): string => shipDoes({
  agentId: 'a1', callsign: 'Data', itemId: 'file_reader', itemName: 'File Reader', rowKey: 'certify', from: '', fromText: '',
  sourceText: EXPLICIT_ONLY, kind: 'certify', permission, isRestriction, reason: '',
} satisfies AccessDraft);

describe('Tool Certifications drafts (AD-1312 S4, 6.6)', () => {
  it('6.6-1 certifying file_reader at write opens tool-cert-draft with W9 and the tool\'s records; Apply reads, POSTs today\'s body and reads again; the form resets and focus is on tool-grant-submit', async () => {
    const user = userEvent.setup();
    const calls = ship({ [toolsUrl('a1')]: [tools('a1', cert('grant-1', 'file_reader', 'read')), tools('a1', cert('grant-1', 'file_reader', 'read')), tools('a1', cert('grant-1', 'file_reader', 'read'), cert('grant-2', 'file_reader', 'write'))] });
    await mountWith(user);
    await screen.findByTestId('tool-cert-grant-1');
    await user.selectOptions(screen.getByTestId('tool-grant-tool'), 'file_reader');
    await user.selectOptions(screen.getByTestId('tool-grant-permission'), 'write');
    // Premise: before the press there is no strip and the form holds the values just chosen.
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    expect((screen.getByTestId('tool-grant-tool') as HTMLSelectElement).value).toBe('file_reader');
    const opener = screen.getByTestId('tool-grant-submit');
    expect(opener.textContent).toBe('Certify');

    await user.click(opener);
    expect(writes(calls)).toHaveLength(0);
    expect(gets(calls, 'a1')).toHaveLength(1);
    expect(opener.getAttribute('aria-expanded')).toBe('true');
    expect(Array.from(strip().querySelectorAll('dt'), (node) => node.textContent))
      .toEqual(['Crew member', 'Item', 'Now', 'Change', 'Source', 'What the ship does']);
    expect(draftTexts()).toEqual(['Data', 'File Reader (tool certification)', 'read', 'A grant at write', 'Explicit records only; the effective permission is not reported', certifyDoes('write', false)]);
    expect(certifyDoes('write', false)).toContain('write');
    expect(screen.getByTestId('tool-grant-form').nextElementSibling).toBe(strip().parentElement);

    const before = calls.length;
    await user.click(applyButton());
    await screen.findByTestId('tool-cert-draft-outcome');
    const sent = calls.slice(before);
    expect(sent.map((call) => `${call.method} ${call.url}`)).toEqual([`GET ${toolsUrl('a1')}`, `POST ${toolsUrl('a1')}`, `GET ${toolsUrl('a1')}`]);
    expect(Object.fromEntries(new Headers(sent[1].headers as HeadersInit))).toEqual({ 'content-type': 'application/json' });
    expect(sent[1].body).toBe('{"tool_id":"file_reader","permission":"write","reason":"","is_restriction":false}');
    expect(screen.getByTestId('tool-cert-grant-2')).toBeInTheDocument();
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    expect((screen.getByTestId('tool-grant-tool') as HTMLSelectElement).value).toBe('');
    expect((screen.getByTestId('tool-grant-permission') as HTMLSelectElement).value).toBe('read');
    expect(document.activeElement).toBe(screen.getByTestId('tool-grant-submit'));
  });

  it('6.6-2 Restrict mode gives W10, and the POST body names permission none and is_restriction true', async () => {
    const user = userEvent.setup();
    const calls = ship({ [toolsUrl('a1')]: [tools('a1')] });
    await mountWith(user);
    await screen.findByTestId('tool-cert-empty');
    await user.selectOptions(screen.getByTestId('tool-grant-tool'), 'file_reader');
    await user.click(screen.getByTestId('tool-mode-restrict'));

    await user.click(screen.getByTestId('tool-grant-submit'));
    expect(draftTexts()).toEqual(['Data', 'File Reader (tool certification)', 'No records on file', 'A restriction at none', 'Explicit records only; the effective permission is not reported', W10_CERT_RESTRICT]);
    // Premise: the Grant-mode sentence for the same tool is a different one, so W10 is what Restrict mode changed.
    expect(certifyDoes('write', false)).not.toBe(W10_CERT_RESTRICT);

    await user.click(applyButton());
    await waitFor(() => expect(writes(calls)).toHaveLength(1));
    expect(writes(calls)[0].method).toBe('POST');
    expect(writes(calls)[0].body).toBe('{"tool_id":"file_reader","permission":"none","reason":"","is_restriction":true}');
    await screen.findByTestId('tool-cert-draft-outcome');
  });

  it('6.6-3 Revoke opens a revoke draft with W11 and no tool-revoke-confirm-*; Apply reads, DELETEs and reads again; the row is gone and focus goes to the Tool qualifications region, never the removed opener', async () => {
    const user = userEvent.setup();
    const calls = ship({ [toolsUrl('a1')]: [tools('a1', cert('grant-1', 'file_reader', 'write')), tools('a1', cert('grant-1', 'file_reader', 'write')), tools('a1')] });
    await mountWith(user);
    const opener = await screen.findByTestId('tool-revoke-grant-1');
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();

    await user.click(opener);
    expect(draftTexts()).toEqual(['Data', 'file_reader (tool certification)', 'write', 'Revoked', 'Explicit records only; the effective permission is not reported', W11_REVOKE]);
    expect(screen.getByTestId('tool-cert-grant-1').nextElementSibling).toBe(strip().parentElement);
    expect(document.querySelectorAll('[data-testid^="tool-revoke-confirm-"]')).toHaveLength(0);
    expect(writes(calls)).toHaveLength(0);

    const seen: EventTarget[] = [];
    const listen = (event: Event): void => { seen.push(event.target as EventTarget); };
    document.addEventListener('focusin', listen);
    try {
      const before = calls.length;
      await user.click(applyButton());
      await waitFor(() => expect(screen.queryByTestId('tool-cert-grant-1')).toBeNull());
      const sent = calls.slice(before);
      expect(sent.map((call) => `${call.method} ${call.url}`)).toEqual([`GET ${toolsUrl('a1')}`, 'DELETE /api/crew/a1/tools/grant-1', `GET ${toolsUrl('a1')}`]);
    } finally {
      document.removeEventListener('focusin', listen);
    }
    expect(screen.getByTestId('tool-cert-empty')).toBeInTheDocument();
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    expect(seen).not.toContain(opener);
    expect(seen[seen.length - 1]).toBe(region());
    expect(document.activeElement).toBe(region());
    expect(screen.getByTestId('tool-cert-draft-outcome').textContent).toBe('Applied. The ship now reports: No records on file.');
  });

  it('6.6-4 a revoke whose grant is absent from the fresh read says T2 and sends no DELETE; the strip renders below the records list with Discard focused, and Discard focuses the region', async () => {
    const user = userEvent.setup();
    const calls = ship({ [toolsUrl('a1')]: [tools('a1', cert('grant-1', 'file_reader', 'write')), tools('a1')] });
    await mountWith(user);
    await user.click(await screen.findByTestId('tool-revoke-grant-1'));
    // Premise: the strip starts under its row, and its row exists.
    expect(screen.getByTestId('tool-cert-grant-1').nextElementSibling).toBe(strip().parentElement);

    await user.click(applyButton());
    await waitFor(() => expect(screen.getByTestId('tool-cert-draft-gone')).toBeInTheDocument());
    expect(writes(calls)).toHaveLength(0);
    expect(screen.getByTestId('tool-cert-draft-gone').textContent).toBe(GONE_TEXT);
    expect(screen.queryByTestId('tool-revoke-grant-1')).toBeNull();
    expect(region().contains(strip())).toBe(true);
    expect(screen.getByTestId('tool-cert-empty').compareDocumentPosition(strip()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(document.activeElement).toBe(discardButton());

    await user.click(discardButton());
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    expect(document.activeElement).toBe(region());
  });

  it('6.6-5 changing the crew member removes the draft during render; a 400 is shown as T4; late results land nowhere: the Reason typed meanwhile is kept, no focus is taken from the other member\'s Apply, and no DELETE is sent', async () => {
    const user = userEvent.setup();

    // (a) Choosing another crew member removes the draft during render.
    ship({ [toolsUrl('a1')]: [tools('a1', cert('grant-1', 'file_reader', 'write'))], [toolsUrl('a2')]: [tools('a2')] });
    const log: boolean[] = [];
    const view = render(
      <Profiler id="tool-certifications" onRender={() => { log.push(document.querySelector('[data-testid="tool-cert-draft"]') !== null); }}>
        <ToolCertifications />
      </Profiler>,
    );
    await screen.findByText('File Reader');
    await screen.findByRole('option', { name: /Data/ });
    await choose(user, 'a1');
    await user.click(await screen.findByTestId('tool-revoke-grant-1'));
    expect(log[log.length - 1]).toBe(true);
    const committed = log.length;
    await choose(user, 'a2');
    expect(log.length).toBeGreaterThan(committed);
    expect(log.slice(committed).every((present) => !present)).toBe(true);
    await screen.findByTestId('tool-cert-empty');
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    view.unmount();

    // (b) A 400 with a detail is shown by the strip as T4's first form.
    const refused = ship({ [toolsUrl('a1')]: [tools('a1', cert('grant-1', 'file_reader', 'write'))] }, () => json({ detail: 'Invalid permission' }, 400));
    await mountWith(user);
    await screen.findByTestId('tool-cert-grant-1');
    await user.selectOptions(screen.getByTestId('tool-grant-tool'), 'web_search');
    await user.click(screen.getByTestId('tool-grant-submit'));
    await user.click(applyButton());
    await waitFor(() => expect(within(strip()).getByRole('status').textContent).toBe('Refused: Invalid permission. Nothing changed.'));
    expect(gets(refused, 'a1')).toHaveLength(2);
    expect(applyButton().getAttribute('aria-busy')).toBeNull();
    cleanup();

    // (c) A certify draft's re-read is held; another member is chosen and the Reason typed there; the release keeps it.
    const reread = held<Response>();
    const lateCalls = ship({
      [toolsUrl('a1')]: [tools('a1', cert('grant-1', 'file_reader', 'read')), tools('a1', cert('grant-1', 'file_reader', 'read')), () => reread.promise],
      [toolsUrl('a2')]: [tools('a2')],
    });
    await mountWith(user);
    await screen.findByTestId('tool-cert-grant-1');
    await user.selectOptions(screen.getByTestId('tool-grant-tool'), 'web_search');
    await user.click(screen.getByTestId('tool-grant-submit'));
    await user.click(applyButton());
    await waitFor(() => expect(gets(lateCalls, 'a1')).toHaveLength(3));
    await choose(user, 'a2');
    await screen.findByTestId('tool-cert-empty');
    await user.type(screen.getByTestId('tool-grant-reason'), 'audit');
    // Premise: the Reason field holds what was typed before the held re-read is released.
    expect((screen.getByTestId('tool-grant-reason') as HTMLInputElement).value).toBe('audit');

    await act(async () => { reread.resolve(json(tools('a1', cert('grant-1', 'file_reader', 'read'), cert('grant-9', 'web_search', 'read')))); await turn(); });
    expect((screen.getByTestId('tool-grant-reason') as HTMLInputElement).value).toBe('audit');
    expect(screen.getByTestId('tool-cert-empty')).toBeInTheDocument();
    cleanup();

    // (d) A revoke draft's fresh read is held; another member is chosen and a certify draft opened there with focus on its Apply; the release (without grant-1) takes no focus and sends nothing.
    const fresh = held<Response>();
    const focusCalls = ship({
      [toolsUrl('a1')]: [tools('a1', cert('grant-1', 'file_reader', 'write')), () => fresh.promise],
      [toolsUrl('a2')]: [tools('a2')],
    });
    await mountWith(user);
    await user.click(await screen.findByTestId('tool-revoke-grant-1'));
    await user.click(applyButton());
    await waitFor(() => expect(gets(focusCalls, 'a1')).toHaveLength(2));
    await choose(user, 'a2');
    // Premise: the second member's read has answered before its certify draft opens.
    await screen.findByTestId('tool-cert-empty');
    await user.selectOptions(screen.getByTestId('tool-grant-tool'), 'file_reader');
    await user.click(screen.getByTestId('tool-grant-submit'));
    act(() => { applyButton().focus(); });
    expect(draftTexts()[0]).toBe('Worf');
    expect(document.activeElement).toBe(applyButton());

    await act(async () => { fresh.resolve(json(tools('a1'))); await turn(); });
    expect(document.activeElement).toBe(applyButton());
    expect(writes(focusCalls)).toHaveLength(0);
    cleanup();

    // (e) Review round 2: the release still lists grant-1 unchanged (its fingerprint matches the draft's): the identity check, not the fingerprint, stops the DELETE.
    const same = held<Response>();
    const sameCalls = ship({
      [toolsUrl('a1')]: [tools('a1', cert('grant-1', 'file_reader', 'write')), () => same.promise],
      [toolsUrl('a2')]: [tools('a2')],
    });
    await mountWith(user);
    await user.click(await screen.findByTestId('tool-revoke-grant-1'));
    await user.click(applyButton());
    await waitFor(() => expect(gets(sameCalls, 'a1')).toHaveLength(2));
    await choose(user, 'a2');
    await screen.findByTestId('tool-cert-empty');

    await act(async () => { same.resolve(json(tools('a1', cert('grant-1', 'file_reader', 'write')))); await turn(); });
    expect(writes(sameCalls)).toHaveLength(0);
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
  });

  it('6.6-6 no previous member\'s rows, opener or draft render while another member\'s read is pending, and a certify submit then says D6; a late first read lands below the list without taking focus from the Reason field', async () => {
    const user = userEvent.setup();

    // Leg 1: a1's rows render; a2's read is held.
    const second = held<Response>();
    const calls = ship({
      [toolsUrl('a1')]: [tools('a1', cert('grant-1', 'file_reader', 'write'))],
      [toolsUrl('a2')]: [() => second.promise],
    });
    await mountWith(user);
    // Premise: a1's row and opener render once its read answered.
    await screen.findByTestId('tool-revoke-grant-1');
    expect(screen.getByTestId('tool-cert-grant-1')).toBeInTheDocument();

    await choose(user, 'a2');
    await waitFor(() => expect(gets(calls, 'a2')).toHaveLength(1));
    expect(screen.queryByTestId('tool-cert-grant-1')).toBeNull();
    expect(screen.queryByTestId('tool-revoke-grant-1')).toBeNull();
    expect(screen.queryByTestId('tool-cert-empty')).toBeNull();

    // Review round 3: a valid form submitted while the list is unknown is refused with the D6 sentence, opens no draft and sends nothing.
    await user.selectOptions(screen.getByTestId('tool-grant-tool'), 'file_reader');
    await user.selectOptions(screen.getByTestId('tool-grant-permission'), 'write');
    const before = calls.length;
    await user.click(screen.getByTestId('tool-grant-submit'));
    expect(screen.getByTestId('tool-grant-error').textContent).toBe('Tool qualifications were still loading. Try again.');
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    expect(calls).toHaveLength(before);

    await act(async () => { second.resolve(json(tools('a2', cert('grant-2', 'web_search', 'read')))); await turn(); });
    expect(await screen.findByTestId('tool-cert-grant-2')).toBeInTheDocument();
    expect(screen.queryByTestId('tool-cert-grant-1')).toBeNull();
    cleanup();

    // Leg 2: a1's first read is held, a2 answers at once, and a1's second read is held. The second lists grant-1; the first lacks it.
    const first = held<Response>();
    const secondRead = held<Response>();
    const legCalls = ship({
      [toolsUrl('a1')]: [() => first.promise, () => secondRead.promise],
      [toolsUrl('a2')]: [tools('a2')],
    });
    await mountWith(user);
    await waitFor(() => expect(gets(legCalls, 'a1')).toHaveLength(1));
    await choose(user, 'a2');
    await screen.findByTestId('tool-cert-empty');
    await choose(user, 'a1');
    await waitFor(() => expect(gets(legCalls, 'a1')).toHaveLength(2));

    await act(async () => { secondRead.resolve(json(tools('a1', cert('grant-1', 'file_reader', 'write')))); await turn(); });
    await user.click(await screen.findByTestId('tool-revoke-grant-1'));
    // Premise: the draft opened under its row, with Discard focused.
    expect(document.activeElement).toBe(discardButton());
    const reason = screen.getByTestId('tool-grant-reason');
    await user.click(reason);
    expect(document.activeElement).toBe(reason);

    await act(async () => { first.resolve(json(tools('a1'))); await turn(); });
    expect(screen.queryByTestId('tool-revoke-grant-1')).toBeNull();
    expect(region().contains(strip())).toBe(true);
    expect(screen.getByTestId('tool-cert-empty').compareDocumentPosition(strip()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(document.activeElement).toBe(reason);
    expect(writes(legCalls)).toHaveLength(0);

    await user.click(discardButton());
    expect(screen.queryByTestId('tool-cert-draft')).toBeNull();
    expect(document.activeElement).toBe(region());
  });
});
