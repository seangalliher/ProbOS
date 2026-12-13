/**
 * AD-1312 S2 (M2a, M2b): the Knowledge panel's boundary, view tabs, list rows and search. The real KnowledgeBrowserPanel over the
 * real store; the graph view (react-force-graph-3d) is mocked as Ad562KnowledgeBrowserPanel.test.tsx mocks it, and `fetch`
 * answers through a route table keyed by pathname, as that file's does, with the search route added. Each focus case asserts its
 * premise (the pressed element left the page, an answer is held, the tab was pressed while the Document boundary mounted) before
 * it asserts where focus ends. The store is put back before and after every case, and a read a case left held is aborted by the close.
 */
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../components/knowledge/RecordsGraphView', () => ({
  default: () => <div data-testid="mock-records-graph-view" />,
}));
// One case renders the real graph view for its empty copy; its library stays out of jsdom, as Ad562RecordsGraphView.test.tsx does.
vi.mock('react-force-graph-3d', () => ({ default: () => null }));

import KnowledgeBrowserPanel from '../components/KnowledgeBrowserPanel';
import { useStore } from '../store/useStore';
import type { KnowledgeResource } from '../store/useStore';
import { DEFAULT_KNOWLEDGE_BROWSER_FILTERS } from '../components/knowledge/types';
import type { KnowledgeBrowserEntry, KnowledgeSearchResult } from '../components/knowledge/types';

type Answer = Response | Promise<Response>;
type Deferred = { promise: Promise<Response>; resolve: (response: Response) => void };
type User = ReturnType<typeof userEvent.setup>;

const W4 = 'Author, department, classification, tags and dates narrow these results after the search; they do not change which records the search finds.';
const CAP = 'This is the most the search returns, so there may be more.';
const W7 = 'Filters and search do not change the Graph or the Timeline.';
const DISABLED = { error: 'off', availability: { state: 'disabled', code: 'knowledge_disabled', message: 'Disabled by configuration', retryable: false } };

const jsonResp = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

function deferredResponse(): Deferred {
  let resolve!: (response: Response) => void;
  const promise = new Promise<Response>(complete => { resolve = complete; });
  return { promise, resolve };
}

const note = (path: string, frontmatter: KnowledgeBrowserEntry['frontmatter'] = {}): KnowledgeBrowserEntry => ({ path, frontmatter });

// A search result: 15 characters of snippet, which is the whole body unless a case says otherwise.
const hit = (path: string, author: string, extra: Partial<KnowledgeSearchResult> = {}): KnowledgeSearchResult => ({
  path, frontmatter: { author, classification: 'private', created: '2026-12-10T10:00:00+00:00' }, score: 0.5, snippet: 'a short snippet', content_chars: 15, ...extra,
});
const searchBody = (query: string, results: KnowledgeSearchResult[]) => ({ query, results, count: results.length });
const EZRI = hit('notebooks/ezri/a.md', 'Ezri');
const KIRA = hit('notebooks/kira/c.md', 'Kira');

// The list the browse route returns, and the answers a case puts in place of a route's default (a held promise, a status).
let browseList: KnowledgeBrowserEntry[] = [];
let overrides: Partial<Record<KnowledgeResource, () => Answer | undefined>> = {};
let requests: string[] = [];

function routeResource(url: URL): KnowledgeResource {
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
    case 'browse': return { documents: browseList, count: browseList.length, filters_applied: {} };
    case 'graph': return { nodes: [], edges: [], generated_at: 1, node_count: 0, edge_count: 0 };
    case 'timeline': return { buckets: [], total: 0, bucket: 'day' };
    case 'document': return { path, frontmatter: {}, content: `Body for ${path}` };
    case 'backlinks': return { path, references: [], referenced_by: [], suggested: [] };
    case 'search': return { query: url.searchParams.get('q') ?? '', results: [], count: 0 };
  }
}

function stubRecords(): void {
  vi.spyOn(global, 'fetch').mockImplementation(async input => {
    requests.push(String(input));
    const url = new URL(String(input), 'http://localhost');
    const resource = routeResource(url);
    return (await overrides[resource]?.()) ?? jsonResp(defaultBody(resource, url));
  });
}

