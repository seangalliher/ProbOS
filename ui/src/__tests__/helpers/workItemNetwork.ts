/* BF-1146 and BF-1147 (#2034): the vessel's work-item routes, for cases that mount a screen on the real store, the real
 * reconciler and the real ownership read. It knows these requests:
 *   POST /api/work-items, /api/work-items/{id}/transition, /api/work-items/from-template/{id}
 *        the answers a case planned, in the order of the requests. An answer is not bound to the change it answers, so a
 *        case plans a confirmation only for a change that the vessel can take
 *   GET  /api/work-items?..., /api/work-items/{id}, /api/work-items/{id}/owned-steps
 *        from `items`; every item is unmanaged
 *   GET  /api/work-types
 *        the answers a case planned, one each; after them the built-in types and `field_repair` (BF-1149)
 *   GET  /api/templates
 *        the answers a case planned, one each; after them an empty list. Each mount of the board or the Work tab asks for
 *        it, and so does a state snapshot that clears a held list (BF-1208)
 *   GET  /api/recreation/active
 *        no game; a state snapshot asks for it
 *   GET  /api/build/queue
 *        no build; a state snapshot asks for it (BF-1155)
 *   GET  /api/agent/{id}/workspace
 *        code execution is off
 * Any other request, and a POST for which nothing is planned, gets a 404 and is kept in `unexpected`.
 * It also filters `console.error`: the store's lines about a work-item request, a read of the work types or a read of the
 * templates that failed are dropped, and any other line is printed. */
import { act } from '@testing-library/react';
import { vi } from 'vitest';
import type { WorkItemView } from '../../store/types';
import { useStore, workItemReconciler } from '../../store/useStore';
import { BUILTIN_TYPES, FIELD_REPAIR, typesAnswer } from './workTypes';

export type PlannedAnswer = () => Response | Promise<Response>;

export interface WorkItemNetwork {
  readonly items: Map<string, WorkItemView>;
  readonly posts: Array<[url: string, body: unknown]>;
  readonly reads: string[];
  readonly unexpected: string[];
  /** Answers for the next POSTs, one each. */
  plan(...answers: PlannedAnswer[]): void;
  /** Answers for the next reads of the work types, one each. */
  planTypes(...answers: PlannedAnswer[]): void;
  /** Answers for the next reads of the templates, one each. */
  planTemplates(...answers: PlannedAnswer[]): void;
  /** The next POST stays unanswered until the returned function is called. */
  hold(): (response: Response) => void;
  /** The vessel takes the change: the item is patched and served. */
  take(id: string, patch: Partial<WorkItemView>): () => Response;
}

const POST_ROUTE = /^\/api\/work-items(\/from-template\/[^/]+|\/[^/]+\/transition)?$/;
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

/** Waits until a list of work types is in the store, for at most 20 turns. It does not fail by itself, so that a case fails
 *  on what the card shows. */
export async function typesSettled(): Promise<void> {
  await act(async () => {
    for (let turn = 0; turn < 20 && useStore.getState().workTypeDefinitions === null; turn += 1) {
      await new Promise(resolve => setTimeout(resolve, 0));
    }
  });
}

export function installWorkItemNetwork(seed: readonly WorkItemView[]): WorkItemNetwork {
  const items = new Map(seed.map(item => [item.id, item]));
  const planned: PlannedAnswer[] = [];
  const plannedTypes: PlannedAnswer[] = [];
  const plannedTemplates: PlannedAnswer[] = [];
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

  const answerGet = (url: string): Response | Promise<Response> => {
    reads.push(url);
    if (WORKSPACE_ROUTE.test(url)) return Response.json({ enabled: false });
    if (url === '/api/work-types') return (plannedTypes.shift() ?? typesAnswer([...BUILTIN_TYPES, FIELD_REPAIR]))();
    if (url === '/api/templates') return (plannedTemplates.shift() ?? (() => Response.json({ templates: [] })))();
    if (url === '/api/recreation/active') return Response.json({ game: null });
    if (url === '/api/build/queue') return Response.json({ status: 'ok', items: [], active_count: 0 });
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
  // The store logs each request that failed. Only those logs are taken away; any other error is printed.
  const print = console.error;
  vi.spyOn(console, 'error').mockImplementation((...args: unknown[]) => {
    if (!/^(Work item request failed|Failed to fetch (work types|templates))/.test(String(args[0]))) print(...args);
  });
  useStore.setState({
    workItems: [...items.values()], workBookings: [], bookableResources: [], workTemplates: [], scheduledTasks: [],
    agents: new Map(), workItemReadStates: new Map(),
  });

  return {
    items, posts, reads, unexpected,
    plan: (...answers) => { planned.push(...answers); },
    planTypes: (...answers) => { plannedTypes.push(...answers); },
    planTemplates: (...answers) => { plannedTemplates.push(...answers); },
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
