/**
 * AD-1312 S2 (M2a): the filter rail. The real FilterRail over the real store, with `fetch` stubbed through a route table (no
 * network). Each case asserts its premise (the lists a press empties were not empty, an answer is held, the group exists when
 * there are entries) before a focus or an absence means anything. The knowledge state is put back before and after every case,
 * and a read a case left held is aborted by the close.
 */
import { act, cleanup, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import FilterRail from '../FilterRail';
import { useStore } from '../../../store/useStore';
import { idleResource } from '../../../utils/resourceState';
import { DEFAULT_KNOWLEDGE_BROWSER_FILTERS } from '../types';
import type { KnowledgeBrowserEntry, KnowledgeSearch } from '../types';

type Answer = Response | Promise<Response>;
type Deferred = { promise: Promise<Response>; resolve: (response: Response) => void };

const W9 = 'Counted over all the notes the ship lists in this directory for these filters, whatever you searched for and however many rows the list shows. Press an author again to show everyone.';
const W10 = {
  Author: 'A callsign, matched exactly: capitalisation counts.',
  Department: 'Matches the whole department name, ignoring case.',
  Tags: 'Comma-separated. A record must hold every tag listed; case is ignored.',
  Since: 'Created on or after this date, as YYYY-MM-DD. A record with no created date is not excluded.',
  Until: 'Created on or before this date, as YYYY-MM-DD. A record with no created date is not excluded.',
} as const;
const TEST_IDS = { Author: 'filter-author', Department: 'filter-department', Tags: 'filter-tags', Since: 'filter-since', Until: 'filter-until' } as const;
const DIRECTORIES = ['captains-log', 'notebooks', 'duty-logs', 'convergence-reports', 'procedures', 'manuals'];
const CLASSIFICATIONS = ['private', 'department', 'ship', 'fleet'];

const jsonResp = (body: unknown, status = 200): Response => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

function deferredResponse(): Deferred {
  let resolve!: (response: Response) => void;
  const promise = new Promise<Response>(complete => { resolve = complete; });
  return { promise, resolve };
}

const entry = (path: string, author: string): KnowledgeBrowserEntry => ({ path, frontmatter: { author } });
const browseBody = (documents: KnowledgeBrowserEntry[]) => ({ documents, count: documents.length, filters_applied: {} });
const NOTES = [entry('notebooks/ezri/a.md', 'Ezri'), entry('notebooks/ezri/b.md', 'Ezri'), entry('notebooks/kira/c.md', 'Kira')];

// Each browse read takes the next prepared answer while any is left, then answers by its query string; graph and timeline answer empty.
const prepared: Array<() => Answer> = [];

function stubRecords(): void {
  vi.spyOn(global, 'fetch').mockImplementation(async input => {
    const url = new URL(String(input), 'http://localhost');
    switch (url.pathname) {
      case '/api/records/browse': return (prepared.shift()?.()) ?? jsonResp(browseBody(url.search === '?directory=notebooks' ? NOTES : []));
      case '/api/records/graph': return jsonResp({ nodes: [], edges: [], generated_at: 1, node_count: 0, edge_count: 0 });
      case '/api/records/timeline': return jsonResp({ buckets: [], total: 0, bucket: 'day' });
      default: throw new Error(`Unexpected knowledge request: ${String(input)}`);
    }
  });
}

function reset(): void {
  prepared.length = 0;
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

// The wrapper the contract describes (6.4): it renders the rail alone until a search box exists to share the Search field's ref.
function Rail() {
  return <FilterRail />;
}

const state = () => useStore.getState();
const authorsGroup = () => screen.queryByRole('group', { name: 'Authors' });
const focus = (element: HTMLElement): void => { act(() => { element.focus(); }); };
const setEntries = (entries: KnowledgeBrowserEntry[]): void => { act(() => { useStore.setState({ knowledgeBrowserEntries: entries }); }); };
const setDirectory = (directory: string): void => {
  act(() => { useStore.setState({ knowledgeBrowserFilters: { ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, directory } }); });
};
const buttonNames = (group: HTMLElement): Array<string | null> => within(group).getAllByRole('button').map(button => button.textContent);

async function openKnowledge(): Promise<void> {
  stubRecords();
  await act(async () => { await state().openKnowledgeBrowser(); });
}

beforeEach(() => { vi.restoreAllMocks(); reset(); });
afterEach(() => { cleanup(); reset(); vi.restoreAllMocks(); });

describe('the filter rail (AD-1312 S2)', () => {
  it('each of the five inputs is named by its visible label and described: getByLabelText "Author", "Department", "Tags", "Since" and "Until" each find one input; its aria-describedby text is its W10 sentence; typing "Kira" in Author sets knowledgeBrowserFilters.author to "Kira" and leaves focus on the field (each keystroke empties the lists, not the rail: 4.3, table row 2)', async () => {
    const user = userEvent.setup();
    render(<Rail />);

    for (const [label, sentence] of Object.entries(W10) as Array<[keyof typeof W10, string]>) {
      const input = screen.getByLabelText(label);
      expect(input.tagName).toBe('INPUT');
      expect(input).toBe(screen.getByTestId(TEST_IDS[label]));
      expect(input).not.toHaveAttribute('placeholder');
      const describedBy = input.getAttribute('aria-describedby');
      expect(describedBy).not.toBeNull();
      expect(document.getElementById(describedBy ?? '')?.textContent).toBe(sentence);
    }

    const author = screen.getByLabelText('Author');
    await user.click(author);
    expect(author).toHaveFocus();
    for (const key of 'Kira') {
      // Premise: there is a list for the keystroke to empty, so the focus that survives it is the rail's doing and not an empty store's.
      setEntries(NOTES);
      expect(state().knowledgeBrowserEntries).toHaveLength(3);
      await user.keyboard(key);
      expect(state().knowledgeBrowserEntries).toEqual([]);
      expect(screen.getByLabelText('Author')).toBe(author);
      expect(author).toHaveFocus();
    }
    expect(state().knowledgeBrowserFilters.author).toBe('Kira');
    expect(author).toHaveValue('Kira');
  });

  it('Directory and Classification are named groups of buttons with aria-pressed: getByRole("group", { name: "Directory" }) holds six buttons and "Classification" four; the pressed one follows the filter; pressing a chip sets the filter and pressing it again clears it; a focused chip is toggled by Enter and by Space and keeps focus: the same element is still document.activeElement after the press, also for the notebooks chip, whose press mounts the Authors group above it (4.3, table row 1)', async () => {
    const user = userEvent.setup();
    await openKnowledge();
    render(<Rail />);

    const directories = screen.getByRole('group', { name: 'Directory' });
    const classifications = screen.getByRole('group', { name: 'Classification' });
    const chips = [...within(directories).getAllByRole('button'), ...within(classifications).getAllByRole('button')];
    expect(within(directories).getAllByRole('button')).toHaveLength(6);
    expect(within(classifications).getAllByRole('button')).toHaveLength(4);
    for (const chip of chips) {
      expect(chip.tagName).toBe('BUTTON');
      expect(chip).toHaveAttribute('aria-pressed', 'false');
    }

    // Enter, with the read the press starts held: the press has emptied the lists and the chip is the same node, pressed, holding focus.
    const captainsLog = screen.getByTestId('filter-dir-captains-log');
    const held = deferredResponse();
    prepared.push(() => held.promise);
    setEntries(NOTES);
    focus(captainsLog);
    await user.keyboard('{Enter}');
    expect(state().knowledgeBrowserFilters.directory).toBe('captains-log');
    expect(state().knowledgeBrowserEntries).toEqual([]);
    expect(state().knowledgeBrowserResources.browse.status).toBe('loading');
    expect(captainsLog).toHaveAttribute('aria-pressed', 'true');
    expect(captainsLog).toHaveFocus();
    await act(async () => { held.resolve(jsonResp(browseBody([]))); });
    expect(screen.getByTestId('filter-dir-captains-log')).toBe(captainsLog);
    expect(captainsLog).toHaveFocus();

    // Space on the pressed chip clears the filter.
    await user.keyboard(' ');
    expect(state().knowledgeBrowserFilters.directory).toBe('');
    expect(captainsLog).toHaveAttribute('aria-pressed', 'false');
    expect(captainsLog).toHaveFocus();

    // A pointer press sets a classification and a second press clears it.
    const ship = screen.getByTestId('filter-class-ship');
    await user.click(ship);
    expect(state().knowledgeBrowserFilters.classification).toBe('ship');
    expect(ship).toHaveAttribute('aria-pressed', 'true');
    expect(ship).toHaveFocus();
    await user.click(ship);
    expect(state().knowledgeBrowserFilters.classification).toBe('');
    expect(ship).toHaveAttribute('aria-pressed', 'false');

    // The notebooks chip: the Authors group mounts above the chips once the read returns, and the chip is not remounted.
    const notebooks = screen.getByTestId('filter-dir-notebooks');
    const heldNotebooks = deferredResponse();
    prepared.push(() => heldNotebooks.promise);
    expect(authorsGroup()).toBeNull();
    setEntries(NOTES);
    focus(notebooks);
    await user.keyboard('{Enter}');
    expect(state().knowledgeBrowserFilters.directory).toBe('notebooks');
    expect(state().knowledgeBrowserEntries).toEqual([]);
    expect(authorsGroup()).toBeNull();
    expect(notebooks).toHaveAttribute('aria-pressed', 'true');
    expect(notebooks).toHaveFocus();
    await act(async () => { heldNotebooks.resolve(jsonResp(browseBody(NOTES))); });
    expect(authorsGroup()).not.toBeNull();
    expect(screen.getByTestId('filter-dir-notebooks')).toBe(notebooks);
    expect(notebooks).toHaveFocus();

    await user.keyboard(' ');
    expect(state().knowledgeBrowserFilters.directory).toBe('');
    expect(authorsGroup()).toBeNull();
    expect(notebooks).toHaveAttribute('aria-pressed', 'false');
    expect(notebooks).toHaveFocus();
  });

  it('the Authors group appears in the notebooks scope only and counts the browse list: absent for directory "" and "captains-log"; for directory "notebooks" with three entries (two by Ezri, one by Kira) getByRole("group", { name: "Authors" }) lists the buttons "Ezri, 2 notes" then "Kira, 1 note" and is described by the W9 sentence; with a search committed whose ready results hold one note by Ezri and one by Kira (state set directly) it still reads "Ezri, 2 notes" and "Kira, 1 note" and is still described by the W9 sentence; with 201 entries by Ezri the button reads "Ezri, 201 notes" (the list\'s display cap is not applied to the counts)', () => {
    render(<Rail />);
    setEntries(NOTES);

    // Premise: entries by two authors are on hand, so an absent group is the scope's doing.
    expect(state().knowledgeBrowserEntries).toHaveLength(3);
    expect(state().knowledgeBrowserFilters.directory).toBe('');
    expect(authorsGroup()).toBeNull();
    setDirectory('captains-log');
    expect(authorsGroup()).toBeNull();

    setDirectory('notebooks');
    const group = screen.getByRole('group', { name: 'Authors' });
    expect(group).toHaveAttribute('data-testid', 'knowledge-authors');
    expect(buttonNames(group)).toEqual(['Ezri, 2 notes', 'Kira, 1 note']);
    expect(group).toHaveAccessibleDescription(W9);

    // A committed search whose ready results are not the browse list: the counts stay the browse list's.
    const results: KnowledgeSearch = {
      query: 'drift',
      results: [
        { ...entry('notebooks/ezri/s1.md', 'Ezri'), score: 0.9, snippet: 'drift', content_chars: 5 },
        { ...entry('notebooks/kira/s2.md', 'Kira'), score: 0.8, snippet: 'drift', content_chars: 5 },
      ],
      count: 2,
    };
    act(() => {
      useStore.setState(current => ({
        knowledgeBrowserSearchQuery: 'drift',
        knowledgeBrowserResources: {
          ...current.knowledgeBrowserResources,
          search: { ...idleResource<KnowledgeSearch>(), status: 'ready', data: results, observedAt: 1, lastSuccess: 'ready' },
        },
      }));
    });
    expect(state().knowledgeBrowserSearchQuery).toBe('drift');
    expect(state().knowledgeBrowserResources.search.status).toBe('ready');
    expect(buttonNames(screen.getByRole('group', { name: 'Authors' }))).toEqual(['Ezri, 2 notes', 'Kira, 1 note']);
    expect(screen.getByRole('group', { name: 'Authors' })).toHaveAccessibleDescription(W9);

    // The list shows 200 rows; the counts are not cut with it.
    setEntries(Array.from({ length: 201 }, (_, index) => entry(`notebooks/ezri/n${index}.md`, 'Ezri')));
    expect(buttonNames(screen.getByRole('group', { name: 'Authors' }))).toEqual(['Ezri, 201 notes']);
  });

  it('the Authors group renders nothing while there are no entries (browse loading, failed or empty) and never says "No authors"', async () => {
    const held = deferredResponse();
    prepared.push(() => held.promise, () => jsonResp(browseBody([])), () => jsonResp(browseBody(NOTES)));
    setDirectory('notebooks');
    stubRecords();
    render(<Rail />);
    const browse = () => state().knowledgeBrowserResources.browse;
    const nothingListed = (): void => {
      expect(state().knowledgeBrowserEntries).toEqual([]);
      expect(authorsGroup()).toBeNull();
      expect(screen.queryByText(/no authors/i)).toBeNull();
    };

    act(() => { void state().openKnowledgeBrowser(); });
    await waitFor(() => expect(browse().status).toBe('loading'));
    nothingListed();

    await act(async () => { held.resolve(jsonResp({ error: 'unavailable' }, 503)); });
    await waitFor(() => expect(browse().status).toBe('unavailable'));
    nothingListed();

    await act(async () => { await state().retryKnowledgeResource('browse'); });
    expect(browse().status).toBe('empty');
    nothingListed();

    // Positive control: with entries the group does render, so its absence above was the empty list's doing.
    await act(async () => { await state().retryKnowledgeResource('browse'); });
    expect(browse().status).toBe('ready');
    expect(screen.getByRole('group', { name: 'Authors' })).toBeInTheDocument();
    expect(screen.queryByText(/no authors/i)).toBeNull();
  });

  it('the rail keeps its test ids: knowledge-filter-rail, filter-author, filter-department, filter-tags, filter-since, filter-until, filter-dir-<each of the six directories> and filter-class-<each of the four classifications>', () => {
    render(<Rail />);

    expect(screen.getByTestId('knowledge-filter-rail')).toBeInTheDocument();
    for (const testId of Object.values(TEST_IDS)) expect(screen.getByTestId(testId).tagName).toBe('INPUT');
    expect(DIRECTORIES).toHaveLength(6);
    for (const directory of DIRECTORIES) expect(screen.getByTestId(`filter-dir-${directory}`)).toHaveTextContent(directory);
    expect(CLASSIFICATIONS).toHaveLength(4);
    for (const classification of CLASSIFICATIONS) expect(screen.getByTestId(`filter-class-${classification}`)).toHaveTextContent(classification);
  });
});
