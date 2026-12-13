/**
 * AD-1312 S2 (M3): Notebooks as a scope of the Knowledge panel. The real KnowledgeBrowserPanel over the real store, opened with
 * openNotebooks(); the graph view (react-force-graph-3d) is mocked as Ad562KnowledgeBrowserPanel.test.tsx mocks it, and `fetch`
 * answers through a route table keyed by pathname, with the browse route narrowing its list by author and directory as the
 * server's does. The properties are those of the Notebooks panel this one replaced (NotebooksPanel.test.tsx, deleted with it).
 * The store is put back before and after every case.
 */
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../components/knowledge/RecordsGraphView', () => ({
  default: () => <div data-testid="mock-records-graph-view" />,
}));

import KnowledgeBrowserPanel from '../components/KnowledgeBrowserPanel';
import { classColor } from '../components/knowledge/colors';
import { DEFAULT_KNOWLEDGE_BROWSER_FILTERS } from '../components/knowledge/types';
import type { KnowledgeBrowserEntry, KnowledgeSearchResult } from '../components/knowledge/types';
import { useStore } from '../store/useStore';
import type { KnowledgeResource } from '../store/useStore';

type Answer = Response | Promise<Response> | undefined;
type User = ReturnType<typeof userEvent.setup>;

const W9 = 'Counted over all the notes the ship lists in this directory for these filters, whatever you searched for and however many rows the list shows. Press an author again to show everyone.';
const DISABLED = { error: 'off', availability: { state: 'disabled', code: 'knowledge_disabled', message: 'Disabled by configuration', retryable: false } };
const NOTE_PROSE = 'The array drifts on cold starts.';
const NOTE_BODY = `# Reactor drift\n\n${NOTE_PROSE}`;

const jsonResp = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

// Three notes by two authors, in the server's order (by path); b was written first and updated last, so it leads the newest-first list.
const NOTE_A: KnowledgeBrowserEntry = {
  path: 'notebooks/ezri/a.md',
  frontmatter: { author: 'Ezri', department: 'science', classification: 'private', created: '2026-12-08T09:00:00+00:00', updated: '2026-12-09T09:00:00+00:00' },
};
const NOTE_B: KnowledgeBrowserEntry = {
  path: 'notebooks/ezri/b.md',
  frontmatter: { author: 'Ezri', department: 'science', classification: 'ship', created: '2026-12-05T08:00:00+00:00', updated: '2026-12-11T15:00:00+00:00' },
};
const NOTE_C: KnowledgeBrowserEntry = {
  path: 'notebooks/kira/c.md',
  frontmatter: { author: 'Kira', department: 'engineering', classification: 'department', created: '2026-12-10T12:00:00+00:00' },
};
const NOTEBOOKS = [NOTE_A, NOTE_B, NOTE_C];
const rowId = (entry: KnowledgeBrowserEntry): string => `knowledge-list-row-${entry.path}`;

const hit = (path: string, author: string): KnowledgeSearchResult => ({
  path, frontmatter: { author, classification: 'private', created: '2026-12-10T10:00:00+00:00' }, score: 0.5, snippet: 'a short snippet', content_chars: 15,
});

// The list the browse route holds, the results the search route returns, and the answers a case puts in place of a route's default.
let browseList: KnowledgeBrowserEntry[] = [];
let searchResults: KnowledgeSearchResult[] = [];
let overrides: Partial<Record<KnowledgeResource, (url: URL) => Answer>> = {};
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
    case 'browse': {
      const author = url.searchParams.get('author');
      const directory = url.searchParams.get('directory');
      const documents = browseList.filter(entry => (!author || entry.frontmatter.author === author) && (!directory || entry.path.startsWith(`${directory}/`)));
      return { documents, count: documents.length, filters_applied: {} };
    }
    case 'graph': return { nodes: [], edges: [], generated_at: 1, node_count: 0, edge_count: 0 };
    case 'timeline': return { buckets: [], total: 0, bucket: 'day' };
    case 'document': return { path, frontmatter: NOTEBOOKS.find(entry => entry.path === path)?.frontmatter ?? {}, content: NOTE_BODY };
    case 'backlinks': return { path, references: [], referenced_by: [], suggested: [] };
    case 'search': return { query: url.searchParams.get('q') ?? '', results: searchResults, count: searchResults.length };
  }
}

