/**
 * AD-1312 S2 (M1): the search read of the Knowledge store. A real store, a stubbed fetch.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import type { MockInstance } from 'vitest';
import { useStore } from '../useStore';
import type { KnowledgeResource } from '../useStore';
import { DEFAULT_KNOWLEDGE_BROWSER_FILTERS } from '../../components/knowledge/types';
import type { KnowledgeSearch } from '../../components/knowledge/types';

type FetchMock = MockInstance<typeof fetch>;
type Deferred = { promise: Promise<Response>; resolve: (response: Response) => void };

const SEARCH_PATH = '/api/records/search';

function jsonResp(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

function textResp(text: string): Response {
  return new Response(text, { status: 200, headers: { 'Content-Type': 'application/json' } });
}

function deferredResponse(): Deferred {
  let resolve!: (response: Response) => void;
  const promise = new Promise<Response>(complete => { resolve = complete; });
  return { promise, resolve };
}

function routeOf(url: URL): KnowledgeResource {
  const pathname = url.pathname;
  if (pathname === SEARCH_PATH) return 'search';
  if (pathname.startsWith('/api/records/documents/')) return 'document';
  if (pathname.startsWith('/api/records/backlinks/')) return 'backlinks';
  if (pathname === '/api/records/browse') return 'browse';
  if (pathname === '/api/records/graph') return 'graph';
  if (pathname === '/api/records/timeline') return 'timeline';
  throw new Error(`Unexpected knowledge request: ${url.pathname}`);
}

function defaultBody(resource: KnowledgeResource, url: URL): unknown {
  const path = decodeURIComponent(url.pathname.split('/').slice(4).join('/'));
  switch (resource) {
    case 'browse': return { documents: [], count: 0, filters_applied: {} };
    case 'graph': return { nodes: [], edges: [], generated_at: 1, node_count: 0, edge_count: 0 };
    case 'timeline': return { buckets: [], total: 0, bucket: 'day' };
    case 'document': return { path, frontmatter: {}, content: `Body for ${path}` };
    case 'backlinks': return { path, references: [], referenced_by: [], suggested: [] };
    case 'search': return { query: url.searchParams.get('q') ?? '', results: [], count: 0 };
  }
}

function mockReads(override?: (resource: KnowledgeResource, url: URL) => Response | Promise<Response> | undefined): FetchMock {
  return vi.spyOn(global, 'fetch').mockImplementation(async input => {
    const url = new URL(String(input), 'http://localhost');
    const resource = routeOf(url);
    return override?.(resource, url) ?? jsonResp(defaultBody(resource, url));
  });
}

const state = () => useStore.getState();
const searchResource = () => state().knowledgeBrowserResources.search;
const searchData = () => searchResource().data as KnowledgeSearch | null;
const loadingReads = () => Object.entries(state().knowledgeBrowserResources).filter(([, resource]) => resource.status === 'loading').map(([name]) => name);
const searchCalls = (mock: FetchMock) => mock.mock.calls.filter(call => String(call[0]).startsWith(SEARCH_PATH));
const searchUrls = (mock: FetchMock) => searchCalls(mock).map(call => String(call[0]));
const routesOf = (mock: FetchMock) => mock.mock.calls.map(call => routeOf(new URL(String(call[0]), 'http://localhost'))).sort();
const noReadLoading = () => vi.waitFor(() => expect(loadingReads()).toEqual([]));

async function runSearch(query: string): Promise<void> {
  state().setKnowledgeBrowserQuery(query);
  await state().runKnowledgeSearch();
}

function hit(path: string, change: Record<string, unknown> = {}): Record<string, unknown> {
  return { path, frontmatter: { author: 'Ezri', tags: ['x'] }, score: 0.5, snippet: 'reactor drift', content_chars: 13, ...change };
}

function answerOf(query: string, results: Array<Record<string, unknown>>): KnowledgeSearch {
  return { query, results: results as unknown as KnowledgeSearch['results'], count: results.length };
}

function reset(): void {
  state().closeKnowledgeBrowser();
  useStore.setState({
    knowledgeBrowserOpen: false,
    knowledgeBrowserView: 'list',
    knowledgeBrowserSelectedPath: null,
    knowledgeBrowserFilters: { ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS },
    knowledgeBrowserEntries: [],
    knowledgeBrowserSelectedDoc: null,
    knowledgeBrowserBacklinks: null,
    knowledgeBrowserGraphData: null,
    knowledgeBrowserTimeline: null,
    knowledgeBrowserLoading: false,
    knowledgeBrowserQuery: '',
    knowledgeBrowserSearchQuery: null,
  });
}

describe('Knowledge search read (AD-1312 S2)', () => {
  beforeEach(() => { vi.restoreAllMocks(); reset(); });
  afterEach(() => { vi.restoreAllMocks(); reset(); });

  it('runKnowledgeSearch asks /api/records/search?q=reactor&scope=ship&directory=notebooks with the trimmed query and a signal; the answer becomes the search resource; the view becomes the List and the selection is kept; a result with no content_chars and one with content_chars null are accepted', async () => {
    const answer = answerOf('reactor', [
      { path: 'notebooks/ezri/a.md', frontmatter: { author: 'Ezri' }, score: 0.75, snippet: 'reactor drift' },
      hit('notebooks/ezri/b.md', { content_chars: null }),
    ]);
    const fetchMock = mockReads(resource => resource === 'search' ? jsonResp(answer) : undefined);
    useStore.setState({ knowledgeBrowserFilters: { ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, directory: 'notebooks' } });
    await state().openKnowledgeBrowser();
    await state().selectKnowledgeBrowserEntry('notebooks/ezri/a.md');
    state().setKnowledgeBrowserQuery('  reactor  ');
    expect(searchResource().status).toBe('idle');
    expect(state().knowledgeBrowserFilters.directory).toBe('notebooks');
    expect(state().knowledgeBrowserQuery).toBe('  reactor  ');
    expect(state().knowledgeBrowserView).toBe('reader');
    expect(state().knowledgeBrowserSelectedPath).toBe('notebooks/ezri/a.md');

    fetchMock.mockClear();
    await state().runKnowledgeSearch();

    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(searchUrls(fetchMock)).toEqual(['/api/records/search?q=reactor&scope=ship&directory=notebooks']);
    expect(searchCalls(fetchMock)[0][1]?.signal).toBeInstanceOf(AbortSignal);
    expect(searchResource()).toMatchObject({ status: 'ready', stale: false, lastSuccess: 'ready' });
    expect(searchData()?.results.map(result => result.path)).toEqual(['notebooks/ezri/a.md', 'notebooks/ezri/b.md']);
    expect(state().knowledgeBrowserSearchQuery).toBe('reactor');
    expect(state().knowledgeBrowserView).toBe('list');
    expect(state().knowledgeBrowserSelectedPath).toBe('notebooks/ezri/a.md');
  });

  it('the directory in the request is the directory filter, encoded: "" asks "directory=", "captains-log" asks "directory=captains-log" and "a b&c/d" asks "directory=a%20b%26c%2Fd", and a query "a&b c" is encoded "a%26b%20c"', async () => {
    const fetchMock = mockReads();
    await state().openKnowledgeBrowser();
    for (const [directory, encoded] of [['', ''], ['captains-log', 'captains-log'], ['a b&c/d', 'a%20b%26c%2Fd']]) {
      useStore.setState({ knowledgeBrowserFilters: { ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, directory } });
      fetchMock.mockClear();
      await runSearch('a&b c');
      expect(searchUrls(fetchMock), `directory "${directory}"`).toEqual([`/api/records/search?q=a%26b%20c&scope=ship&directory=${encoded}`]);
      state().clearKnowledgeSearch();
    }
  });

  it('a blank or whitespace query asks nothing, commits nothing and leaves search mode; retryKnowledgeResource("search") with no committed query asks nothing; setKnowledgeBrowserQuery changes the draft only and asks nothing', async () => {
    const fetchMock = mockReads();
    await state().openKnowledgeBrowser();
    await runSearch('reactor');
    expect(state().knowledgeBrowserSearchQuery).toBe('reactor');
    expect(searchResource().status).toBe('empty');

    fetchMock.mockClear();
    for (const blank of ['   ', '']) {
      await runSearch(blank);
      expect(state().knowledgeBrowserSearchQuery, `blank ${JSON.stringify(blank)}`).toBeNull();
      expect(state().knowledgeBrowserQuery).toBe('');
      expect(searchResource().status).toBe('idle');
      expect(fetchMock).not.toHaveBeenCalled();
    }

    await state().retryKnowledgeResource('search');
    expect(fetchMock).not.toHaveBeenCalled();

    state().setKnowledgeBrowserQuery('abc');
    expect(state().knowledgeBrowserQuery).toBe('abc');
    expect(state().knowledgeBrowserSearchQuery).toBeNull();
    expect(searchResource().status).toBe('idle');
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('a search while Knowledge is closed asks nothing and commits nothing', async () => {
    const fetchMock = mockReads();
    expect(state().knowledgeBrowserOpen).toBe(false);
    await runSearch('reactor');
    await state().retryKnowledgeResource('search');
    expect(fetchMock).not.toHaveBeenCalled();
    expect(state().knowledgeBrowserSearchQuery).toBeNull();
    expect(searchResource().status).toBe('idle');

    await state().openKnowledgeBrowser();
    fetchMock.mockClear();
    await runSearch('reactor');
    expect(searchUrls(fetchMock)).toHaveLength(1);
    expect(state().knowledgeBrowserSearchQuery).toBe('reactor');
  });

  it('each failure is its own status and none shows results: a plain 503 is unavailable and retryable; a 403 is unauthorized and not retryable; a 503 whose body carries availability state "disabled" is disabled and not retryable', async () => {
    let failure: Response | null = null;
    mockReads(resource => resource === 'search' && failure ? failure : undefined);
    await state().openKnowledgeBrowser();
    const disabled = { availability: { state: 'disabled', code: 'records_disabled', message: 'Ship records are off in configuration.', retryable: false } };
    const rows: Array<[Response, string, boolean]> = [
      [jsonResp({ error: 'down' }, 503), 'unavailable', true],
      [jsonResp({ detail: 'denied' }, 403), 'unauthorized', false],
      [jsonResp(disabled, 503), 'disabled', false],
    ];
    for (const [response, status, retryable] of rows) {
      failure = response;
      await runSearch('reactor');
      expect(searchResource(), status).toMatchObject({ status, retryable, data: null });
      expect(state().knowledgeBrowserSearchQuery).toBe('reactor');
      state().clearKnowledgeSearch();
    }
    failure = null;
    await runSearch('reactor');
    expect(searchResource().status).toBe('empty');
  });

  const MALFORMED: Array<[string, () => string, ((parsed: any) => void)?]> = [
    ['6a query is a number', () => JSON.stringify({ ...answerOf('reactor', [hit('notebooks/ezri/a.md')]), query: 7 })],
    ['6b results is an object', () => JSON.stringify({ ...answerOf('reactor', [hit('notebooks/ezri/a.md')]), results: {} })],
    ['6c a result path is a number', () => JSON.stringify(answerOf('reactor', [hit('notebooks/ezri/a.md', { path: 5 })]))],
    ['6d a result frontmatter.tags is an object', () => JSON.stringify(answerOf('reactor', [hit('notebooks/ezri/a.md', { frontmatter: { author: 'Ezri', tags: {} } })]))],
    ['6e score is a string', () => JSON.stringify(answerOf('reactor', [hit('notebooks/ezri/a.md', { score: '0.5' })]))],
    ['6f snippet is a number', () => JSON.stringify(answerOf('reactor', [hit('notebooks/ezri/a.md', { snippet: 4 })]))],
    ['6g content_chars is -1', () => JSON.stringify(answerOf('reactor', [hit('notebooks/ezri/a.md', { content_chars: -1 })]))],
    ['6h count is 2 for one result', () => JSON.stringify({ ...answerOf('reactor', [hit('notebooks/ezri/a.md')]), count: 2 })],
    [
      '6i score is not finite',
      () => JSON.stringify(answerOf('reactor', [hit('notebooks/ezri/a.md')])).replace('"score":0.5', '"score":1e999'),
      parsed => { expect(parsed.results[0].score).toBe(Infinity); },
    ],
    [
      '6j content_chars is 9007199254740992',
      () => JSON.stringify(answerOf('reactor', [hit('notebooks/ezri/a.md')])).replace('"content_chars":13', '"content_chars":9007199254740992'),
      parsed => {
        expect(Number.isInteger(parsed.results[0].content_chars)).toBe(true);
        expect(Number.isSafeInteger(parsed.results[0].content_chars)).toBe(false);
      },
    ],
  ];

  it.each(MALFORMED)('a malformed answer is a failed read with no data, never a render error: %s', async (_row, build, premise) => {
    let body = JSON.stringify(answerOf('reactor', [hit('notebooks/ezri/a.md')]));
    mockReads(resource => resource === 'search' ? textResp(body) : undefined);
    await state().openKnowledgeBrowser();
    await runSearch('reactor');
    expect(searchResource().status, 'the valid body is accepted').toBe('ready');
    state().clearKnowledgeSearch();

    body = build();
    expect(body).not.toBe(JSON.stringify(answerOf('reactor', [hit('notebooks/ezri/a.md')])));
    premise?.(JSON.parse(body));
    await runSearch('reactor');
    expect(searchResource()).toMatchObject({ status: 'failed', data: null, retryable: true });
  });

  it('an answer with "results": [] is the empty status and its answer is kept; with one result it is ready', async () => {
    let results: Array<Record<string, unknown>> = [];
    mockReads(resource => resource === 'search' ? jsonResp(answerOf('reactor', results)) : undefined);
    await state().openKnowledgeBrowser();
    await runSearch('reactor');
    expect(searchResource()).toMatchObject({ status: 'empty', lastSuccess: 'empty', stale: false });
    expect(searchData()).toEqual({ query: 'reactor', results: [], count: 0 });

    results = [hit('notebooks/ezri/a.md')];
    await state().retryKnowledgeResource('search');
    expect(searchResource()).toMatchObject({ status: 'ready', lastSuccess: 'ready' });
    expect(searchData()?.results).toHaveLength(1);
  });

  it('an answer that is no longer wanted never lands, and an aborted search leaves nothing loading', async () => {
    const alpha = deferredResponse();
    let gamma = deferredResponse();
    let holdBrowse: Deferred | null = null;
    const fetchMock = mockReads((resource, url) => {
      if (resource === 'search') {
        const query = url.searchParams.get('q') ?? '';
        if (query === 'alpha') return alpha.promise;
        if (query === 'gamma') return gamma.promise;
        return jsonResp(answerOf(query, [hit(`notebooks/ezri/${query}.md`)]));
      }
      return resource === 'browse' && holdBrowse ? holdBrowse.promise : undefined;
    });
    await state().openKnowledgeBrowser();

    // First: a superseded search never lands.
    state().setKnowledgeBrowserQuery('alpha');
    const alphaRun = state().runKnowledgeSearch();
    expect(searchResource().status).toBe('loading');
    await runSearch('beta');
    expect(searchData()?.query).toBe('beta');
    const betaObservedAt = searchResource().observedAt;
    alpha.resolve(jsonResp(answerOf('alpha', [hit('notebooks/ezri/alpha.md')])));
    await alphaRun;
    expect(searchData()?.query).toBe('beta');
    expect(searchResource().observedAt).toBe(betaObservedAt);
    expect(searchResource().status).toBe('ready');
    const alphaCall = searchCalls(fetchMock).find(call => String(call[0]).includes('q=alpha'));
    expect(alphaCall?.[1]?.signal?.aborted).toBe(true);
    expect(state().knowledgeBrowserLoading).toBe(false);

    // Second: Clear while the search is the only read pending.
    state().setKnowledgeBrowserQuery('gamma');
    const gammaRun = state().runKnowledgeSearch();
    expect(state().knowledgeBrowserLoading).toBe(true);
    expect(loadingReads()).toEqual(['search']);
    state().clearKnowledgeSearch();
    expect(state().knowledgeBrowserLoading).toBe(false);
    gamma.resolve(jsonResp(answerOf('gamma', [hit('notebooks/ezri/gamma.md')])));
    await gammaRun;
    expect(searchResource()).toMatchObject({ status: 'idle', data: null });
    expect(state().knowledgeBrowserSearchQuery).toBeNull();
    expect(state().knowledgeBrowserLoading).toBe(false);

    // Third: Clear while the browse read is also pending.
    holdBrowse = deferredResponse();
    const browseRun = state().retryKnowledgeResource('browse');
    gamma = deferredResponse();
    state().setKnowledgeBrowserQuery('gamma');
    const gammaAgain = state().runKnowledgeSearch();
    expect(loadingReads()).toEqual(['browse', 'search']);
    state().clearKnowledgeSearch();
    expect(loadingReads()).toEqual(['browse']);
    expect(state().knowledgeBrowserLoading).toBe(true);
    holdBrowse.resolve(jsonResp({ documents: [], count: 0, filters_applied: {} }));
    await browseRun;
    expect(state().knowledgeBrowserLoading).toBe(false);
    gamma.resolve(jsonResp(answerOf('gamma', [hit('notebooks/ezri/gamma.md')])));
    await gammaAgain;
    expect(searchResource().status).toBe('idle');
    expect(state().knowledgeBrowserLoading).toBe(false);
  });

  it('a change of directory re-runs the committed search with the new directory and an answer for the old directory never lands: with "captains-log" pending, directory becomes "notebooks": one new request carries directory=notebooks, the old answer arrives late and is ignored, and the identity of the resource names "notebooks"', async () => {
    const old = deferredResponse();
    const fetchMock = mockReads((resource, url) => {
      if (resource !== 'search') return undefined;
      return url.searchParams.get('directory') === 'captains-log'
        ? old.promise
        : jsonResp(answerOf('reactor', [hit('notebooks/ezri/new.md')]));
    });
    useStore.setState({ knowledgeBrowserFilters: { ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, directory: 'captains-log' } });
    await state().openKnowledgeBrowser();
    state().setKnowledgeBrowserQuery('reactor');
    const oldRun = state().runKnowledgeSearch();
    expect(searchResource().status).toBe('loading');
    expect(JSON.parse(searchResource().identity)).toEqual(['search', 'reactor', 'captains-log']);

    fetchMock.mockClear();
    state().setKnowledgeBrowserFilters({ directory: 'notebooks' });
    await vi.waitFor(() => expect(searchResource().status).toBe('ready'));
    expect(searchUrls(fetchMock)).toEqual(['/api/records/search?q=reactor&scope=ship&directory=notebooks']);

    old.resolve(jsonResp(answerOf('reactor', [hit('captains-log/old.md')])));
    await oldRun;
    expect(searchData()?.results.map(result => result.path)).toEqual(['notebooks/ezri/new.md']);
    expect(JSON.parse(searchResource().identity)).toEqual(['search', 'reactor', 'notebooks']);
    expect(state().knowledgeBrowserSearchQuery).toBe('reactor');
  });

  it('a change of author, department, classification, tags, since or until asks no new search and keeps the results, the committed query and the resource\'s observedAt; and a search still pending when the filter changes is not aborted: its answer lands and the resource is ready, not left loading', async () => {
    let held: Deferred | null = null;
    const answer = answerOf('reactor', [hit('notebooks/ezri/a.md')]);
    const fetchMock = mockReads(resource => resource === 'search' ? (held ? held.promise : jsonResp(answer)) : undefined);
    await state().openKnowledgeBrowser();

    // The search ready.
    await runSearch('reactor');
    expect(searchResource().status).toBe('ready');
    const before = searchResource();
    const changes: Array<Partial<typeof DEFAULT_KNOWLEDGE_BROWSER_FILTERS>> = [
      { author: 'Ezri' }, { department: 'science' }, { classification: 'ship' }, { tags: 'trust' }, { since: '2026-12-01' }, { until: '2026-12-31' },
    ];
    for (const change of changes) {
      fetchMock.mockClear();
      state().setKnowledgeBrowserFilters(change);
      await noReadLoading();
      const [key] = Object.keys(change);
      expect(fetchMock.mock.calls.some(call => String(call[0]).startsWith('/api/records/browse') && String(call[0]).includes(key)), `${key} re-reads browse`).toBe(true);
      expect(searchUrls(fetchMock), `${key} asks no search`).toEqual([]);
      expect(searchResource(), `${key} keeps the resource`).toBe(before);
      expect(searchResource().observedAt).toBe(before.observedAt);
      expect(state().knowledgeBrowserSearchQuery).toBe('reactor');
    }

    // The search pending.
    state().clearKnowledgeSearch();
    held = deferredResponse();
    fetchMock.mockClear();
    state().setKnowledgeBrowserQuery('reactor');
    const run = state().runKnowledgeSearch();
    expect(searchResource().status).toBe('loading');
    state().setKnowledgeBrowserFilters({ author: 'Kira' });
    expect(searchResource().status).toBe('loading');
    await vi.waitFor(() => expect(loadingReads()).toEqual(['search']));
    expect(state().knowledgeBrowserLoading).toBe(true);
    expect(searchUrls(fetchMock)).toHaveLength(1);
    expect(searchCalls(fetchMock)[0][1]?.signal?.aborted).toBe(false);

    held.resolve(jsonResp(answer));
    await run;
    expect(searchResource()).toMatchObject({ status: 'ready' });
    expect(searchData()).toEqual(answer);
    expect(state().knowledgeBrowserLoading).toBe(false);
    expect(searchUrls(fetchMock)).toHaveLength(1);
  });

  it('the global refresh re-runs a committed search along with the other reads: six requests with a selected document and a search, five with the selection only, four with the search only, three with neither', async () => {
    const fetchMock = mockReads();
    await state().openKnowledgeBrowser();
    await state().selectKnowledgeBrowserEntry('x.md');
    await runSearch('reactor');
    expect(state().knowledgeBrowserSelectedPath).toBe('x.md');
    expect(state().knowledgeBrowserSearchQuery).toBe('reactor');

    fetchMock.mockClear();
    await state().refreshKnowledgeBrowser();
    expect(routesOf(fetchMock)).toEqual(['backlinks', 'browse', 'document', 'graph', 'search', 'timeline']);

    state().clearKnowledgeSearch();
    fetchMock.mockClear();
    await state().refreshKnowledgeBrowser();
    expect(routesOf(fetchMock)).toEqual(['backlinks', 'browse', 'document', 'graph', 'timeline']);

    await state().selectKnowledgeBrowserEntry('');
    await runSearch('reactor');
    expect(state().knowledgeBrowserSelectedPath).toBeNull();
    fetchMock.mockClear();
    await state().refreshKnowledgeBrowser();
    expect(routesOf(fetchMock)).toEqual(['browse', 'graph', 'search', 'timeline']);

    state().clearKnowledgeSearch();
    fetchMock.mockClear();
    await state().refreshKnowledgeBrowser();
    expect(routesOf(fetchMock)).toEqual(['browse', 'graph', 'timeline']);
  });

  it('closing aborts a search in flight and clears the draft, the committed query and the search resource; the filters stay as they were; reopening asks for no search', async () => {
    const held = deferredResponse();
    const fetchMock = mockReads(resource => resource === 'search' ? held.promise : undefined);
    useStore.setState({ knowledgeBrowserFilters: { ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, directory: 'notebooks', author: 'Ezri' } });
    await state().openKnowledgeBrowser();
    state().setKnowledgeBrowserQuery('reactor');
    const run = state().runKnowledgeSearch();
    expect(searchResource().status).toBe('loading');
    expect(state().knowledgeBrowserSearchQuery).toBe('reactor');
    const filtersBefore = { ...state().knowledgeBrowserFilters };

    state().closeKnowledgeBrowser();
    expect(searchCalls(fetchMock)[0][1]?.signal?.aborted).toBe(true);
    expect(state().knowledgeBrowserQuery).toBe('');
    expect(state().knowledgeBrowserSearchQuery).toBeNull();
    expect(searchResource()).toMatchObject({ status: 'idle', data: null });
    expect(state().knowledgeBrowserFilters).toEqual(filtersBefore);
    expect(state().knowledgeBrowserLoading).toBe(false);

    held.resolve(jsonResp(answerOf('reactor', [hit('notebooks/ezri/a.md')])));
    await run;
    expect(searchResource()).toMatchObject({ status: 'idle', data: null });

    fetchMock.mockClear();
    await state().openKnowledgeBrowser();
    expect(searchUrls(fetchMock)).toEqual([]);
    expect(routesOf(fetchMock)).toEqual(['browse', 'graph', 'timeline']);
  });

  it('search: a 503 after a ready answer keeps the results marked stale (same data, same observedAt) and Retry then clears the stale mark; a 403 after a ready answer drops them (the projection follows the resource: S2-D6)', async () => {
    let status = 200;
    const answer = answerOf('reactor', [hit('notebooks/ezri/a.md')]);
    mockReads(resource => resource === 'search' ? (status === 200 ? jsonResp(answer) : jsonResp({ error: 'x' }, status)) : undefined);
    await state().openKnowledgeBrowser();
    await runSearch('reactor');
    const good = searchResource();
    expect(good).toMatchObject({ status: 'ready', stale: false });
    expect(good.data).not.toBeNull();

    status = 503;
    await state().retryKnowledgeResource('search');
    expect(searchResource()).toMatchObject({ status: 'unavailable', stale: true, retryable: true });
    expect(searchResource().data).toBe(good.data);
    expect(searchResource().observedAt).toBe(good.observedAt);

    status = 200;
    await state().retryKnowledgeResource('search');
    expect(searchResource()).toMatchObject({ status: 'ready', stale: false });

    status = 403;
    await state().retryKnowledgeResource('search');
    expect(searchResource()).toMatchObject({ status: 'unauthorized', data: null, stale: false });
  });

  it('browse: a 503 after a ready answer keeps knowledgeBrowserEntries and marks the resource stale; a 403 empties knowledgeBrowserEntries (S2-D6, the F167 decision for the Records projection)', async () => {
    let status = 200;
    const documents = [{ path: 'x.md', frontmatter: { author: 'Ezri' } }];
    mockReads(resource => resource === 'browse' && status !== 200
      ? jsonResp({ error: 'x' }, status)
      : resource === 'browse' ? jsonResp({ documents, count: 1, filters_applied: {} }) : undefined);
    await state().openKnowledgeBrowser();
    expect(state().knowledgeBrowserResources.browse.status).toBe('ready');
    expect(state().knowledgeBrowserEntries).toEqual(documents);
    const kept = state().knowledgeBrowserEntries;

    status = 503;
    await state().retryKnowledgeResource('browse');
    expect(state().knowledgeBrowserResources.browse).toMatchObject({ status: 'unavailable', stale: true });
    expect(state().knowledgeBrowserEntries).toBe(kept);

    status = 403;
    await state().retryKnowledgeResource('browse');
    expect(state().knowledgeBrowserResources.browse).toMatchObject({ status: 'unauthorized', data: null });
    expect(state().knowledgeBrowserEntries).toEqual([]);
  });

  it('no notified state holds a committed search query beside an idle search read, or a loading search read beside a loading flag that is false: the first state with the query already holds the pending read and the flag', async () => {
    mockReads(resource => resource === 'search' ? jsonResp(answerOf('reactor', [hit('notebooks/ezri/a.md')])) : undefined);
    await state().openKnowledgeBrowser();
    state().setKnowledgeBrowserQuery('reactor');
    const seen: Array<{ committed: string | null; search: string; loading: boolean }> = [];
    const unsubscribe = useStore.subscribe(next => {
      seen.push({ committed: next.knowledgeBrowserSearchQuery, search: next.knowledgeBrowserResources.search.status, loading: next.knowledgeBrowserLoading });
    });
    try {
      await state().runKnowledgeSearch();
    } finally {
      unsubscribe();
    }

    expect(seen.length).toBeGreaterThan(0);
    expect(seen.some(item => item.committed === 'reactor' && item.search === 'loading')).toBe(true);
    expect(['ready', 'empty']).toContain(seen[seen.length - 1].search);
    expect(seen.filter(item => item.committed !== null && item.search === 'idle')).toEqual([]);
    expect(seen.filter(item => item.search === 'loading' && !item.loading)).toEqual([]);
  });

  it('a change of directory with no committed search leaves the idle search read as it was: the same resource object, not a new idle one', async () => {
    const fetchMock = mockReads();
    await state().openKnowledgeBrowser();
    expect(state().knowledgeBrowserSearchQuery).toBeNull();
    expect(searchResource().status).toBe('idle');
    const before = searchResource();

    fetchMock.mockClear();
    state().setKnowledgeBrowserFilters({ directory: 'notebooks' });
    await noReadLoading();

    expect(state().knowledgeBrowserFilters.directory).toBe('notebooks');
    expect(fetchMock.mock.calls.some(call => String(call[0]).startsWith('/api/records/browse') && String(call[0]).includes('directory=notebooks'))).toBe(true);
    expect(searchUrls(fetchMock)).toEqual([]);
    expect(searchResource()).toBe(before);
  });
});
