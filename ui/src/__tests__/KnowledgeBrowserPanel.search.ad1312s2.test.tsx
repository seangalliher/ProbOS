/**
 * AD-1312 S2 (M2a): the Knowledge panel's boundary, view tabs and list rows. The real KnowledgeBrowserPanel over the real store;
 * the graph view (react-force-graph-3d) is mocked as Ad562KnowledgeBrowserPanel.test.tsx mocks it, and `fetch` answers through a
 * route table keyed by pathname, as that file's does, with the search route added. Each focus case asserts its premise (the
 * pressed element left the page, an answer is held, the tab was pressed while the Document boundary mounted) before it asserts
 * where focus ends. The store is put back before and after every case, and a read a case left held is aborted by the close.
 */
import { act, cleanup, render, screen, waitFor } from '@testing-library/react';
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
import type { KnowledgeBrowserEntry } from '../components/knowledge/types';

type Answer = Response | Promise<Response>;
type Deferred = { promise: Promise<Response>; resolve: (response: Response) => void };

const W7 = 'Filters and search do not change the Graph or the Timeline.';
const DISABLED = { error: 'off', availability: { state: 'disabled', code: 'knowledge_disabled', message: 'Disabled by configuration', retryable: false } };

const jsonResp = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

function deferredResponse(): Deferred {
  let resolve!: (response: Response) => void;
  const promise = new Promise<Response>(complete => { resolve = complete; });
  return { promise, resolve };
}

const note = (path: string, frontmatter: KnowledgeBrowserEntry['frontmatter'] = {}): KnowledgeBrowserEntry => ({ path, frontmatter });

// The list the browse route returns, and the answers a case puts in place of a route's default (a held promise, a status).
let browseList: KnowledgeBrowserEntry[] = [];
let overrides: Partial<Record<KnowledgeResource, () => Answer | undefined>> = {};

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
    const url = new URL(String(input), 'http://localhost');
    const resource = routeResource(url);
    return (await overrides[resource]?.()) ?? jsonResp(defaultBody(resource, url));
  });
}

function reset(): void {
  browseList = [];
  overrides = {};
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

async function openPanel(): Promise<void> {
  stubRecords();
  await act(async () => { await state().openKnowledgeBrowser(); });
  render(<KnowledgeBrowserPanel />);
}

beforeEach(() => { vi.restoreAllMocks(); reset(); });
afterEach(() => { cleanup(); reset(); vi.restoreAllMocks(); });

describe('the Knowledge panel boundary, tabs and rows (AD-1312 S2)', () => {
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
});
