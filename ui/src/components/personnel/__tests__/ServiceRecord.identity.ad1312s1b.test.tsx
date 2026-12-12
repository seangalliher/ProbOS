/**
 * AD-1312 S1b (M1): the first committed render under a new crew member shows nothing of the previous member's record or
 * certifications. A test that waits for effects never sees that frame, so the two components the page hands those
 * states to are wrapped by stand-ins that record the props of every render and then render the real component.
 */
import { describe, it, expect, afterEach, vi } from 'vitest';
import { act, render, screen, cleanup, waitFor } from '@testing-library/react';

import ServiceRecord from '../ServiceRecord';

const renders = vi.hoisted(() => ({
  tools: [] as Array<string[] | null>,
  status: [] as Array<{ label: string; status: string }>,
}));

vi.mock('../../crew/ToolAccessList', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../crew/ToolAccessList')>();
  return {
    ...actual,
    ToolAccessList: (props: { tools: string[] | null }) => {
      renders.tools.push(props.tools);
      return <actual.ToolAccessList {...props} />;
    },
  };
});

vi.mock('../../ui/ResourceStatus', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../ui/ResourceStatus')>();
  return {
    ...actual,
    ResourceStatus: (props: Parameters<typeof actual.ResourceStatus>[0]) => {
      renders.status.push({ label: props.label, status: props.state.status });
      return <actual.ResourceStatus {...props} />;
    },
  };
});

const json = (body: unknown): Response => new Response(JSON.stringify(body), { status: 200 });

function held() {
  let answer: (response: Response) => void = () => undefined;
  const response = new Promise<Response>((resolve) => { answer = resolve; });
  return { response, answer };
}

const summary = (id: string) => ({ agent_id: id, agent_type: 'counselor', callsign: id, post: 'Counselor', department: 'medical', rank: 'lieutenant' });
const recordOf = (id: string, tool: string) => ({ agent_id: id, callsign: id, skill_count: 1, episode_count: 1, tools: [tool], tool_count: 1 });
const toolsOf = (id: string, tool: string) => ({
  agent_id: id, certifications: [{ grant_id: `g-${id}`, tool_id: tool, permission: 'read', is_restriction: false }], count: 1,
});
const statusesOf = (label: string): string[] => renders.status.filter((r) => r.label === label).map((r) => r.status);

// Agent A's reads answer at once; agent B's record and certifications are held until the case releases them.
function serveKirkThenHeldSpock() {
  const spockRecord = held();
  const spockTools = held();
  vi.stubGlobal('fetch', vi.fn<typeof fetch>(async (input) => {
    switch (String(input)) {
      case '/api/crew/kirk/record': return json(recordOf('kirk', 'kirk_tool'));
      case '/api/crew/kirk/tools': return json(toolsOf('kirk', 'kirk_tool'));
      case '/api/crew/spock/record': return spockRecord.response;
      case '/api/crew/spock/tools': return spockTools.response;
      case '/api/crew/kirk/standing-orders':
      case '/api/crew/spock/standing-orders': return json({ tiers: [] });
      default: return json({ detail: 'not stubbed' });
    }
  }));
  return { spockRecord, spockTools };
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  renders.tools.length = 0;
  renders.status.length = 0;
});

describe('Service Record first render under a new crew member (AD-1312 S1b)', () => {
  it(`no render after the rerender to agent B carries agent A's record: A's tools and A's ready record status are not passed on before B's record is read`, async () => {
    const { spockRecord, spockTools } = serveKirkThenHeldSpock();
    const view = render(<ServiceRecord agentId="kirk" summary={summary('kirk')} />);
    // Premise: A's record is read and its tools were passed to the list.
    await screen.findByTestId('tool-access-kirk_tool');
    expect(renders.tools[renders.tools.length - 1]).toEqual(['kirk_tool']);
    expect(statusesOf('Service record')).toContain('ready');

    renders.tools.length = 0;
    renders.status.length = 0;
    view.rerender(<ServiceRecord agentId="spock" summary={summary('spock')} />);
    await waitFor(() => expect(statusesOf('Service record').length).toBeGreaterThan(0));
    // B's record is held: every render so far is a loading one, and no list was rendered at all.
    expect(statusesOf('Service record').every((status) => status === 'loading')).toBe(true);
    expect(renders.tools).toEqual([]);
    expect(screen.queryByTestId('tool-access')).toBeNull();

    await act(async () => {
      spockRecord.answer(json(recordOf('spock', 'spock_tool')));
      spockTools.answer(json(toolsOf('spock', 'spock_tool')));
    });
    // The list of a record that belongs does render: the absence above is the identity check, not a list that never shows.
    expect(await screen.findByTestId('tool-access-spock_tool')).toBeInTheDocument();
    expect(renders.tools.length).toBeGreaterThan(0);
    expect(renders.tools.every((tools) => tools !== null && !tools.includes('kirk_tool'))).toBe(true);
  });

  it(`no render after the rerender to agent B carries agent A's certifications: the Tool certifications status of every render before B's answer is loading`, async () => {
    const { spockRecord, spockTools } = serveKirkThenHeldSpock();
    const view = render(<ServiceRecord agentId="kirk" summary={summary('kirk')} />);
    // Premise: A's certifications are read, and the status was passed a ready state.
    await screen.findByTestId('sr-tool-cert-kirk_tool');
    expect(statusesOf('Tool certifications')).toContain('ready');

    renders.status.length = 0;
    view.rerender(<ServiceRecord agentId="spock" summary={summary('spock')} />);
    await waitFor(() => expect(statusesOf('Tool certifications').length).toBeGreaterThan(0));
    expect(statusesOf('Tool certifications').every((status) => status === 'loading')).toBe(true);
    expect(screen.queryByTestId('sr-tool-cert-kirk_tool')).toBeNull();

    await act(async () => {
      spockRecord.answer(json(recordOf('spock', 'spock_tool')));
      spockTools.answer(json(toolsOf('spock', 'spock_tool')));
    });
    expect(await screen.findByTestId('sr-tool-cert-spock_tool')).toBeInTheDocument();
    expect(statusesOf('Tool certifications')[statusesOf('Tool certifications').length - 1]).toBe('ready');
  });
});