function reset(): void {
  browseList = [];
  overrides = {};
  requests = [];
  useStore.getState().closeKnowledgeBrowser();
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

const state = () => useStore.getState();
const focus = (element: HTMLElement): void => { act(() => { element.focus(); }); };
const tab = (view: string): HTMLElement => screen.getByTestId(`knowledge-tab-${view}`);
const viewNote = (): HTMLElement | null => screen.queryByTestId('knowledge-view-note');
const rowIds = (): Array<string | null> => screen.queryAllByTestId(/^knowledge-list-row-/).map(row => row.getAttribute('data-testid'));
const searchRows = (): HTMLElement[] => screen.queryAllByTestId(/^knowledge-search-row-/);
const searchRequests = (): string[] => requests.filter(url => url.startsWith('/api/records/search'));
const searchStatus = () => state().knowledgeBrowserResources.search.status;

// Types the text into the Search field (replacing the draft) and presses Enter in it.
async function runSearch(user: User, text: string): Promise<void> {
  const field = screen.getByRole('searchbox', { name: 'Search' });
  await user.clear(field);
  await user.type(field, `${text}{Enter}`);
}

async function openPanel(): Promise<void> {
  stubRecords();
  await act(async () => { await state().openKnowledgeBrowser(); });
  render(<KnowledgeBrowserPanel />);
}

beforeEach(() => { vi.restoreAllMocks(); reset(); });
afterEach(() => { cleanup(); reset(); vi.restoreAllMocks(); });

describe('the Knowledge panel boundary, tabs, rows and search (AD-1312 S2)', () => {
  it('a search result row shows its path, "@author", the created date, "score 0.82" and the snippet; a snippet cut at 200 of 1,251 characters ends "… (200 of 1,251 characters)", and a snippet that is the whole body has no ellipsis and no notice', async () => {
    const user = userEvent.setup();
    const cutSnippet = 'The array drifts. '.repeat(12).slice(0, 200);
    const wholeSnippet = 'The patrol notes the drift.';
    overrides.search = () => jsonResp(searchBody('drift', [
      hit('notebooks/ezri/sensor-drift.md', 'Ezri', { score: 0.82, snippet: cutSnippet, content_chars: 1251 }),
      hit('notebooks/kira/patrol-drift.md', 'Kira', { score: 0.5, snippet: wholeSnippet, content_chars: wholeSnippet.length }),
    ]));
    await openPanel();
    await runSearch(user, 'drift');
    await waitFor(() => expect(searchStatus()).toBe('ready'));
    const cutRow = screen.getByTestId('knowledge-search-row-notebooks/ezri/sensor-drift.md');
    const wholeRow = screen.getByTestId('knowledge-search-row-notebooks/kira/patrol-drift.md');

    // Premise: the first snippet is 200 characters of a longer body and the second is the whole body.
    expect(cutSnippet).toHaveLength(200);
    expect(wholeSnippet.length).toBeLessThan(200);
    expect(state().knowledgeBrowserResources.search.data).toMatchObject({ results: [{ content_chars: 1251 }, { content_chars: wholeSnippet.length }] });

    expect(cutRow.tagName).toBe('BUTTON');
    for (const part of ['notebooks/ezri/sensor-drift.md', '@Ezri', '2026-12-10', 'score 0.82', 'private']) expect(cutRow).toHaveTextContent(part);
    expect(cutRow.textContent?.endsWith(`${cutSnippet}… (200 of 1,251 characters)`)).toBe(true);
    expect(wholeRow.textContent?.endsWith(`score 0.50${wholeSnippet}`)).toBe(true);
    expect(wholeRow.textContent).not.toContain('…');
    expect(wholeRow.textContent).not.toContain('characters');
  });

  it('the count line reads "2 results for “reactor”." unnarrowed; "1 of 2 results shown for “reactor”." with the W4 sentence once Author is set; a directory-only filter adds no narrowing sentence; twenty results add the cap sentence', async () => {
    const user = userEvent.setup();
    overrides.search = () => jsonResp(searchBody('reactor', [EZRI, KIRA]));
    await openPanel();
    const count = () => screen.getByTestId('knowledge-search-count').textContent;
    const narrowing = () => screen.queryByTestId('knowledge-search-narrowing');

    await runSearch(user, 'reactor');
    await waitFor(() => expect(searchStatus()).toBe('ready'));
    expect(count()).toBe('2 results for “reactor”.');
    expect(narrowing()).toBeNull();
    expect(screen.queryByTestId('knowledge-search-cap')).toBeNull();

    // Author set: the count says how many of the returned results show, and the sentence says the filter works after the search.
    const author = screen.getByLabelText('Author');
    await user.type(author, 'Ezri');
    expect(state().knowledgeBrowserFilters.author).toBe('Ezri');
    expect(count()).toBe('1 of 2 results shown for “reactor”.');
    expect(narrowing()?.textContent).toBe(W4);
    expect(searchRows()).toHaveLength(1);
    expect(searchRequests()).toHaveLength(1);
    await user.clear(author);
    expect(count()).toBe('2 results for “reactor”.');
    expect(narrowing()).toBeNull();

    // A directory alone narrows nothing the search returned: both results are in it, and there is no sentence. The search is asked
    // again for the new directory, so the premise is that this second request is the one whose answer is on screen.
    await user.click(screen.getByTestId('filter-dir-notebooks'));
    expect(state().knowledgeBrowserFilters.directory).toBe('notebooks');
    await waitFor(() => expect(searchStatus()).toBe('ready'));
    expect(searchRequests()).toEqual(['/api/records/search?q=reactor&scope=ship&directory=', '/api/records/search?q=reactor&scope=ship&directory=notebooks']);
    expect(count()).toBe('2 results for “reactor”.');
    expect(narrowing()).toBeNull();

    // Twenty results: the cap sentence, which the two above did not have.
    const twenty = Array.from({ length: 20 }, (_, index) => hit(`notebooks/ezri/n${index}.md`, 'Ezri'));
    overrides.search = () => jsonResp(searchBody('wide', twenty));
    await runSearch(user, 'wide');
    await waitFor(() => expect(count()).toBe('20 results for “wide”.'));
    expect(screen.getByTestId('knowledge-search-cap').textContent).toBe(CAP);
    expect(narrowing()).toBeNull();
  });

  it('an answered search with no results says "No records matched “reactor”."; a 503 search says "Search results: Unavailable. Retry the request." with "Retry Search results" and never the empty sentence; Retry asks again and a recovered answer replaces the status; the Retry press (Enter, with the retried answer held) leaves focus on the region named "Search results resource", while the answer is held and after it lands (4.3, table row 8)', async () => {
    const user = userEvent.setup();
    await openPanel();

    // An answered search with no results: the empty sentence, and no status (the boundary never hands "empty" to the status view).
    await runSearch(user, 'reactor');
    await waitFor(() => expect(searchStatus()).toBe('empty'));
    expect(screen.getByTestId('knowledge-search-empty').textContent).toBe('No records matched “reactor”.');
    expect(screen.queryByRole('status', { name: 'Search results status' })).toBeNull();

    // A 503 for another query is its own status with Retry, and never the empty sentence.
    const held = deferredResponse();
    const answers = [() => jsonResp({ error: 'down' }, 503), () => held.promise];
    overrides.search = () => answers.shift()?.();
    await runSearch(user, 'drift');
    await waitFor(() => expect(searchStatus()).toBe('unavailable'));
    expect(screen.getByRole('status', { name: 'Search results status' }).textContent).toBe('Search results: Unavailable. Retry the request.');
    expect(screen.queryByText(/No records matched/)).toBeNull();
    expect(screen.queryByTestId('knowledge-search-empty')).toBeNull();
    const retry = screen.getByRole('button', { name: 'Retry Search results' });

    // The Retry press: the retried answer is held and the button has left the page, so the focus below is the handler's doing.
    focus(retry);
    expect(retry).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(retry.isConnected).toBe(false);
    expect(searchRequests()).toHaveLength(3);
    expect(searchStatus()).toBe('loading');
    expect(screen.getByRole('status', { name: 'Search results status' }).textContent).toBe('Search results: Loading.');
    const region = screen.getByRole('region', { name: 'Search results resource' });
    expect(region).toHaveFocus();

    await act(async () => { held.resolve(jsonResp(searchBody('drift', [EZRI]))); });
    await waitFor(() => expect(searchStatus()).toBe('ready'));
    expect(screen.getByTestId('knowledge-search-count').textContent).toBe('1 result for “drift”.');
    expect(screen.queryByRole('status', { name: 'Search results status' })).toBeNull();
    expect(screen.getByRole('region', { name: 'Search results resource' })).toBe(region);
    expect(region).toHaveFocus();
  });

  it('results the filters remove all say "None of the 2 results match the filters." and not "No records matched"; the count line reads "0 of 2 results shown for “reactor”."', async () => {
    const user = userEvent.setup();
    overrides.search = () => jsonResp(searchBody('reactor', [EZRI, KIRA]));
    await openPanel();
    await runSearch(user, 'reactor');
    await waitFor(() => expect(searchStatus()).toBe('ready'));

    // Premise: both results are on screen before the filter, so the empty list below is the filter's doing.
    expect(searchRows()).toHaveLength(2);
    expect(screen.queryByTestId('knowledge-search-filtered-out')).toBeNull();
    await user.type(screen.getByLabelText('Author'), 'Nobody');
    expect(state().knowledgeBrowserFilters.author).toBe('Nobody');
    expect(searchRows()).toHaveLength(0);
    expect(screen.getByTestId('knowledge-search-filtered-out').textContent).toBe('None of the 2 results match the filters.');
    expect(screen.getByTestId('knowledge-search-count').textContent).toBe('0 of 2 results shown for “reactor”.');
    expect(screen.queryByText(/No records matched/)).toBeNull();
    expect(screen.queryByTestId('knowledge-search-empty')).toBeNull();
  });

  it('selecting a result (Enter on the focused row) opens the reader on its path and moves focus to the region named "Document resource" (the row unmounted with the list: 4.3, table row 6); the selection survives the List, Reader, Graph and Timeline views (knowledgeBrowserSelectedPath unchanged); on the List the selected result row and the selected list row carry aria-current="true" and no other row does', async () => {
    const user = userEvent.setup();
    browseList = [note(EZRI.path), note(KIRA.path)];
    overrides.search = () => jsonResp(searchBody('drift', [EZRI, KIRA]));
    const held = deferredResponse();
    overrides.document = () => held.promise;
    await openPanel();
    await runSearch(user, 'drift');
    await waitFor(() => expect(searchStatus()).toBe('ready'));
    const row = screen.getByTestId(`knowledge-search-row-${EZRI.path}`);
    expect(row.tagName).toBe('BUTTON');
    focus(row);
    expect(row).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(state().knowledgeBrowserSelectedPath).toBe(EZRI.path);
    expect(state().knowledgeBrowserView).toBe('reader');

    // Premise: the results and their focused row are gone and the document read is still held, so the focus below is the boundary's doing.
    expect(row.isConnected).toBe(false);
    expect(screen.getByRole('status', { name: 'Document status' }).textContent).toBe('Document: Loading.');
    const region = screen.getByRole('region', { name: 'Document resource' });
    expect(region).toHaveFocus();
    await act(async () => { held.resolve(jsonResp({ path: EZRI.path, frontmatter: {}, content: 'Body of the first' })); });
    expect(await screen.findByText('Body of the first')).toBeInTheDocument();
    expect(region).toHaveFocus();

    // The selection is the same in every view.
    for (const view of ['graph', 'timeline', 'reader', 'list']) {
      await user.click(tab(view));
      expect(state().knowledgeBrowserView).toBe(view);
      expect(state().knowledgeBrowserSelectedPath).toBe(EZRI.path);
    }

    // On the List with the search committed, only the selected result's row is marked; with the search cleared, only the selected list row.
    const marked = (): Array<string | null> => screen.getAllByTestId(/^knowledge-(search|list)-row-/)
      .filter(candidate => candidate.hasAttribute('aria-current')).map(candidate => candidate.getAttribute('data-testid'));
    expect(searchRows()).toHaveLength(2);
    expect(marked()).toEqual([`knowledge-search-row-${EZRI.path}`]);
    expect(screen.getByTestId(`knowledge-search-row-${EZRI.path}`)).toHaveAttribute('aria-current', 'true');
    await user.click(screen.getByRole('button', { name: 'Clear search' }));
    expect(state().knowledgeBrowserSearchQuery).toBeNull();
    expect(rowIds()).toEqual([`knowledge-list-row-${EZRI.path}`, `knowledge-list-row-${KIRA.path}`]);
    expect(marked()).toEqual([`knowledge-list-row-${EZRI.path}`]);
    expect(screen.getByTestId(`knowledge-list-row-${EZRI.path}`)).toHaveAttribute('aria-current', 'true');
    expect(state().knowledgeBrowserSelectedPath).toBe(EZRI.path);
  });

  it(`the view note: in Graph and Timeline, with a filter set or a search committed, "Filters and search do not change the Graph or the Timeline." is shown, also while the read is disabled (it sits above the status, outside the boundary); it is absent in List and Reader and when nothing is set; the Graph's empty copy is "No graph data." and never mentions filters`, async () => {
    const user = userEvent.setup();
    overrides.graph = () => jsonResp(DISABLED, 503);
    await openPanel();
    const graphStatus = () => screen.getByRole('status', { name: 'Graph status' });
    const disabled = 'Graph: Disabled. Review configuration with the operator.';

    // Nothing set: the Graph is on screen with its own status, so the note's absence is the empty filter set's doing.
    await user.click(tab('graph'));
    await waitFor(() => expect(graphStatus().textContent).toBe(disabled));
    expect(tab('graph')).toHaveAttribute('aria-pressed', 'true');
    expect(viewNote()).toBeNull();
    await user.click(tab('timeline'));
    expect(tab('timeline')).toHaveAttribute('aria-pressed', 'true');
    expect(viewNote()).toBeNull();

    // A client-side filter set: the note is above the Graph's status and outside its boundary, and the status is unchanged.
    await user.click(tab('graph'));
    const author = screen.getByLabelText('Author');
    await user.type(author, 'Kira');
    expect(state().knowledgeBrowserFilters.author).toBe('Kira');
    await waitFor(() => expect(graphStatus().textContent).toBe(disabled));
    const graphNote = viewNote();
    expect(graphNote).not.toBeNull();
    expect(graphNote?.textContent).toBe(W7);
    expect(graphNote).not.toHaveAttribute('role');
    const graphRegion = screen.getByRole('region', { name: 'Graph resource' });
    expect(graphRegion).not.toContainElement(graphNote);
    expect(graphNote?.compareDocumentPosition(graphRegion)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);

    await user.click(tab('timeline'));
    expect(viewNote()?.textContent).toBe(W7);
    await user.click(tab('list'));
    expect(state().knowledgeBrowserView).toBe('list');
    expect(viewNote()).toBeNull();
    await user.click(tab('reader'));
    expect(state().knowledgeBrowserView).toBe('reader');
    expect(viewNote()).toBeNull();

    // The filter cleared: nothing is set again. A directory alone counts as set.
    await user.clear(author);
    expect(state().knowledgeBrowserFilters.author).toBe('');
    await user.click(tab('graph'));
    expect(viewNote()).toBeNull();
    const directory = screen.getByTestId('filter-dir-captains-log');
    await user.click(directory);
    expect(state().knowledgeBrowserFilters.directory).toBe('captains-log');
    expect(viewNote()?.textContent).toBe(W7);
    await user.click(directory);
    expect(state().knowledgeBrowserFilters.directory).toBe('');
    expect(viewNote()).toBeNull();

    // A committed search with no filter set: List first (the search shows there), then Graph and Timeline carry the note.
    act(() => { state().setKnowledgeBrowserQuery('reactor'); });
    await act(async () => { await state().runKnowledgeSearch(); });
    expect(state().knowledgeBrowserSearchQuery).toBe('reactor');
    expect(state().knowledgeBrowserView).toBe('list');
    expect(viewNote()).toBeNull();
    await user.click(tab('graph'));
    expect(viewNote()?.textContent).toBe(W7);
    await user.click(tab('timeline'));
    expect(viewNote()?.textContent).toBe(W7);

    // The Graph's own empty copy, from the real view (the panel renders the mock): no claim that filters change it.
    cleanup();
    const { default: RecordsGraphView } = await vi.importActual<typeof import('../components/knowledge/RecordsGraphView')>('../components/knowledge/RecordsGraphView');
    render(<RecordsGraphView />);
    expect(screen.getByTestId('knowledge-graph-empty').textContent).toBe('No graph data.');
    expect(screen.queryByText(/filter/i)).toBeNull();
  });

  it(`the migrated status view: a resource not yet requested shows no status text (no "Not requested."); an empty browse shows the list's own "No entries match the current filters" and no "No results."; a loading, unavailable, disabled and unauthorized Graph read "Graph: Loading.", "Graph: Unavailable. Retry the request.", "Graph: Disabled. Review configuration with the operator." and "Graph: Access denied. Request appropriate access.", with Retry only for the unavailable one`, async () => {
    const user = userEvent.setup();
    const held = deferredResponse();
    const retried = deferredResponse();
    const graphAnswers = [() => held.promise, () => retried.promise, () => jsonResp({ detail: 'denied' }, 403)];
    overrides.graph = () => graphAnswers.shift()?.();
    stubRecords();

    // Not yet requested: Knowledge is open and no read has started.
    act(() => { useStore.setState({ knowledgeBrowserOpen: true }); });
    render(<KnowledgeBrowserPanel />);
    expect(state().knowledgeBrowserResources.browse.status).toBe('idle');
    expect(screen.getByRole('region', { name: 'Browse resource' }).textContent).toBe('');
    expect(screen.queryByText('Not requested.')).toBeNull();
    expect(screen.queryByRole('status')).toBeNull();

    // An answered empty browse: the list's own copy, and no status of the shared view's "No results.".
    act(() => { void state().refreshKnowledgeBrowser(); });
    await waitFor(() => expect(state().knowledgeBrowserResources.browse.status).toBe('empty'));
    expect(screen.getByTestId('knowledge-list-empty').textContent).toBe('No entries match the current filters');
    expect(screen.queryByText('No results.')).toBeNull();
    expect(screen.queryByRole('status')).toBeNull();

    // The Graph read is held, then answered by each failure in turn; only the unavailable one offers Retry.
    await user.click(tab('graph'));
    const status = () => screen.getByRole('status', { name: 'Graph status' });
    const retry = () => screen.queryByRole('button', { name: 'Retry Graph' });
    expect(state().knowledgeBrowserResources.graph.status).toBe('loading');
    expect(status().textContent).toBe('Graph: Loading.');
    expect(retry()).toBeNull();

    await act(async () => { held.resolve(jsonResp({ error: 'down' }, 503)); });
    await waitFor(() => expect(state().knowledgeBrowserResources.graph.status).toBe('unavailable'));
    expect(status().textContent).toBe('Graph: Unavailable. Retry the request.');
    expect(retry()).not.toBeNull();

    // The Retry press (4.3, table row 8): the button unmounts when the read starts, and focus is on the boundary's region while the
    // retried read is held and after it lands.
    const retryButton = retry();
    expect(retryButton).not.toBeNull();
    focus(retryButton as HTMLElement);
    expect(retryButton).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(retryButton?.isConnected).toBe(false);
    expect(state().knowledgeBrowserResources.graph.status).toBe('loading');
    expect(status().textContent).toBe('Graph: Loading.');
    const graphRegion = screen.getByRole('region', { name: 'Graph resource' });
    expect(graphRegion).toHaveFocus();
    await act(async () => { retried.resolve(jsonResp(DISABLED, 503)); });
    await waitFor(() => expect(state().knowledgeBrowserResources.graph.status).toBe('disabled'));
    expect(status().textContent).toBe('Graph: Disabled. Review configuration with the operator.');
    expect(retry()).toBeNull();
    expect(screen.getByRole('region', { name: 'Graph resource' })).toBe(graphRegion);
    expect(graphRegion).toHaveFocus();

    await act(async () => { await state().retryKnowledgeResource('graph'); });
    expect(state().knowledgeBrowserResources.graph.status).toBe('unauthorized');
    expect(status().textContent).toBe('Graph: Access denied. Request appropriate access.');
    expect(retry()).toBeNull();
  });

  it('the four view tabs are buttons with aria-pressed: the pressed one follows the view; Enter and Space on a focused tab switch the view and leave focus on the tab pressed, including READER with a note selected, which mounts the Document boundary while the tab holds focus (4.3, table row 7); the ids knowledge-tab-list, -reader, -graph and -timeline are kept and all four stay inside the header', async () => {
    const user = userEvent.setup();
    browseList = [note('x.md')];
    await openPanel();
    const views = ['list', 'reader', 'graph', 'timeline'];
    const header = screen.getByTestId('knowledge-browser-panel').firstElementChild as HTMLElement;
    for (const view of views) {
      expect(tab(view).tagName).toBe('BUTTON');
      expect(header).toContainElement(tab(view));
    }
    const pressed = () => views.filter(view => tab(view).getAttribute('aria-pressed') === 'true');
    expect(pressed()).toEqual(['list']);

    // Each press is made on the focused tab, and the tab is the same node holding focus afterwards.
    const press = async (view: string, key: string): Promise<void> => {
      const target = tab(view);
      focus(target);
      expect(target).toHaveFocus();
      await user.keyboard(key);
      expect(state().knowledgeBrowserView).toBe(view);
      expect(pressed()).toEqual([view]);
      expect(tab(view)).toBe(target);
      expect(target).toHaveFocus();
    };
    await press('graph', '{Enter}');
    await press('timeline', ' ');
    await press('list', '{Enter}');
    await press('reader', ' ');

    // READER with a note selected: the Document boundary is not on screen until the press, and it mounts while the tab holds focus.
    await act(async () => { await state().selectKnowledgeBrowserEntry('x.md'); });
    await press('list', '{Enter}');
    expect(state().knowledgeBrowserSelectedPath).toBe('x.md');
    expect(screen.queryByRole('region', { name: 'Document resource' })).toBeNull();
    await press('reader', '{Enter}');
    const region = screen.getByRole('region', { name: 'Document resource' });
    expect(region).not.toHaveFocus();
    expect(tab('reader')).toHaveFocus();
  });

  it('the list rows are buttons: Enter on a focused row selects it and moves focus to the region named "Document resource", while the document read is held (as 6.4-4 holds an answer) and after it lands (the row unmounted with the list: 4.3, table row 6); in the notebooks scope the rows are newest first by updated, else created; in the Records scope they keep the server\'s order', async () => {
    const user = userEvent.setup();
    const row = (name: string) => `knowledge-list-row-notebooks/${name}.md`;
    browseList = [
      note('notebooks/a.md', { updated: '2026-12-01T08:00:00Z' }),
      note('notebooks/b.md', { updated: '2026-12-03T08:00:00Z' }),
      note('notebooks/c.md', { created: '2026-12-02T08:00:00Z' }),
    ];
    const held = deferredResponse();
    overrides.document = () => held.promise;
    await openPanel();

    // The Records scope keeps the server's order (a, b, c: not the newest-first order, which is b, c, a).
    expect(state().knowledgeBrowserFilters.directory).toBe('');
    expect(rowIds()).toEqual([row('a'), row('b'), row('c')]);

    // The notebooks scope orders by updated, else created, newest first.
    await user.click(screen.getByTestId('filter-dir-notebooks'));
    await waitFor(() => expect(rowIds()).toEqual([row('b'), row('c'), row('a')]));

    // Each row is a button; Enter on the focused row selects it.
    const target = screen.getByTestId(row('b'));
    expect(target.tagName).toBe('BUTTON');
    expect(screen.getByRole('button', { name: /notebooks\/b\.md/ })).toBe(target);
    focus(target);
    expect(target).toHaveFocus();
    await user.keyboard('{Enter}');
    expect(state().knowledgeBrowserSelectedPath).toBe('notebooks/b.md');
    // Premise: the list and its focused row are gone and the document read is still held, so the focus below is the boundary's doing.
    expect(target.isConnected).toBe(false);
    expect(screen.getByRole('status', { name: 'Document status' }).textContent).toBe('Document: Loading.');
    const region = screen.getByRole('region', { name: 'Document resource' });
    expect(region).toHaveFocus();

    await act(async () => { held.resolve(jsonResp({ path: 'notebooks/b.md', frontmatter: {}, content: 'Body of b' })); });
    expect(await screen.findByText('Body of b')).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Document resource' })).toBe(region);
    expect(region).toHaveFocus();

    // Back on the List, only the selected row is marked.
    await user.click(tab('list'));
    const marked = screen.getAllByTestId(/^knowledge-list-row-/).filter(candidate => candidate.hasAttribute('aria-current'));
    expect(marked.map(candidate => candidate.getAttribute('data-testid'))).toEqual([row('b')]);
    expect(marked[0]).toHaveAttribute('aria-current', 'true');
  });

  it('in a directory that is not notebooks the list keeps the server order: the captains-log rows are not put newest first', async () => {
    const user = userEvent.setup();
    const log = (name: string) => `knowledge-list-row-captains-log/${name}.md`;
    browseList = [
      note('captains-log/a.md', { updated: '2026-12-01T08:00:00Z' }),
      note('captains-log/b.md', { updated: '2026-12-03T08:00:00Z' }),
      note('captains-log/c.md', { updated: '2026-12-02T08:00:00Z' }),
    ];
    await openPanel();

    // Premise: the chip is pressed and the list was asked again for the directory; the server's order (a, b, c) is not newest first (b, c, a).
    await user.click(screen.getByTestId('filter-dir-captains-log'));
    expect(state().knowledgeBrowserFilters.directory).toBe('captains-log');
    await waitFor(() => expect(requests).toContain('/api/records/browse?directory=captains-log'));
    await waitFor(() => expect(state().knowledgeBrowserResources.browse.status).toBe('ready'));
    expect(rowIds()).toEqual([log('a'), log('b'), log('c')]);
  });

  it('the count line sits in a plain aria-live element, and the page has no status role while the results are ready', async () => {
    const user = userEvent.setup();
    overrides.search = () => jsonResp(searchBody('reactor', [EZRI, KIRA]));
    await openPanel();
    await runSearch(user, 'reactor');
    await waitFor(() => expect(searchStatus()).toBe('ready'));

    // Premise: the count line is on screen inside the live region.
    expect(screen.getByTestId('knowledge-search-count').parentElement).toHaveAttribute('aria-live', 'polite');
    expect(screen.queryByRole('status')).toBeNull();
  });

  it('the filtered-out sentence shows only when the filters leave none of the returned results: absent at 1 of 2, present at 0 of 2', async () => {
    const user = userEvent.setup();
    overrides.search = () => jsonResp(searchBody('reactor', [EZRI, KIRA]));
    await openPanel();
    await runSearch(user, 'reactor');
    await waitFor(() => expect(searchStatus()).toBe('ready'));
    const author = screen.getByLabelText('Author');
    const filteredOut = () => screen.queryByTestId('knowledge-search-filtered-out');

    // Premise: the filter narrowed the answer to one of the two results, which are the count and the one row on screen.
    await user.type(author, 'Ezri');
    expect(screen.getByTestId('knowledge-search-count').textContent).toBe('1 of 2 results shown for “reactor”.');
    expect(searchRows()).toHaveLength(1);
    expect(filteredOut()).toBeNull();

    await user.clear(author);
    await user.type(author, 'Nobody');
    expect(searchRows()).toHaveLength(0);
    expect(filteredOut()?.textContent).toBe('None of the 2 results match the filters.');
  });

  it('a result with no classification shows ship as its class badge', async () => {
    const user = userEvent.setup();
    const plain = hit('notebooks/ezri/plain.md', 'Ezri', { frontmatter: { author: 'Ezri', created: '2026-12-10T10:00:00+00:00' } });
    overrides.search = () => jsonResp(searchBody('reactor', [plain]));
    await openPanel();
    await runSearch(user, 'reactor');
    await waitFor(() => expect(searchStatus()).toBe('ready'));

    const row = screen.getByTestId(`knowledge-search-row-${plain.path}`);
    expect(plain.frontmatter.classification).toBeUndefined();
    expect(within(row).getByText('ship')).toBeInTheDocument();
  });

  it('the created date of a result shows as the day alone, cut from a full timestamp', async () => {
    const user = userEvent.setup();
    const stamped = hit('notebooks/ezri/stamped.md', 'Ezri', { frontmatter: { author: 'Ezri', classification: 'private', created: '2026-12-10T08:15:00Z' } });
    overrides.search = () => jsonResp(searchBody('reactor', [stamped]));
    await openPanel();
    await runSearch(user, 'reactor');
    await waitFor(() => expect(searchStatus()).toBe('ready'));

    const row = screen.getByTestId(`knowledge-search-row-${stamped.path}`);
    expect(stamped.frontmatter.created).toBe('2026-12-10T08:15:00Z');
    expect(within(row).getByText('2026-12-10')).toBeInTheDocument();
  });

  it('a boundary other than the Document one does not take focus that has fallen to the page when it mounts: switching to Graph with focus on the body leaves it there', async () => {
    await openPanel();
    act(() => { (document.activeElement as HTMLElement | null)?.blur(); });

    // Premise: focus has fallen to the page and the Graph boundary is not mounted until the switch.
    expect(document.body).toHaveFocus();
    expect(screen.queryByRole('region', { name: 'Graph resource' })).toBeNull();
    act(() => { state().setKnowledgeBrowserView('graph'); });
    await screen.findByRole('region', { name: 'Graph resource' });
    expect(document.body).toHaveFocus();
  });

  it('the view tabs are the first four buttons of the header, in the order LIST, READER, GRAPH, TIMELINE', async () => {
    await openPanel();
    const header = screen.getByTestId('knowledge-browser-panel').firstElementChild as HTMLElement;
    const firstFour = Array.from(header.querySelectorAll('button')).slice(0, 4);

    // Premise: all four tab buttons are in the header.
    for (const view of ['list', 'reader', 'graph', 'timeline']) expect(header).toContainElement(tab(view));
    expect(firstFour.map(button => button.getAttribute('data-testid'))).toEqual(['knowledge-tab-list', 'knowledge-tab-reader', 'knowledge-tab-graph', 'knowledge-tab-timeline']);
    expect(firstFour.map(button => button.textContent)).toEqual(['LIST', 'READER', 'GRAPH', 'TIMELINE']);
  });

  it('each boundary region is a programmatic focus target: the Browse, Search results and Document regions have tabindex -1 and the data-hxi-focus attribute', async () => {
    const user = userEvent.setup();
    browseList = [note(EZRI.path)];
    overrides.search = () => jsonResp(searchBody('reactor', [EZRI]));
    await openPanel();
    const expectFocusTarget = (region: HTMLElement): void => {
      expect(region).toHaveAttribute('tabindex', '-1');
      expect(region).toHaveAttribute('data-hxi-focus', '');
    };

    expectFocusTarget(screen.getByRole('region', { name: 'Browse resource' }));
    await runSearch(user, 'reactor');
    await waitFor(() => expect(searchStatus()).toBe('ready'));
    expectFocusTarget(screen.getByRole('region', { name: 'Search results resource' }));
    await user.click(screen.getByTestId(`knowledge-search-row-${EZRI.path}`));
    expectFocusTarget(await screen.findByRole('region', { name: 'Document resource' }));
  });

  it('the "loading…" overlay shows while a read is pending and only then: present with the store flag set while a search answer is held, absent before the search and after the answer lands', async () => {
    const user = userEvent.setup();
    const held = deferredResponse();
    overrides.search = () => held.promise;
    await openPanel();

    // Premise: no read is pending before the search, so the flag is false and the overlay is not shown.
    expect(state().knowledgeBrowserLoading).toBe(false);
    expect(screen.queryByTestId('knowledge-loading')).toBeNull();

    await runSearch(user, 'reactor');
    await waitFor(() => expect(state().knowledgeBrowserLoading).toBe(true));
    expect(searchStatus()).toBe('loading');
    expect(screen.getByTestId('knowledge-loading').textContent).toBe('loading…');

    await act(async () => { held.resolve(jsonResp(searchBody('reactor', [EZRI]))); });
    await waitFor(() => expect(state().knowledgeBrowserLoading).toBe(false));
    expect(searchStatus()).toBe('ready');
    expect(screen.queryByTestId('knowledge-loading')).toBeNull();
  });

  it('the Backlinks boundary and its column exist only for the Reader with a note selected: with the Reader shown and no note selected there is no region named "Backlinks resource", and with a note selected there is', async () => {
    await openPanel();
    act(() => { state().setKnowledgeBrowserView('reader'); });

    // Premise: the Reader is shown with no note selected.
    expect(state().knowledgeBrowserView).toBe('reader');
    expect(state().knowledgeBrowserSelectedPath).toBeNull();
    expect(tab('reader')).toHaveAttribute('aria-pressed', 'true');
    expect(screen.queryByRole('region', { name: 'Backlinks resource' })).toBeNull();

    await act(async () => { await state().selectKnowledgeBrowserEntry(EZRI.path); });
    expect(state().knowledgeBrowserSelectedPath).toBe(EZRI.path);
    expect(await screen.findByRole('region', { name: 'Backlinks resource' })).toBeInTheDocument();
  });

  it('a healthy panel shows no "Degraded" banner: with a Browse and a Search read answered ok and none failed, the banner named "Knowledge partial results" is absent', async () => {
    const user = userEvent.setup();
    browseList = [note(EZRI.path)];
    overrides.search = () => jsonResp(searchBody('reactor', [EZRI]));
    await openPanel();
    await runSearch(user, 'reactor');
    await waitFor(() => expect(searchStatus()).toBe('ready'));

    // Premise: some read is answered (ready or empty) and none is disabled, unauthorized, unavailable or failed.
    const statuses = Object.values(state().knowledgeBrowserResources).map(resource => resource.status);
    expect(statuses.some(status => status === 'ready' || status === 'empty')).toBe(true);
    expect(statuses.filter(status => ['disabled', 'unauthorized', 'unavailable', 'failed'].includes(status))).toEqual([]);
    expect(screen.queryByLabelText('Knowledge partial results')).toBeNull();
    expect(screen.queryByText(/Degraded/)).toBeNull();
  });
});
