/* The BILLS dashboard: its store actions (AD-618d), and what it says after SET CONDITION (BF-1211, #2034 F504).
 *
 * The only double is `fetch`. The first two cases assign their own and do not put it back; the third sends nothing. In the
 * BF-1211 describe, one stub answers the dashboard's three requests and throws for any other; each case compares all its
 * requests. */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import BillDashboard from '../components/BillDashboard';
import type { BillDefinitionView, BillInstanceView } from '../store/types';
import { useStore } from '../store/useStore';

describe('BillDashboard store (AD-618d)', () => {
  beforeEach(() => {
    useStore.setState({
      billDefinitions: [],
      billInstances: [],
      billSelectedInstanceId: null,
    });
  });

  it('fetchBillDefinitions populates state', async () => {
    const mockDef = {
      bill_id: 'general_quarters',
      title: 'General Quarters',
      description: 'test',
      version: 1,
      activation: { trigger: 'manual', authority: 'captain' },
      roles: [],
      steps: [],
      step_count: 0,
      role_count: 0,
    };
    globalThis.fetch = async () => ({
      ok: true,
      json: async () => ({ definitions: [mockDef] }),
    }) as Response;

    await useStore.getState().fetchBillDefinitions();
    expect(useStore.getState().billDefinitions).toHaveLength(1);
    expect(useStore.getState().billDefinitions[0].bill_id).toBe('general_quarters');
  });

  it('fetchBillInstances populates state', async () => {
    const mockInst = {
      id: 'inst001',
      bill_id: 'general_quarters',
      bill_title: 'General Quarters',
      bill_version: 1,
      status: 'active',
      activated_by: 'captain',
      activated_at: 1000,
      completed_at: null,
      activation_data: {},
      role_assignments: {},
      step_states: {},
    };
    globalThis.fetch = async () => ({
      ok: true,
      json: async () => ({ instances: [mockInst] }),
    }) as Response;

    await useStore.getState().fetchBillInstances();
    expect(useStore.getState().billInstances).toHaveLength(1);
    expect(useStore.getState().billInstances[0].id).toBe('inst001');
  });

  it('selectBillInstance toggles selection', () => {
    useStore.getState().selectBillInstance('inst001');
    expect(useStore.getState().billSelectedInstanceId).toBe('inst001');

    useStore.getState().selectBillInstance(null);
    expect(useStore.getState().billSelectedInstanceId).toBeNull();
  });
});

