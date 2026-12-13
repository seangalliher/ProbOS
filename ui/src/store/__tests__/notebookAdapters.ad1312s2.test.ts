/**
 * AD-1312 S2 (M3): the seven notebook actions as adapters over the Knowledge state. The real store over a stubbed fetch (a route
 * table keyed by pathname, as knowledgeSearch.ad1312s2.test.ts has it). Case 7 installs the shell host on the real stores as
 * hostPaths.ad1308s2.test.tsx does. Every case sets the state it needs; the store is put back before and after each one.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { MockInstance } from 'vitest';

import { DEFAULT_KNOWLEDGE_BROWSER_FILTERS } from '../../components/knowledge/types';
import type { KnowledgeBrowserEntry, KnowledgeBrowserFilters } from '../../components/knowledge/types';
import { installShellHost } from '../../navigation/host';
import { useSettingsStore } from '../useSettingsStore';
import { useStore } from '../useStore';
import type { KnowledgeResource } from '../useStore';

type FetchMock = MockInstance<typeof fetch>;
type Deferred = { promise: Promise<Response>; resolve: (response: Response) => void };
type Answer = Response | Promise<Response> | undefined;

const BROWSE_NOTEBOOKS = '/api/records/browse?directory=notebooks';
const GRAPH = '/api/records/graph?include_quality=true&include_suggested=true';
const TIMELINE = '/api/records/timeline?bucket=day';

const jsonResp = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

function deferredResponse(): Deferred {
  let resolve!: (response: Response) => void;
  const promise = new Promise<Response>(complete => { resolve = complete; });
  return { promise, resolve };
}

function routeOf(url: URL): KnowledgeResource {
  const pathname = url.pathname;
  if (pathname === '/api/records/search') return 'search';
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
    case 'browse': return browseOf([]);
    case 'graph': return { nodes: [], edges: [], generated_at: 1, node_count: 0, edge_count: 0 };
    case 'timeline': return { buckets: [], total: 0, bucket: 'day' };
    case 'document': return { path, frontmatter: {}, content: `Body for ${path}` };
    case 'backlinks': return { path, references: [], referenced_by: [], suggested: [] };
    case 'search': return { query: url.searchParams.get('q') ?? '', results: [], count: 0 };
  }
}

function mockReads(override?: (resource: KnowledgeResource, url: URL) => Answer): FetchMock {
  return vi.spyOn(global, 'fetch').mockImplementation(async input => {
    const url = new URL(String(input), 'http://localhost');
    const resource = routeOf(url);
    return override?.(resource, url) ?? jsonResp(defaultBody(resource, url));
  });
}

const note = (path: string, author: string): KnowledgeBrowserEntry => ({ path, frontmatter: { author, classification: 'private' } });
const browseOf = (documents: KnowledgeBrowserEntry[]) => ({ documents, count: documents.length, filters_applied: {} });

const state = () => useStore.getState();
const urlsOf = (mock: FetchMock): string[] => mock.mock.calls.map(call => String(call[0]));
const loadingReads = () => Object.entries(state().knowledgeBrowserResources).filter(([, resource]) => resource.status === 'loading').map(([name]) => name);
const noReadLoading = () => vi.waitFor(() => expect(loadingReads()).toEqual([]));
const flush = () => new Promise<void>(resolve => { setTimeout(resolve, 0); });

const stops: Array<() => void> = [];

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
    crewManifestOpen: false,
  });
}

describe('the notebook actions as adapters over the Knowledge state (AD-1312 S2)', () => {
  beforeEach(() => { vi.restoreAllMocks(); reset(); });
  afterEach(() => {
    while (stops.length > 0) stops.pop()?.();
    vi.restoreAllMocks();
    reset();
  });

  it('openNotebooks from closed opens Knowledge on the notebooks: knowledgeBrowserOpen is true, the filters are the defaults with directory "notebooks", the view is the List, browse asks "/api/records/browse?directory=notebooks", graph and timeline ask their usual URLs, and no request goes to /api/records/documents?directory=notebooks', async () => {
    const fetchMock = mockReads();
    expect(state().knowledgeBrowserOpen).toBe(false);

    await state().openNotebooks();

    expect(state().knowledgeBrowserOpen).toBe(true);
    expect(state().knowledgeBrowserFilters).toEqual({ ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, directory: 'notebooks' });
    expect(state().knowledgeBrowserView).toBe('list');
    expect(urlsOf(fetchMock).sort()).toEqual([BROWSE_NOTEBOOKS, GRAPH, TIMELINE]);
    expect(urlsOf(fetchMock).some(url => url.startsWith('/api/records/documents'))).toBe(false);
  });

  it('openNotebooks always starts fresh: from Knowledge open on Records with author "Kira", classification "ship", a committed search, a selected document and the Graph view, and from the notebooks with an author chosen, it leaves the defaults with directory "notebooks", an empty draft, no committed query, no selection and the List view; knowledgeBrowserEntries is empty until the new answer arrives; an answer to the earlier Records browse that arrives afterwards never shows', async () => {
    type Held = { browse: Deferred; document: Deferred; backlinks: Deferred; search: Deferred; notebooks: Deferred };
    const shown = note('captains-log/shown.md', 'Kira');
    let held!: Held;
    let holding = false;
    // Until `holding`, every read answers at once. After it, the browse, document, backlinks and search reads the earlier session leaves in
    // flight are held, and so is the notebooks' own browse (the only one without an author); graph and timeline still answer at once.
    mockReads((resource, url) => {
      if (!holding) return resource === 'browse' ? jsonResp(browseOf([shown])) : undefined;
      if (resource === 'browse') return url.searchParams.has('author') ? held.browse.promise : held.notebooks.promise;
      if (resource === 'document' || resource === 'backlinks' || resource === 'search') return held[resource].promise;
      return undefined;
    });
    const expectFresh = (): void => {
      expect(state().knowledgeBrowserOpen).toBe(true);
      expect(state().knowledgeBrowserFilters).toEqual({ ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, directory: 'notebooks' });
      expect(state().knowledgeBrowserQuery).toBe('');
      expect(state().knowledgeBrowserSearchQuery).toBeNull();
      expect(state().knowledgeBrowserSelectedPath).toBeNull();
      expect(state().knowledgeBrowserView).toBe('list');
    };
    const starts: Array<{ filters: Partial<KnowledgeBrowserFilters>; selected: string }> = [
      { filters: { author: 'Kira', classification: 'ship' }, selected: 'captains-log/2026-05-01.md' },
      { filters: { directory: 'notebooks', author: 'Ezri' }, selected: 'notebooks/ezri/a.md' },
    ];

    for (const { filters, selected } of starts) {
      holding = false;
      useStore.setState({
        knowledgeBrowserOpen: true,
        knowledgeBrowserFilters: { ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, ...filters },
        knowledgeBrowserView: 'graph',
        knowledgeBrowserSelectedPath: selected,
        knowledgeBrowserQuery: 'drift',
        knowledgeBrowserSearchQuery: 'drift',
      });
      await state().refreshKnowledgeBrowser();
      expect(state().knowledgeBrowserEntries).toEqual([shown]);

      held = { browse: deferredResponse(), document: deferredResponse(), backlinks: deferredResponse(), search: deferredResponse(), notebooks: deferredResponse() };
      holding = true;
      void state().refreshKnowledgeBrowser();
      // The premise: the previous list is held in the store and all six reads of the earlier session are in flight when Notebooks is opened.
      expect(loadingReads().sort()).toEqual(['backlinks', 'browse', 'document', 'graph', 'search', 'timeline']);
      expect(state().knowledgeBrowserEntries).toEqual([shown]);
      expect(state().knowledgeBrowserFilters).not.toEqual({ ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, directory: 'notebooks' });
      expect(state().knowledgeBrowserView).toBe('graph');
      expect(state().knowledgeBrowserQuery).toBe('drift');
      expect(state().knowledgeBrowserSearchQuery).toBe('drift');
      expect(state().knowledgeBrowserSelectedPath).toBe(selected);
      expect(state().knowledgeBrowserSelectedDoc).not.toBeNull();
      expect(state().knowledgeBrowserBacklinks).not.toBeNull();
      expect(state().knowledgeBrowserGraphData).not.toBeNull();
      expect(state().knowledgeBrowserTimeline).not.toBeNull();
      expect(state().knowledgeBrowserLoading).toBe(true);

      // The cancel publishes nothing, so the first state published after this point is the reset's, before the browse read's own write.
      const published: Array<ReturnType<typeof state>> = [];
      const unsubscribe = useStore.subscribe(next => { published.push(next); });
      const opened = state().openNotebooks();
      unsubscribe();
      expect(published.length).toBeGreaterThan(0);
      const first = published[0];
      expect(first.knowledgeBrowserFilters).toEqual({ ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, directory: 'notebooks' });
      expect(first.knowledgeBrowserView).toBe('list');
      expect(first.knowledgeBrowserQuery).toBe('');
      expect(first.knowledgeBrowserSearchQuery).toBeNull();
      expect(first.knowledgeBrowserSelectedPath).toBeNull();
      expect(first.knowledgeBrowserSelectedDoc).toBeNull();
      expect(first.knowledgeBrowserBacklinks).toBeNull();
      expect(first.knowledgeBrowserGraphData).toBeNull();
      expect(first.knowledgeBrowserTimeline).toBeNull();
      expect(first.knowledgeBrowserEntries).toEqual([]);
      expect(Object.values(first.knowledgeBrowserResources).map(resource => resource.status)).toEqual(['idle', 'idle', 'idle', 'idle', 'idle', 'idle']);
      expect(first.knowledgeBrowserLoading).toBe(false);
      expectFresh();
      expect(state().knowledgeBrowserEntries).toEqual([]);
      expect(state().knowledgeBrowserSelectedDoc).toBeNull();
      expect(['document', 'backlinks', 'search'].map(name => state().knowledgeBrowserResources[name as KnowledgeResource].status)).toEqual(['idle', 'idle', 'idle']);

      // The earlier answers arrive after the hand-over, while the notebooks' own browse is still out.
      held.browse.resolve(jsonResp(browseOf([note('captains-log/earlier.md', 'Kira')])));
      held.document.resolve(jsonResp({ path: selected, frontmatter: {}, content: 'Body of the earlier document' }));
      held.backlinks.resolve(jsonResp({ path: selected, references: [], referenced_by: [], suggested: [] }));
      held.search.resolve(jsonResp({ query: 'drift', results: [{ ...note('captains-log/earlier.md', 'Kira'), score: 0.5, snippet: 'drift', content_chars: 5 }], count: 1 }));
      await flush();
      expect(state().knowledgeBrowserEntries).toEqual([]);
      expect(state().knowledgeBrowserSelectedDoc).toBeNull();
      expect(state().knowledgeBrowserBacklinks).toBeNull();
      expect(['document', 'backlinks', 'search'].map(name => state().knowledgeBrowserResources[name as KnowledgeResource].status)).toEqual(['idle', 'idle', 'idle']);

      held.notebooks.resolve(jsonResp(browseOf([note('notebooks/ezri/a.md', 'Ezri')])));
      await opened;
      expect(state().knowledgeBrowserEntries.map(entry => entry.path)).toEqual(['notebooks/ezri/a.md']);
      expect(state().knowledgeBrowserLoading).toBe(false);
      expect(loadingReads()).toEqual([]);
      expectFresh();
    }
  });

  it('selectNotebookAuthor("Ezri") sets author "Ezri" and directory "notebooks" and asks "/api/records/browse?author=Ezri&directory=notebooks"', async () => {
    const fetchMock = mockReads();
    await state().openKnowledgeBrowser();
    expect(state().knowledgeBrowserFilters.directory).toBe('');
    fetchMock.mockClear();

    await state().selectNotebookAuthor('Ezri');
    await noReadLoading();

    expect(state().knowledgeBrowserFilters).toEqual({ ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, directory: 'notebooks', author: 'Ezri' });
    expect(urlsOf(fetchMock).sort()).toEqual(['/api/records/browse?author=Ezri&directory=notebooks', GRAPH, TIMELINE]);
  });

  it('selectNotebookEntry("notebooks/ezri/a.md") selects it as the Records reader does: the view is the Reader and the document and backlinks reads carry the path as one encoded segment', async () => {
    const fetchMock = mockReads();
    await state().openNotebooks();
    fetchMock.mockClear();

    await state().selectNotebookEntry('notebooks/ezri/a.md');

    expect(state().knowledgeBrowserView).toBe('reader');
    expect(state().knowledgeBrowserSelectedPath).toBe('notebooks/ezri/a.md');
    expect(urlsOf(fetchMock).sort()).toEqual([
      '/api/records/backlinks/notebooks%2Fezri%2Fa.md?include_suggested=true',
      '/api/records/documents/notebooks%2Fezri%2Fa.md?reader=captain',
    ]);
    expect(state().knowledgeBrowserSelectedDoc?.path).toBe('notebooks/ezri/a.md');
  });

  it('setNotebookSearchQuery sets the draft; runNotebookSearch asks "/api/records/search?q=reactor&scope=ship&directory=notebooks" (the URL the Notebooks panel asked); called while Knowledge is on Records it sets the directory to "notebooks" first; clearNotebookSearch clears the draft and the committed query', async () => {
    const fetchMock = mockReads();
    await state().openNotebooks();

    state().setNotebookSearchQuery('reactor');
    expect(state().knowledgeBrowserQuery).toBe('reactor');
    expect(state().knowledgeBrowserSearchQuery).toBeNull();
    fetchMock.mockClear();
    await state().runNotebookSearch();
    expect(urlsOf(fetchMock)).toEqual(['/api/records/search?q=reactor&scope=ship&directory=notebooks']);
    expect(state().knowledgeBrowserSearchQuery).toBe('reactor');

    state().clearNotebookSearch();
    expect(state().knowledgeBrowserQuery).toBe('');
    expect(state().knowledgeBrowserSearchQuery).toBeNull();

    // On Records: the directory is the notebooks' before the search goes out, so the search asks for the notebooks only.
    reset();
    await state().openKnowledgeBrowser();
    expect(state().knowledgeBrowserFilters.directory).toBe('');
    state().setNotebookSearchQuery('reactor');
    fetchMock.mockClear();
    await state().runNotebookSearch();
    expect(state().knowledgeBrowserFilters.directory).toBe('notebooks');
    expect(urlsOf(fetchMock).filter(url => url.startsWith('/api/records/search'))).toEqual(['/api/records/search?q=reactor&scope=ship&directory=notebooks']);
    expect(state().knowledgeBrowserSearchQuery).toBe('reactor');
  });

  it('closeNotebooks closes Knowledge when it is on the notebooks and leaves it open on Records', async () => {
    mockReads(resource => (resource === 'browse' ? jsonResp(browseOf([note('notebooks/ezri/a.md', 'Ezri')])) : undefined));
    await state().openNotebooks();
    state().setNotebookSearchQuery('reactor');
    await state().runNotebookSearch();
    await state().selectNotebookEntry('notebooks/ezri/a.md');
    // The premise: a session to close, with a list, a selected note and a committed search.
    expect(state().knowledgeBrowserOpen).toBe(true);
    expect(state().knowledgeBrowserEntries).toHaveLength(1);
    expect(state().knowledgeBrowserSelectedPath).toBe('notebooks/ezri/a.md');
    expect(state().knowledgeBrowserSearchQuery).toBe('reactor');

    state().closeNotebooks();
    expect(state().knowledgeBrowserOpen).toBe(false);
    expect(state().knowledgeBrowserSelectedPath).toBeNull();
    expect(state().knowledgeBrowserSelectedDoc).toBeNull();
    expect(state().knowledgeBrowserEntries).toEqual([]);
    expect(state().knowledgeBrowserQuery).toBe('');
    expect(state().knowledgeBrowserSearchQuery).toBeNull();

    useStore.setState({ knowledgeBrowserFilters: { ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS } });
    await state().openKnowledgeBrowser();
    expect(state().knowledgeBrowserOpen).toBe(true);
    expect(state().knowledgeBrowserFilters.directory).toBe('');
    state().closeNotebooks();
    expect(state().knowledgeBrowserOpen).toBe(true);
  });

  it("the host's one-place rule applies: with the host installed on the real stores as hostPaths.ad1308s2.test.tsx:229 does and the Crew roster open, openNotebooks() closes the roster and leaves knowledgeBrowserOpen true", async () => {
    mockReads();
    stops.push(installShellHost({ store: useStore, settings: useSettingsStore, viewportWidth: () => window.innerWidth }));
    useStore.setState({ crewManifestOpen: true });
    expect(state().crewManifestOpen).toBe(true);
    expect(state().knowledgeBrowserOpen).toBe(false);

    await state().openNotebooks();

    expect(state().crewManifestOpen).toBe(false);
    expect(state().knowledgeBrowserOpen).toBe(true);
  });

  it('runNotebookSearch settles with its search: while the search answer is held the call has not settled and the search resource is loading; once the answer arrives the call settles and the search resource is ready or empty', async () => {
    const answer = deferredResponse();
    mockReads(resource => (resource === 'search' ? answer.promise : undefined));
    await state().openNotebooks();
    state().setNotebookSearchQuery('reactor');

    let settled = false;
    const call = state().runNotebookSearch().then(() => { settled = true; });
    await flush();
    // The premise: the search is out and unanswered, so a settled call did not wait for it.
    expect(state().knowledgeBrowserResources.search.status).toBe('loading');
    expect(settled).toBe(false);

    answer.resolve(jsonResp({ query: 'reactor', results: [], count: 0 }));
    await call;

    expect(['ready', 'empty']).toContain(state().knowledgeBrowserResources.search.status);
  });
});
