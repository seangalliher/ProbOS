/* BF-1146 and BF-1147 (#2034): the vessel's work-item routes, for cases that mount a screen on the real store, the real
 * reconciler and the real ownership read. It knows these requests:
 *   POST /api/work-items, /api/work-items/{id}/transition, /api/work-items/{id}/assign, /api/work-items/from-template/{id}
 *        the answers a case planned, in the order of the requests. An answer is not bound to the change it answers, so a
 *        case plans a confirmation only for a change that the vessel can take
 *   GET  /api/work-items?..., /api/work-items/{id}, /api/work-items/{id}/owned-steps
 *        from `items`; every item is unmanaged
 *   GET  /api/agent/{id}/workspace
 *        code execution is off
 * Any other request, and a POST for which nothing is planned, gets a 404 and is kept in `unexpected`. */
import { act } from '@testing-library/react';
import { vi } from 'vitest';
import type { WorkItemView } from '../../store/types';
import { useStore, workItemReconciler } from '../../store/useStore';

export type PlannedAnswer = () => Response | Promise<Response>;

export interface WorkItemNetwork {
  readonly items: Map<string, WorkItemView>;
  readonly posts: Array<[url: string, body: unknown]>;
  readonly reads: string[];
  readonly unexpected: string[];
  /** Answers for the next POSTs, one each. */
  plan(...answers: PlannedAnswer[]): void;
  /** The next POST stays unanswered until the returned function is called. */
  hold(): (response: Response) => void;
  /** The vessel takes the change: the item is patched and served. */
  take(id: string, patch: Partial<WorkItemView>): () => Response;
}

const POST_ROUTE = /^\/api\/work-items(\/from-template\/[^/]+|\/[^/]+\/(transition|assign))?$/;
const OWNED_ROUTE = /^\/api\/work-items\/([^/?]+)\/owned-steps$/;
const ITEM_ROUTE = /^\/api\/work-items\/([^/?]+)$/;
const LIST_ROUTE = /^\/api\/work-items\?/;
const WORKSPACE_ROUTE = /^\/api\/agent\/[^/]+\/workspace$/;

export function workItem(id: string, title: string, overrides: Partial<WorkItemView> = {}): WorkItemView {
  return {
    id, title, description: '', work_type: 'task', status: 'open', priority: 3, parent_id: null, project_id: null,
    depends_on: [], assigned_to: null, created_by: 'captain', created_at: 1, updated_at: 1, due_at: null,
    estimated_tokens: 0, actual_tokens: 0, trust_requirement: 0, required_capabilities: [], tags: [], metadata: {},
    steps: [], verification: null, schedule: null, ttl_seconds: null, template_id: null, ...overrides,
  };
}

export const refusal = (status: number, detail: string) => (): Response => Response.json({ detail }, { status });
export const serverError = (): Response => new Response('Internal Server Error', { status: 500 });
export const noAnswer = (): never => { throw new TypeError('Failed to fetch'); };

/** `first` stands before `second` in the page. */
export const isBefore = (first: Element, second: Element): boolean =>
  Boolean(first.compareDocumentPosition(second) & Node.DOCUMENT_POSITION_FOLLOWING);

/** Waits until the reconciler has no read left. */
export async function settled(): Promise<void> {
  await act(async () => { await workItemReconciler.whenIdle(); });
}

export function installWorkItemNetwork(seed: readonly WorkItemView[]): WorkItemNetwork {
  const items = new Map(seed.map(item => [item.id, item]));
  const planned: PlannedAnswer[] = [];
  const posts: Array<[string, unknown]> = [];
  const reads: string[] = [];
  const unexpected: string[] = [];

  const missing = (request: string): Response => {
    unexpected.push(request);
    return Response.json({ detail: 'not planned' }, { status: 404 });
  };

  const answerPost = (url: string, body: unknown): Response | Promise<Response> => {
    if (!POST_ROUTE.test(url)) return missing(`POST ${url}`);
    posts.push([url, body]);
    const answer = planned.shift();
    return answer ? answer() : missing(`POST ${url}`);
  };

  const answerGet = (url: string): Response => {
    reads.push(url);
    if (WORKSPACE_ROUTE.test(url)) return Response.json({ enabled: false });
    if (LIST_ROUTE.test(url)) {
      const query = new URLSearchParams(url.slice(url.indexOf('?')));
      const rows = [...items.values()].filter(item => (
        (query.get('status') === null || item.status === query.get('status'))
        && (query.get('assigned_to') === null || item.assigned_to === query.get('assigned_to'))
      ));
      return Response.json({ work_items: rows, count: rows.length });
    }
    const owned = OWNED_ROUTE.exec(url)?.[1];
    if (owned !== undefined && items.has(owned)) {
      return Response.json({
        version: 1, mode: 'unmanaged', parent_id: owned, requested_item_id: owned, reference: null, rows: [],
        previous_cursor: null, next_cursor: null, recovery: [], finalization: 'none',
      });
    }
    const item = items.get(ITEM_ROUTE.exec(url)?.[1] ?? '');
    return item ? Response.json({ work_item: item }) : missing(`GET ${url}`);
  };

  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => (
    init?.method === 'POST'
      ? answerPost(String(input), JSON.parse(String(init.body)))
      : answerGet(String(input))
  )));
  // The store logs each request that failed. Only that log is taken away; any other error is printed.
  const print = console.error;
  vi.spyOn(console, 'error').mockImplementation((...args: unknown[]) => {
    if (!String(args[0]).startsWith('Work item request failed')) print(...args);
  });
  useStore.setState({
    workItems: [...items.values()], workBookings: [], bookableResources: [], workTemplates: [], scheduledTasks: [],
    agents: new Map(), workItemReadStates: new Map(),
  });

  return {
    items, posts, reads, unexpected,
    plan: (...answers) => { planned.push(...answers); },
    hold: () => {
      let release!: (response: Response) => void;
      const answer = new Promise<Response>((resolve) => { release = resolve; });
      planned.push(() => answer);
      return response => release(response);
    },
    take: (id, patch) => () => {
      const next = { ...items.get(id)!, ...patch };
      items.set(id, next);
      return Response.json({ work_item: next });
    },
  };
}