describe('BILLS says what became of SET CONDITION (BF-1211)', () => {
  const READ_BILLS = 'GET /api/bills/definitions';
  const READ_LIST = 'GET /api/bills/instances';
  const ACTIVATE = 'POST /api/bills/activate';
  const MOUNT = [READ_BILLS, READ_LIST];

  type Reply = () => Response | Promise<Response>;
  const json = (body: unknown, status = 200): Response =>
    new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

  /** One bill in the shape of `_serialize_definition` (`src/probos/routers/bills.py:212-259`). */
  const bill = (bill_id: string, title: string, description: string, role_id: string, department: string): BillDefinitionView => ({
    bill_id, title, description, version: 1,
    activation: { trigger: 'manual', authority: 'captain' },
    roles: [{ role_id, department, count: '1', qualifications: [] }],
    steps: [{ step_id: 'report', name: 'Report', role: role_id, action: 'cognitive_skill', gateway_type: 'none', timeout: 300 }],
    step_count: 1, role_count: 1,
  });
  /** One activation of it in the shape of `BillInstance.to_dict` (`src/probos/sop/instance.py:87-119`). */
  const activated = (id: string, of: BillDefinitionView): BillInstanceView => ({
    id, bill_id: of.bill_id, bill_title: of.title, bill_version: of.version,
    status: 'active', activated_by: 'captain', activated_at: 1798761600, completed_at: null,
    role_assignments: {
      [of.roles[0].role_id]: { agent_id: 'agent-1', agent_type: 'officer', callsign: 'Bones', department: of.roles[0].department },
    },
    step_states: {
      report: {
        status: 'pending', assigned_agent_id: null, assigned_agent_callsign: null, started_at: null, completed_at: null, error: null,
      },
    },
    activation_data: {},
  });

  const QUARTERS = bill('general_quarters', 'General Quarters', 'All-hands battle stations.', 'medical_chief', 'medical');
  const RESEARCH = bill('research_consultation', 'Research Consultation', 'A structured investigation.', 'data_analyst', 'science');
  const EARLIER = activated('0e0e0e0e0e0e', RESEARCH);
  const NEW = activated('0a1b2c3d4e5f', QUARTERS);
  const NO_ROLE = "Cannot assign roles: medical_chief. Bill 'general_quarters' requires all roles filled.";
  const TOO_MANY = 'Max concurrent bill instances (10) reached';

  let requests: string[];
  let sent: Array<{ body: unknown; type: string | null }>;
  /** What the vessel lists, and how it answers the list read and the activation. */
  let listed: BillInstanceView[];
  let list: Reply;
  let answer: Reply;

  beforeEach(() => {
    requests = [];
    sent = [];
    listed = [EARLIER];
    list = () => json({ instances: listed, count: listed.length });
    answer = () => { throw new Error('This case plans no activation'); };
    useStore.setState({ billDefinitions: [], billInstances: [], billSelectedInstanceId: null });
    vi.stubGlobal('fetch', async (input: string, init: RequestInit = {}): Promise<Response> => {
      const key = `${init.method ?? 'GET'} ${input}`;
      requests.push(key);
      if (key === READ_BILLS) return json({ definitions: [QUARTERS, RESEARCH], count: 2 });
      if (key === READ_LIST) return list();
      if (key === ACTIVATE) {
        sent.push({ body: JSON.parse(String(init.body)), type: new Headers(init.headers).get('Content-Type') });
        return answer();
      }
      throw new Error(`Not expected: ${key}`);
    });
  });
  afterEach(() => { vi.unstubAllGlobals(); });

  const card = (of: BillDefinitionView): HTMLElement => screen.getByText(of.description).parentElement as HTMLElement;
  const button = (of: BillDefinitionView): HTMLElement => within(card(of)).getByRole('button', { name: 'SET CONDITION' });
  const held = (of: BillDefinitionView): boolean => button(of).getAttribute('aria-disabled') === 'true';
  const selected = (): string | null => useStore.getState().billSelectedInstanceId;
  /** The open detail of an instance: its id and its status. */
  const detail = (of: BillInstanceView): string => `${of.id} · active`;

  /** Lets the page finish what an answer starts: the body, the list read and the selection. It waits for no state. */
  async function drain(): Promise<void> {
    await act(async () => {
      for (let turn = 0; turn < 10; turn += 1) await new Promise((resolve) => { setTimeout(resolve, 0); });
    });
  }

  /** Holds a reply until `release`, which also drains, so that no work outlives the case. */
  function hold(reply: Reply): { reply: Reply; release: () => Promise<void> } {
    let give: () => void = () => {};
    const gate = new Promise<void>((resolve) => { give = resolve; });
    return { reply: () => gate.then(reply), release: async () => { give(); await drain(); } };
  }

  /** One reply whose headers come at once and whose body ends at `release`, which also drains. */
  function holdBody(body: unknown, status: number): { reply: Reply; release: () => Promise<void> } {
    let end: () => void = () => {};
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        end = () => {
          controller.enqueue(new TextEncoder().encode(JSON.stringify(body)));
          controller.close();
        };
      },
    });
    return {
      reply: () => new Response(stream, { status, headers: { 'Content-Type': 'application/json' } }),
      release: async () => { end(); await drain(); },
    };
  }

  async function open(): Promise<void> {
    render(<BillDashboard />);
    await screen.findByText('BILL CATALOG (2)');
    await screen.findByText('INSTANCES (1)');
    expect(requests, 'premise: the two reads of the mount').toEqual(MOUNT);
    expect(selected(), 'premise: nothing is selected').toBeNull();
    expect(screen.queryByRole('alert'), 'premise: no note').toBeNull();
    expect(held(QUARTERS) || held(RESEARCH), 'premise: both buttons are free').toBe(false);
  }

  it("B-1 a refusal shows the vessel's reason under its own bill, selects nothing and frees the button", async () => {
    await open();
    answer = () => json({ error: NO_ROLE }, 400);
    fireEvent.click(button(QUARTERS));

    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toBe(`The vessel did not activate this bill: ${NO_ROLE}`);
    expect(card(QUARTERS).contains(alert)).toBe(true);
    expect(held(QUARTERS)).toBe(false);
    expect(selected()).toBeNull();
    expect(requests).toEqual([...MOUNT, ACTIVATE]);
  });

  // The vessel sends neither the empty reason nor an OK answer without an instance: those rows guard the page.
  it.each<[string, Reply, string, boolean]>([
    ['no answer', () => Promise.reject(new TypeError('Failed to fetch')),
      'SET CONDITION got no answer from the vessel. The bill may still have been activated.', false],
    ['500', () => json({ error: 'Activation failed' }, 500),
      'The vessel did not confirm SET CONDITION (500). The bill may still have been activated.', false],
    ['500 as text', () => new Response('Internal Server Error', { status: 500 }),
      'The vessel did not confirm SET CONDITION (500). The bill may still have been activated.', false],
    ['empty reason', () => json({ error: '' }, 400),
      'The vessel did not confirm SET CONDITION (400). The bill may still have been activated.', false],
    ['OK null', () => json(null),
      "The vessel's answer to SET CONDITION could not be read. The bill may still have been activated.", true],
    ['OK not JSON', () => new Response('<html></html>'),
      "The vessel's answer to SET CONDITION could not be read. The bill may still have been activated.", true],
    ['OK no id', () => json({}),
      "The vessel's answer to SET CONDITION could not be read. The bill may still have been activated.", true],
  ])('B-2 %s: the note says that the bill may still have been activated', async (_label, reply, text, listRead) => {
    await open();
    listed = [EARLIER, NEW];
    answer = reply;
    fireEvent.click(button(QUARTERS));

    expect((await screen.findByRole('alert')).textContent).toBe(text);
    await screen.findByText(listRead ? 'INSTANCES (2)' : 'INSTANCES (1)');
    expect(held(QUARTERS)).toBe(false);
    expect(selected()).toBeNull();
    expect(requests).toEqual(listRead ? [...MOUNT, ACTIVATE, READ_LIST] : [...MOUNT, ACTIVATE]);
  });

  it("B-3 while the request runs, that bill's button is held, keeps the focus and sends nothing more", async () => {
    await open();
    listed = [EARLIER, NEW];
    const waiting = hold(() => json(NEW));
    answer = waiting.reply;
    try {
      button(QUARTERS).focus();
      fireEvent.click(button(QUARTERS));
      expect(requests, 'premise: the request runs').toEqual([...MOUNT, ACTIVATE]);

      expect(held(QUARTERS)).toBe(true);
      expect(button(QUARTERS).getAttribute('aria-busy')).toBe('true');
      expect(button(QUARTERS).style.opacity).toBe('0.5');
      expect(button(QUARTERS).hasAttribute('disabled')).toBe(false);
      expect(document.activeElement).toBe(button(QUARTERS));
      expect(held(RESEARCH), 'the other bill is free').toBe(false);

      fireEvent.click(button(QUARTERS));
      expect(requests, 'the second press sent nothing').toEqual([...MOUNT, ACTIVATE]);
    } finally {
      await waiting.release();
    }
    await screen.findByText(detail(NEW));
    await waitFor(() => expect(held(QUARTERS)).toBe(false));
    expect(screen.queryByRole('alert')).toBeNull();
    expect(requests).toEqual([...MOUNT, ACTIVATE, READ_LIST]);
  });

  it('B-4 a list read that hangs holds back neither the selection nor the button', async () => {
    await open();
    listed = [EARLIER, NEW];
    const waiting = hold(list);
    list = waiting.reply;
    answer = () => json(NEW);
    try {
      fireEvent.click(button(QUARTERS));
      await waitFor(() => expect(selected()).toBe(NEW.id));
      await waitFor(() => expect(held(QUARTERS)).toBe(false));
      expect(screen.getByText('INSTANCES (1)'), 'premise: the list has not answered').toBeTruthy();
      expect(requests).toEqual([...MOUNT, ACTIVATE, READ_LIST]);
    } finally {
      await waiting.release();
    }
    await screen.findByText(detail(NEW));
  });

  it('B-5 an accepted activation shows its instance, and sends what it sent before', async () => {
    await open();
    listed = [EARLIER, NEW];
    answer = () => json(NEW);
    fireEvent.click(button(QUARTERS));

    await screen.findByText(detail(NEW));
    expect(screen.getByText('INSTANCES (2)')).toBeTruthy();
    expect(screen.queryByRole('alert')).toBeNull();
    expect(sent).toEqual([{ body: { bill_id: 'general_quarters', context: {} }, type: 'application/json' }]);
    expect(requests).toEqual([...MOUNT, ACTIVATE, READ_LIST]);
  });

  it('B-6 a note stays when another bill is activated, and goes with the next press on its own bill', async () => {
    await open();
    answer = () => json({ error: TOO_MANY }, 400);
    fireEvent.click(button(QUARTERS));
    await screen.findByRole('alert');

    const other = activated('0b0b0b0b0b0b', RESEARCH);
    listed = [EARLIER, other];
    answer = () => json(other);
    fireEvent.click(button(RESEARCH));
    await screen.findByText(detail(other));
    expect(within(card(QUARTERS)).getByRole('alert').textContent).toBe(`The vessel did not activate this bill: ${TOO_MANY}`);

    const waiting = hold(() => json({ error: TOO_MANY }, 400));
    answer = waiting.reply;
    try {
      fireEvent.click(button(QUARTERS));
      expect(requests, 'premise: the request runs').toEqual([...MOUNT, ACTIVATE, ACTIVATE, READ_LIST, ACTIVATE]);
      expect(screen.queryByRole('alert')).toBeNull();
    } finally {
      await waiting.release();
    }
    expect((await screen.findByRole('alert')).textContent).toBe(`The vessel did not activate this bill: ${TOO_MANY}`);
    expect(requests).toEqual([...MOUNT, ACTIVATE, ACTIVATE, READ_LIST, ACTIVATE]);
  });

  // An OK answer has the list read at its headers, as before BF-1211; any other answer does not.
  it.each<[string, unknown, number, string[], string, string | null, string | null]>([
    ['accepted', NEW, 200, [...MOUNT, ACTIVATE, READ_LIST], 'INSTANCES (2)', NEW.id, null],
    ['refused', { error: NO_ROLE }, 400, [...MOUNT, ACTIVATE], 'INSTANCES (1)', null, `The vessel did not activate this bill: ${NO_ROLE}`],
  ])('B-7 %s: the button is held until the body of the answer ends', async (_label, body, status, ledger, count, id, text) => {
    await open();
    listed = [EARLIER, NEW];
    const waiting = holdBody(body, status);
    answer = waiting.reply;
    try {
      fireEvent.click(button(QUARTERS));
      await drain();
      expect(requests, 'the list read does not wait for the body').toEqual(ledger);
      expect(screen.getByText(count)).toBeTruthy();
      expect(held(QUARTERS)).toBe(true);
      expect(selected()).toBeNull();
      expect(screen.queryByRole('alert')).toBeNull();
    } finally {
      await waiting.release();
    }
    expect(held(QUARTERS)).toBe(false);
    expect(selected()).toBe(id);
    expect(screen.queryByRole('alert')?.textContent ?? null).toBe(text);
    expect(requests).toEqual(ledger);
  });

  it('B-8 a context that is not JSON gives a note, sends nothing and does not reject', async () => {
    const loop: Record<string, unknown> = {};
    loop.self = loop;
    expect(() => JSON.stringify({ bill_id: 'general_quarters', context: loop }), 'premise: the context is not JSON').toThrow(TypeError);
    await expect(useStore.getState().activateBill('general_quarters', loop)).resolves.toEqual({
      instance: null, note: 'The HXI could not send SET CONDITION. Nothing was activated.',
    });
    expect(requests).toEqual([]);
  });
});