function stubRecords(): void {
  vi.spyOn(global, 'fetch').mockImplementation(async input => {
    requests.push(String(input));
    const url = new URL(String(input), 'http://localhost');
    const resource = routeResource(url);
    return (await overrides[resource]?.(url)) ?? jsonResp(defaultBody(resource, url));
  });
}

function reset(): void {
  browseList = [];
  searchResults = [];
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
const rowIds = (): Array<string | null> => screen.queryAllByTestId(/^knowledge-list-row-/).map(row => row.getAttribute('data-testid'));
const authorsGroup = (): HTMLElement => screen.getByRole('group', { name: 'Authors' });
const authorNames = (): Array<string | null> => within(authorsGroup()).getAllByRole('button').map(button => button.textContent);
const browseRequests = (): string[] => requests.filter(url => url.startsWith('/api/records/browse'));
const searchRequests = (): string[] => requests.filter(url => url.startsWith('/api/records/search'));

// The colour as the DOM reads it back, so that the comparison does not depend on how a hex value is written.
const asStyleColor = (value: string): string => {
  const probe = document.createElement('span');
  probe.style.color = value;
  return probe.style.color;
};

// Types the text into the Search field (replacing the draft) and presses Enter in it.
async function runSearch(user: User, text: string): Promise<void> {
  const field = screen.getByRole('searchbox', { name: 'Search' });
  await user.clear(field);
  await user.type(field, `${text}{Enter}`);
}

const reopen = (): Promise<void> => act(async () => { await state().openNotebooks(); });

async function openNotebooksPanel(): Promise<void> {
  stubRecords();
  render(<KnowledgeBrowserPanel />);
  await reopen();
}

beforeEach(() => { vi.restoreAllMocks(); reset(); });
afterEach(() => { cleanup(); vi.restoreAllMocks(); reset(); });

describe('Notebooks in the Knowledge panel (AD-1312 S2)', () => {
  it('Notebooks opens Knowledge on the notebooks: the notebooks chip is pressed, the list shows three notes by two authors newest first, the Authors group reads "Ezri, 2 notes" and "Kira, 1 note", and no element has the test id notebooks-panel', async () => {
    browseList = NOTEBOOKS;

    await openNotebooksPanel();

    expect(screen.getByTestId('knowledge-browser-panel')).toBeInTheDocument();
    expect(screen.getByTestId('filter-dir-notebooks')).toHaveAttribute('aria-pressed', 'true');
    expect(rowIds()).toEqual([rowId(NOTE_B), rowId(NOTE_C), rowId(NOTE_A)]);
    expect(authorNames()).toEqual(['Ezri, 2 notes', 'Kira, 1 note']);
    expect(screen.queryByTestId('notebooks-panel')).toBeNull();
  });

  it(`an author press narrows the list: the request is /api/records/browse?author=Ezri&directory=notebooks, the list shows only Ezri's notes newest first, and "Ezri, 2 notes" is pressed`, async () => {
    browseList = NOTEBOOKS;
    await openNotebooksPanel();
    const user = userEvent.setup();
    requests = [];

    await user.click(screen.getByRole('button', { name: 'Ezri, 2 notes' }));

    await waitFor(() => expect(rowIds()).toEqual([rowId(NOTE_B), rowId(NOTE_A)]));
    expect(browseRequests()).toEqual(['/api/records/browse?author=Ezri&directory=notebooks']);
    expect(await screen.findByRole('button', { name: 'Ezri, 2 notes' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.queryByRole('button', { name: 'Kira, 1 note' })).toBeNull();
  });

  it(`a note opens in the Records reader: its markdown heading renders as a heading element and not as a literal "#", its frontmatter line shows author, department, class and the dates, and the list's class badge for a "private" note has the colour classColor gives "private"`, async () => {
    browseList = NOTEBOOKS;
    await openNotebooksPanel();
    const user = userEvent.setup();

    const row = screen.getByTestId(rowId(NOTE_A));
    const badge = within(row).getByTestId('row-class-badge');
    expect(badge).toHaveTextContent('private');
    expect(asStyleColor(classColor('private'))).not.toBe(asStyleColor(classColor('ship')));
    expect(badge.style.color).toBe(asStyleColor(classColor('private')));
    await user.click(row);

    const reader = await screen.findByTestId('knowledge-reader');
    expect(within(reader).getByRole('heading', { level: 2, name: 'Reactor drift' })).toBeInTheDocument();
    expect(reader).not.toHaveTextContent('# Reactor drift');
    expect(reader).toHaveTextContent(NOTE_PROSE);
    const frontmatter = within(reader).getByTestId('reader-frontmatter');
    expect(frontmatter).toHaveTextContent('author: @Ezri');
    expect(frontmatter).toHaveTextContent('dept: science');
    expect(frontmatter).toHaveTextContent('class: private');
    expect(frontmatter).toHaveTextContent('created: 2026-12-08T09:00:00+00:00');
    expect(frontmatter).toHaveTextContent('updated: 2026-12-09T09:00:00+00:00');
  });

  it('notebooks search asks /api/records/search?q=reactor&scope=ship&directory=notebooks, shows "2 results for “reactor”.", and drops a returned result whose path is "captains-log/2026-05-01.md" (the guard of BF-952 A1, kept); the answer holds one note by Ezri, one by Kira and the captains-log record, and the Authors group beside the results still reads "Ezri, 2 notes" and "Kira, 1 note" under the W9 sentence (it counts the browse list, not the results)', async () => {
    browseList = NOTEBOOKS;
    searchResults = [hit('notebooks/ezri/a.md', 'Ezri'), hit('notebooks/kira/c.md', 'Kira'), hit('captains-log/2026-05-01.md', 'Picard')];
    await openNotebooksPanel();
    const user = userEvent.setup();
    requests = [];

    await runSearch(user, 'reactor');

    expect(await screen.findByTestId('knowledge-search-count')).toHaveTextContent('2 results for “reactor”.');
    expect(searchRequests()).toEqual(['/api/records/search?q=reactor&scope=ship&directory=notebooks']);
    expect(screen.getByTestId('knowledge-search-row-notebooks/ezri/a.md')).toBeInTheDocument();
    expect(screen.getByTestId('knowledge-search-row-notebooks/kira/c.md')).toBeInTheDocument();
    expect(screen.queryByTestId('knowledge-search-row-captains-log/2026-05-01.md')).toBeNull();
    expect(authorNames()).toEqual(['Ezri, 2 notes', 'Kira, 1 note']);
    expect(authorsGroup()).toHaveAccessibleDescription(W9);
  });

  it(`Clear search returns to the notebooks list: the committed query is null, the draft is empty and the chosen author's list shows again`, async () => {
    browseList = NOTEBOOKS;
    searchResults = [hit('notebooks/ezri/b.md', 'Ezri')];
    await openNotebooksPanel();
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: 'Ezri, 2 notes' }));
    await waitFor(() => expect(rowIds()).toEqual([rowId(NOTE_B), rowId(NOTE_A)]));
    expect(state().knowledgeBrowserFilters.author).toBe('Ezri');
    await runSearch(user, 'reactor');
    await screen.findByTestId('knowledge-search-count');
    expect(state().knowledgeBrowserSearchQuery).toBe('reactor');
    expect(rowIds()).toEqual([]);

    await user.click(screen.getByRole('button', { name: 'Clear search' }));

    expect(state().knowledgeBrowserSearchQuery).toBeNull();
    expect(state().knowledgeBrowserQuery).toBe('');
    expect(screen.getByTestId('knowledge-search-input')).toHaveValue('');
    expect(screen.queryByTestId('knowledge-search-count')).toBeNull();
    await waitFor(() => expect(rowIds()).toEqual([rowId(NOTE_B), rowId(NOTE_A)]));
    expect(state().knowledgeBrowserFilters.author).toBe('Ezri');
    expect(await screen.findByRole('button', { name: 'Ezri, 2 notes' })).toHaveAttribute('aria-pressed', 'true');
  });

  it('a notebooks read that cannot be made says so: a 503 on /api/records/browse?directory=notebooks reads "Browse: Unavailable. Retry the request." with "Retry Browse", with no Authors group and neither "No notebooks yet." nor "No entries match the current filters"; a 503 whose body carries availability state "disabled" reads "Browse: Disabled. Review configuration with the operator." with no Retry; after Retry succeeds the notes and the authors show; an answered empty list shows "No entries match the current filters" and no status', async () => {
    browseList = NOTEBOOKS;
    overrides.browse = url => (url.searchParams.get('directory') === 'notebooks' ? jsonResp({ error: 'unavailable' }, 503) : undefined);
    await openNotebooksPanel();
    const user = userEvent.setup();

    expect(screen.getByRole('status', { name: 'Browse status' })).toHaveTextContent('Browse: Unavailable. Retry the request.');
    expect(screen.getByRole('button', { name: 'Retry Browse' })).toBeInTheDocument();
    expect(screen.queryByRole('group', { name: 'Authors' })).toBeNull();
    expect(screen.queryByText('No notebooks yet.')).toBeNull();
    expect(screen.queryByText(/No entries match the current filters/)).toBeNull();

    overrides = {};
    await user.click(screen.getByRole('button', { name: 'Retry Browse' }));
    await waitFor(() => expect(rowIds()).toEqual([rowId(NOTE_B), rowId(NOTE_C), rowId(NOTE_A)]));
    expect(authorNames()).toEqual(['Ezri, 2 notes', 'Kira, 1 note']);
    expect(screen.queryByRole('status')).toBeNull();

    overrides.browse = () => jsonResp(DISABLED, 503);
    await reopen();
    expect(screen.getByRole('status', { name: 'Browse status' })).toHaveTextContent('Browse: Disabled. Review configuration with the operator.');
    expect(screen.queryByRole('button', { name: 'Retry Browse' })).toBeNull();
    expect(screen.queryByRole('group', { name: 'Authors' })).toBeNull();

    overrides = {};
    browseList = [];
    await reopen();
    expect(screen.getByTestId('knowledge-list-empty')).toHaveTextContent('No entries match the current filters');
    expect(screen.queryByRole('status')).toBeNull();
    expect(screen.queryByRole('group', { name: 'Authors' })).toBeNull();
  });

  it('an author press whose read fails leaves focus on the Search field: the panel hands its field to the Authors group', async () => {
    browseList = NOTEBOOKS;
    overrides.browse = url => (url.searchParams.get('author') === 'Ezri' ? jsonResp({ error: 'unavailable' }, 503) : undefined);
    await openNotebooksPanel();
    const user = userEvent.setup();

    await user.click(screen.getByRole('button', { name: 'Ezri, 2 notes' }));

    // Premise: the author read failed, so the pressed button and the group are gone and the focus below is the group's doing.
    expect(await screen.findByRole('status', { name: 'Browse status' })).toHaveTextContent('Browse: Unavailable. Retry the request.');
    expect(state().knowledgeBrowserFilters.author).toBe('Ezri');
    expect(screen.queryByRole('group', { name: 'Authors' })).toBeNull();
    await waitFor(() => expect(screen.getByRole('searchbox', { name: 'Search' })).toHaveFocus());
  });

  it('Clear search leaves focus on the Search field: the panel hands its field to the search box', async () => {
    searchResults = [hit('notebooks/ezri/b.md', 'Ezri')];
    await openNotebooksPanel();
    const user = userEvent.setup();
    await runSearch(user, 'reactor');
    await screen.findByTestId('knowledge-search-count');

    // Premise: the search is committed and Clear search is on screen, which the press removes.
    expect(state().knowledgeBrowserSearchQuery).toBe('reactor');
    const clear = screen.getByRole('button', { name: 'Clear search' });
    await user.click(clear);

    expect(clear.isConnected).toBe(false);
    expect(state().knowledgeBrowserSearchQuery).toBeNull();
    expect(screen.getByRole('searchbox', { name: 'Search' })).toHaveFocus();
  });
});
