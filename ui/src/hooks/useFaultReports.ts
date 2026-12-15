import { useEffect, useRef, useState } from 'react';
import {
  failedResource, idleResource, loadingResource, nextResourcePoll, requestResource,
  type ResourcePoll, type ResourceState,
} from '../utils/resourceState';
import { crewScopeFetch, errorCode, jsonPost, readJson } from '../utils/crewScopeFetch';

export interface FaultIssue {
  repository: string;
  number: number;
  url: string;
}

export interface FaultSummary {
  id: string;
  signature: string;
  tool_id: string;
  summary: string;
  status: 'open' | 'diagnosing' | 'repaired' | 'dismissed';
  occurrences: string;
  first_seen_at: number;
  last_seen_at: number;
  issue: FaultIssue | null;
  issue_lookup_available: boolean;
}

export interface FaultDetail extends FaultSummary {
  error_text: string;
  attempted: string;
  recorded_agent_id: string;
  thread_id: string;
  work_item_id: string | null;
  observed_as: string;
  trace_summary: string;
  trace_available: boolean;
  clipped_fields: string[];
}

export interface FaultList {
  faults: FaultSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface FaultDetailPayload { fault: FaultDetail }

/** BF-1010 (#1896): the two orders the Captain can give on an open fault (`routers/faults.py:86`). */
export type FaultResolutionStatus = 'dismissed' | 'repaired';
/** The route's reason limit (`routers/faults.py:87`). `maxLength` counts UTF-16 units, never fewer than code points, so it never admits more. */
export const FAULT_REASON_MAX = 500;
/** One order's result: moved; no longer open (404/409); a 200 whose body is not this order's; refused (`status` null: no answer);
 * or `in_flight`: an order for this fault is already in flight, so none was sent. */
export type FaultResolutionOutcome =
  | { kind: 'resolved'; status: FaultResolutionStatus }
  | { kind: 'not_open' }
  | { kind: 'unconfirmed' }
  | { kind: 'refused'; status: number | null; code: string | null }
  | { kind: 'in_flight' };
/** BF-1010 round 1: a fault's order as the hook holds it, so it outlives the expanded row: the reason sent, and the
 * outcome (`null` while in flight). Only an outcome that leaves the fault listed (refused, unconfirmed) is kept. */
export interface FaultOrder { reason: string; outcome: FaultResolutionOutcome | null }

export interface FaultReports {
  resource: ResourceState<FaultList>;
  detail: ResourceState<FaultDetailPayload>;
  selectedId: string | null;
  paused: boolean;
  detailPaused: boolean;
  refresh: () => void;
  resolve: (id: string, status: FaultResolutionStatus, reason: string) => Promise<FaultResolutionOutcome>;
  orders: ReadonlyMap<string, FaultOrder>;
  /** BF-1010 round 2: the last closing order's words. The hook holds them, so the Faults section collapsing and
   * reopening (its body unmounts, `BridgePanel.tsx:127`) neither drops nor repeats them. */
  closedNotice: string;
  /** Called once when an order closes a fault: runs the mounted list's focus step, if a list is mounted, and sets `closedNotice`. */
  announceClosed: (id: string, notice: string) => void;
  /** The mounted fault list registers its focus step; the returned function unregisters it. */
  receiveClosed: (focus: (id: string) => void) => () => void;
  select: (id: string) => void;
  previousPage: () => void;
  nextPage: () => void;
}

const LIMIT = 50;
const LIST = '/api/faults';
const CLIPPED_FIELDS = [
  'summary', 'tool_id', 'error_text', 'attempted', 'recorded_agent_id',
  'thread_id', 'work_item_id', 'observed_as', 'trace_summary',
];
const freshPoll = (): ResourcePoll => ({ failures: 0, failedAt: null, nextAt: null });
const object = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === 'object' && !Array.isArray(value);
const text = (value: unknown, max: number): value is string =>
  typeof value === 'string' && Array.from(value).length <= max;
const integer = (value: unknown, min: number): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value >= min;
const current = (resource: ResourceState<unknown>): boolean =>
  resource.status === 'ready' || resource.status === 'empty';

// BF-1010: the reads carry the page's crew-scope token, as the order does (`require_crew_scope` guards the whole
// router, `routers/faults.py:28`). `requestResource` passes only its own string URL (`resourceState.ts:109`).
const tokenFetch: typeof fetch = (input, init) => crewScopeFetch(String(input), init);

function validResolution(value: unknown, id: string, status: FaultResolutionStatus): boolean {
  return object(value) && value.id === id && value.status === status
    && typeof value.resolution === 'string'
    && typeof value.resolved_at === 'number' && Number.isFinite(value.resolved_at);
}

function validIssue(value: unknown): value is FaultIssue | null {
  if (value === null) return true;
  if (!object(value) || typeof value.repository !== 'string' || !integer(value.number, 1)
    || typeof value.url !== 'string') return false;
  const repository = value.repository;
  if (!/^(?=[^/]{1,39}\/)[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\/[A-Za-z0-9_.-]{1,100}$/.test(repository)
    || ['.', '..'].includes(repository.split('/')[1])) return false;
  return value.url.toLowerCase() === `https://github.com/${repository}/issues/${value.number}`.toLowerCase()
    && /^https:\/\/github\.com\/[A-Za-z0-9-]+\/[A-Za-z0-9_.-]+\/issues\/[1-9][0-9]*$/.test(value.url);
}

function validSummary(value: unknown): value is FaultSummary {
  return object(value)
    && typeof value.id === 'string' && /^[0-9a-f]{12}$/.test(value.id)
    && typeof value.signature === 'string' && /^[0-9a-f]{64}$/.test(value.signature)
    && text(value.tool_id, 128) && text(value.summary, 160) && !!value.summary.trim()
    && ['open', 'diagnosing', 'repaired', 'dismissed'].includes(String(value.status))
    && typeof value.occurrences === 'string' && /^[1-9][0-9]{0,18}$/.test(value.occurrences)
    && (value.occurrences.length < 19 || value.occurrences <= '9223372036854775807')
    && typeof value.first_seen_at === 'number' && Number.isFinite(value.first_seen_at)
    && typeof value.last_seen_at === 'number' && Number.isFinite(value.last_seen_at)
    && typeof value.issue_lookup_available === 'boolean' && validIssue(value.issue)
    && (value.issue_lookup_available || value.issue === null);
}

export function validFaultList(value: unknown): value is FaultList {
  return object(value) && integer(value.total, 0) && integer(value.limit, 1) && value.limit <= 100
    && integer(value.offset, 0) && Array.isArray(value.faults)
    && value.faults.every(row => validSummary(row) && ['open', 'diagnosing'].includes(row.status))
    && value.faults.length === Math.min(value.limit, Math.max(0, value.total - value.offset))
    && new Set(value.faults.map(row => row.id)).size === value.faults.length;
}

export function validFaultDetail(value: unknown): value is FaultDetailPayload {
  if (!object(value) || !validSummary(value.fault)) return false;
  const fault = value.fault as unknown as Record<string, unknown>;
  return text(fault.error_text, 2000) && text(fault.attempted, 1000)
    && text(fault.recorded_agent_id, 128) && text(fault.thread_id, 128)
    && (fault.work_item_id === null || text(fault.work_item_id, 128))
    && text(fault.observed_as, 128) && text(fault.trace_summary, 4000)
    && typeof fault.trace_available === 'boolean'
    && Array.isArray(fault.clipped_fields)
    && fault.clipped_fields.every(field => typeof field === 'string' && CLIPPED_FIELDS.includes(field))
    && new Set(fault.clipped_fields).size === fault.clipped_fields.length;
}

export function useFaultReports(open: boolean): FaultReports {
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [authPaused, setAuthPaused] = useState(false);
  const [paused, setPaused] = useState(false);
  const [detailPaused, setDetailPaused] = useState(false);
  const [resource, setResource] = useState<ResourceState<FaultList>>(() => idleResource(LIST));
  const [detail, setDetail] = useState<ResourceState<FaultDetailPayload>>(() => idleResource());
  const listState = useRef(resource);
  const detailState = useRef(detail);
  const selection = useRef(selectedId);
  const denied = useRef(false);
  const listController = useRef<AbortController | null>(null);
  const detailController = useRef<AbortController | null>(null);
  const [orders, setOrders] = useState<ReadonlyMap<string, FaultOrder>>(() => new Map());
  const inFlight = useRef(new Set<string>());
  const [closedNotice, setClosedNotice] = useState('');
  const closedFocus = useRef<((id: string) => void) | null>(null);

  const publishList = (next: ResourceState<FaultList>): void => {
    listState.current = next;
    setResource(next);
  };
  const publishDetail = (next: ResourceState<FaultDetailPayload>): void => {
    detailState.current = next;
    setDetail(next);
  };
  const clearSelection = (): void => {
    selection.current = null;
    detailController.current?.abort();
    setSelectedId(null);
    publishDetail(idleResource());
  };
  const deny = (): void => {
    // A denial from either read invalidates all diagnostic data immediately.
    denied.current = true;
    listController.current?.abort();
    clearSelection();
    publishList(failedResource(listState.current, 'unauthorized'));
    setAuthPaused(true);
    setPaused(true);
  };

  useEffect(() => {
    if (open) {
      denied.current = false;
      setAuthPaused(false);
    }
  }, [open]);

  useEffect(() => {
    if (!open || authPaused) return;
    const identity = `${LIST}?limit=${LIMIT}&offset=${offset}`;
    let active = true;
    let previous = loadingResource(listState.current, identity);
    let poll = freshPoll();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let controller: AbortController | null = null;
    publishList(previous);
    setPaused(false);

    const load = async (): Promise<void> => {
      if (!active || denied.current) return;
      controller = new AbortController();
      listController.current = controller;
      publishList({ ...previous, refreshing: previous.data !== null });
      const result = await requestResource(
        identity, previous,
        (value): value is FaultList => validFaultList(value) && value.limit === LIMIT && value.offset === offset,
        data => data.total === 0, controller.signal, tokenFetch,
      );
      if (!active || controller.signal.aborted || denied.current || result === null) return;
      if (result.status === 'unauthorized') { deny(); return; }
      previous = result;
      publishList(result);
      // BF-1010 round 2: with no fault left the Faults section unmounts (`BridgePanel.tsx:532`), so the last closing
      // order's words are not carried to a list that mounts later for another fault.
      if (result.status === 'empty') setClosedNotice('');
      if (current(result) && result.data) {
        if (!result.data.faults.some(row => row.id === selection.current)) clearSelection();
        if (offset > 0 && offset >= result.data.total) {
          setOffset(Math.max(0, Math.floor((result.data.total - 1) / LIMIT) * LIMIT));
          return;
        }
      }
      poll = nextResourcePoll(poll, result.status, Date.now());
      setPaused(poll.nextAt === null);
      if (poll.nextAt !== null) timer = setTimeout(() => { void load(); }, Math.max(0, poll.nextAt - Date.now()));
    };
    void load();
    return () => {
      active = false;
      clearTimeout(timer);
      controller?.abort();
    };
  }, [open, offset, revision, authPaused]);

  useEffect(() => {
    if (!open || !selectedId || authPaused) return;
    const id = selectedId;
    const identity = `${LIST}/${id}`;
    let active = true;
    let previous = loadingResource(detailState.current, identity);
    let poll = freshPoll();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let controller: AbortController | null = null;
    publishDetail(previous);
    setDetailPaused(false);
    const load = async (): Promise<void> => {
      if (!active || denied.current || selection.current !== id) return;
      controller = new AbortController();
      detailController.current = controller;
      publishDetail({ ...previous, refreshing: previous.data !== null });
      const result = await requestResource(
        identity, previous,
        (value): value is FaultDetailPayload => validFaultDetail(value) && value.fault.id === id,
        () => false, controller.signal, tokenFetch,
      );
      if (!active || controller.signal.aborted || denied.current || selection.current !== id || result === null) return;
      if (result.status === 'unauthorized') { deny(); return; }
      previous = result;
      publishDetail(result);
      poll = nextResourcePoll(poll, result.status, Date.now());
      setDetailPaused(poll.nextAt === null);
      if (poll.nextAt !== null) timer = setTimeout(() => { void load(); }, Math.max(0, poll.nextAt - Date.now()));
    };
    void load();
    return () => {
      active = false;
      clearTimeout(timer);
      controller?.abort();
    };
  }, [open, selectedId, revision, authPaused]);

  const refresh = (): void => {
    if (!open) return;
    listController.current?.abort();
    detailController.current?.abort();
    denied.current = false;
    setAuthPaused(false);
    setRevision(value => value + 1);
  };
  // BF-1010 (#1896): the Captain's order on one fault. A moved fault, or one the route says is no longer open, leaves
  // the list at the re-read this starts; a refusal changed nothing, so it starts no read. It never rejects: the POST's
  // rejection is caught here and `readJson` catches its own (`crewScopeFetch.ts:27-33`).
  const send = async (id: string, status: FaultResolutionStatus, reason: string): Promise<FaultResolutionOutcome> => {
    let response: Response;
    try {
      response = await jsonPost(`${LIST}/${encodeURIComponent(id)}/resolution`, { status, reason });
    } catch {
      return { kind: 'refused', status: null, code: null };
    }
    const body = await readJson(response);
    const code = errorCode(body);
    if (response.ok && validResolution(body, id, status)) { refresh(); return { kind: 'resolved', status }; }
    const gone = (response.status === 404 && code === 'fault_not_found') || (response.status === 409 && code === 'fault_not_open');
    if (gone) { refresh(); return { kind: 'not_open' }; }
    if (response.ok) { refresh(); return { kind: 'unconfirmed' }; }
    return { kind: 'refused', status: response.status, code };
  };
  // BF-1010 round 1: one order per fault at a time. The set is the synchronous guard; `orders` renders it, so controls
  // that unmount and remount in flight come back pending, with the reason sent and, once it lands, the result.
  const resolve = async (id: string, status: FaultResolutionStatus, reason: string): Promise<FaultResolutionOutcome> => {
    if (inFlight.current.has(id)) return { kind: 'in_flight' };
    inFlight.current.add(id);
    setOrders(previous => new Map(previous).set(id, { reason, outcome: null }));
    const outcome = await send(id, status, reason);
    inFlight.current.delete(id);
    const kept = outcome.kind === 'refused' || outcome.kind === 'unconfirmed' ? outcome : null;
    setOrders(previous => {
      const next = new Map(previous);
      if (kept) next.set(id, { reason, outcome: kept }); else next.delete(id);
      return next;
    });
    return outcome;
  };
  // BF-1010 round 2: an order can outlive the list that gave it (the Faults section collapses and its body unmounts),
  // so its landing goes to the list mounted now, never to the one that sent it. With none mounted, focus is not moved.
  const announceClosed = (id: string, notice: string): void => {
    closedFocus.current?.(id);
    setClosedNotice(notice);
  };
  const receiveClosed = (focus: (id: string) => void): (() => void) => {
    closedFocus.current = focus;
    return () => { closedFocus.current = null; };
  };
  const page = (next: number): void => {
    if (!open || authPaused || !current(listState.current)) return;
    listController.current?.abort();
    clearSelection();
    setOffset(next);
  };
  return {
    resource, detail, selectedId, paused, detailPaused, refresh, resolve, orders, closedNotice, announceClosed, receiveClosed,
    select: (id): void => {
      if (!open || denied.current || !listState.current.data?.faults.some(row => row.id === id)) return;
      const next = selection.current === id ? null : id;
      detailController.current?.abort();
      selection.current = next;
      setSelectedId(next);
      publishDetail(idleResource(next ? `${LIST}/${next}` : ''));
    },
    previousPage: (): void => page(Math.max(0, offset - LIMIT)),
    nextPage: (): void => {
      if (listState.current.data && offset + LIMIT < listState.current.data.total) page(offset + LIMIT);
    },
  };
}
