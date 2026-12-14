/** AD-982b: vision-capability toggle in the personnel ServiceRecord.
 *
 * The Captain can grant/revoke an agent's PERMANENT ambient vision from the
 * personnel record. The row seeds from the record's vision_capable (shown in sr-vision-state); AD-1312 S4 (S4-D5): the opener
 * (sr-vision-toggle) opens a draft, and Apply reads the record again, POSTs to /api/agent/{id}/vision-capability/set and reads
 * again, so the state is never changed optimistically.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react';
import ServiceRecord from './ServiceRecord';

const ORDERS = { agent_id: 'yeo-1', agent_type: 'yeoman', tiers: [] };
const TOOLS = { agent_id: 'yeo-1', certifications: [], count: 0 };

const SUMMARY = {
  agent_id: 'yeo-1', agent_type: 'yeoman', callsign: 'Yeo',
  post: 'Yeoman', department: 'ops', rank: 'ensign',
};

function stubFetch(map: Record<string, any>, onSet?: (body: any) => void) {
  // AD-1312 S4 (P4, S4-D5): the write is read with readAnswer (it reads status), and a record read after the POST answers the new value.
  let written: boolean | null = null;
  global.fetch = vi.fn((url: string, opts?: any) => {
    if (String(url).includes('/vision-capability/set')) {
      if (opts?.body) {
        const body = JSON.parse(opts.body);
        written = body.enabled;
        if (onSet) onSet(body);
      }
      return Promise.resolve({ ok: true, status: 200, json: async () => ({ vision_capable: true }) }) as any;
    }
    for (const key of Object.keys(map)) {
      if (String(url).includes(key)) {
        const answer = key === '/record' && written !== null ? { ...map[key], vision_capable: written } : map[key];
        return Promise.resolve({ ok: true, json: async () => answer }) as any;
      }
    }
    return Promise.resolve({ ok: false, status: 404, json: async () => ({}) }) as any;
  }) as any;
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('ServiceRecord — AD-982b vision toggle', () => {
  it('renders "Off" when the record reports vision_capable false', async () => {
    stubFetch({ '/record': { agent_id: 'yeo-1', vision_capable: false }, '/standing-orders': ORDERS, '/tools': TOOLS });
    render(<ServiceRecord agentId="yeo-1" summary={SUMMARY} />);
    // S4 (P4, S4-D5): the value is its own span; sr-vision-toggle is the opener that drafts the change.
    const btn = await screen.findByTestId('sr-vision-state');
    expect(btn.textContent).toBe('Off');
  });

  it('renders "Granted" when the record reports vision_capable true', async () => {
    stubFetch({ '/record': { agent_id: 'yeo-1', vision_capable: true }, '/standing-orders': ORDERS, '/tools': TOOLS });
    render(<ServiceRecord agentId="yeo-1" summary={SUMMARY} />);
    const btn = await screen.findByTestId('sr-vision-state');
    expect(btn.textContent).toBe('Granted');
  });

  it('clicking Off opens a draft; Apply POSTs enabled:true and the state reads Granted from the re-read', async () => {
    const sets: any[] = [];
    stubFetch(
      { '/record': { agent_id: 'yeo-1', vision_capable: false }, '/standing-orders': ORDERS, '/tools': TOOLS },
      (body) => sets.push(body),
    );
    render(<ServiceRecord agentId="yeo-1" summary={SUMMARY} />);
    const btn = await screen.findByTestId('sr-vision-toggle');
    fireEvent.click(btn);
    // S4 (P4, S4-D5): a press drafts the change and writes nothing; Apply writes once.
    expect(sets.length).toBe(0);
    fireEvent.click(screen.getByTestId('sr-vision-draft-confirm'));
    await waitFor(() => expect(sets.length).toBe(1));
    expect(sets[0].enabled).toBe(true);
    await waitFor(() => expect(screen.getByTestId('sr-vision-state').textContent).toBe('Granted'));
  });

  it('clicking Granted opens a draft; Apply POSTs enabled:false (revoke)', async () => {
    const sets: any[] = [];
    stubFetch(
      { '/record': { agent_id: 'yeo-1', vision_capable: true }, '/standing-orders': ORDERS, '/tools': TOOLS },
      (body) => sets.push(body),
    );
    render(<ServiceRecord agentId="yeo-1" summary={SUMMARY} />);
    const btn = await screen.findByTestId('sr-vision-toggle');
    fireEvent.click(btn);
    // S4 (P4, S4-D5): the write is Apply's, after the draft.
    fireEvent.click(screen.getByTestId('sr-vision-draft-confirm'));
    await waitFor(() => expect(sets.length).toBe(1));
    expect(sets[0].enabled).toBe(false);
  });

  it('falls back to the roster summary when the record omits vision_capable', async () => {
    stubFetch({ '/record': { agent_id: 'yeo-1' }, '/standing-orders': ORDERS, '/tools': TOOLS });
    render(
      <ServiceRecord agentId="yeo-1" summary={{ ...SUMMARY, vision_capable: true }} />,
    );
    const btn = await screen.findByTestId('sr-vision-state');
    expect(btn.textContent).toBe('Granted');
  });

  it('a failed POST leaves the state as the ship reports it: there is no optimistic flip to revert', async () => {
    // record says false; set endpoint returns !ok -> the state stays Off, and the strip says what the re-read showed.
    global.fetch = vi.fn((url: string) => {
      if (String(url).includes('/vision-capability/set')) {
        return Promise.resolve({ ok: false, status: 500, json: async () => ({}) }) as any;
      }
      if (String(url).includes('/record')) {
        return Promise.resolve({ ok: true, json: async () => ({ agent_id: 'yeo-1', vision_capable: false }) }) as any;
      }
      return Promise.resolve({ ok: true, json: async () => ({ tiers: [], certifications: [] }) }) as any;
    }) as any;
    render(<ServiceRecord agentId="yeo-1" summary={SUMMARY} />);
    const btn = await screen.findByTestId('sr-vision-toggle');
    fireEvent.click(btn);
    // S4 (P4, S4-D5): Apply after the draft; the 500 is answered, then the re-read, and the state was never flipped.
    fireEvent.click(screen.getByTestId('sr-vision-draft-confirm'));
    await screen.findByText('The ship answered HTTP 500, and a fresh read shows no change.');
    expect(screen.getByTestId('sr-vision-state').textContent).toBe('Off');
  });
});
