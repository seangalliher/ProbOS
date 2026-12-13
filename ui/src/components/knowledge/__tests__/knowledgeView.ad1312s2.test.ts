import { describe, it, expect } from 'vitest';
import {
  KNOWLEDGE_SNIPPET_CHARS,
  authorsOf, filterKnowledgeEntries, knowledgeScope, matchesKnowledgeFilters, narrowsClientSide, newestFirst,
  searchSummary, snippetCut,
} from '../knowledgeView';
import { DEFAULT_KNOWLEDGE_BROWSER_FILTERS } from '../types';
import type { KnowledgeBrowserEntry, KnowledgeBrowserFilters } from '../types';

function entry(path: string, frontmatter: Partial<KnowledgeBrowserEntry['frontmatter']> = {}): KnowledgeBrowserEntry {
  return { path, frontmatter };
}

function filtersWith(partial: Partial<KnowledgeBrowserFilters>): KnowledgeBrowserFilters {
  return { ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, ...partial };
}

function matches(target: KnowledgeBrowserEntry, partial: Partial<KnowledgeBrowserFilters>): boolean {
  return matchesKnowledgeFilters(target, filtersWith(partial));
}

describe('knowledgeView (AD-1312 S2)', () => {
  it(`knowledgeScope is "notebooks" for the directory "notebooks" and nothing else: "", "captains-log", "notebooks/ezri", "notebooks-old" and "Notebooks" are "records"`, () => {
    expect(knowledgeScope(filtersWith({ directory: 'notebooks' }))).toBe('notebooks');
    for (const directory of ['', 'captains-log', 'notebooks/ezri', 'notebooks-old', 'Notebooks']) {
      expect(knowledgeScope(filtersWith({ directory })), `directory "${directory}"`).toBe('records');
    }
  });

  it(`author and classification match exactly and department ignores case: "Ezri" matches "Ezri" and not "ezri"; an entry with no author matches no author filter; "ship" matches "ship", not "Ship" and not an entry with no classification (the server compares the stored value); "Science" matches department "science" and not an entry with no department; an empty filter matches everything`, () => {
    const ezri = entry('a.md', { author: 'Ezri' });
    expect(matches(ezri, { author: 'Ezri' })).toBe(true);
    expect(matches(ezri, { author: 'ezri' })).toBe(false);
    expect(matches(entry('b.md'), { author: 'Ezri' })).toBe(false);

    const shipped = entry('a.md', { classification: 'ship' });
    expect(matches(shipped, { classification: 'ship' })).toBe(true);
    expect(matches(shipped, { classification: 'Ship' })).toBe(false);
    expect(matches(entry('b.md'), { classification: 'ship' })).toBe(false);

    const science = entry('a.md', { department: 'science' });
    expect(matches(science, { department: 'Science' })).toBe(true);
    expect(matches(science, { department: 'engineering' })).toBe(false);
    expect(matches(entry('b.md'), { department: 'Science' })).toBe(false);

    expect(matches(entry('b.md'), {})).toBe(true);
    expect(matches(entry('a.md', { author: 'Ezri', department: 'science', classification: 'ship', tags: ['x'], created: '2026-12-10' }), {})).toBe(true);
  });

  it(`tags: every listed tag must be held, and case, spaces and empty items are ignored: " Trust , routing,, " matches tags ["routing", "trust", "x"], does not match ["trust"] or null tags, and " , " matches everything`, () => {
    const listed = ' Trust , routing,, ';
    expect(matches(entry('a.md', { tags: ['routing', 'trust', 'x'] }), { tags: listed })).toBe(true);
    expect(matches(entry('a.md', { tags: ['Routing', 'TRUST', 'x'] }), { tags: listed })).toBe(true);
    expect(matches(entry('a.md', { tags: ['trust'] }), { tags: listed })).toBe(false);
    expect(matches(entry('a.md', { tags: null as unknown as string[] }), { tags: listed })).toBe(false);
    expect(matches(entry('a.md'), { tags: listed })).toBe(false);
    for (const target of [entry('a.md', { tags: ['x'] }), entry('b.md', { tags: null as unknown as string[] }), entry('c.md')]) {
      expect(matches(target, { tags: ' , ' })).toBe(true);
    }
  });

  it(`since and until compare the first ten characters of created, include the named day and keep an entry whose created is missing or not a string: created "2026-12-10T08:00:00Z" passes since "2026-12-10" and until "2026-12-10" and fails since "2026-12-11" and until "2026-12-09"; an entry with no created passes since "2030-01-01"`, () => {
    const dated = entry('a.md', { created: '2026-12-10T08:00:00Z' });
    expect(matches(dated, { since: '2026-12-10' })).toBe(true);
    expect(matches(dated, { until: '2026-12-10' })).toBe(true);
    expect(matches(dated, { since: '2026-12-11' })).toBe(false);
    expect(matches(dated, { until: '2026-12-09' })).toBe(false);
    expect(matches(entry('b.md'), { since: '2030-01-01' })).toBe(true);
    expect(matches(entry('b.md'), { until: '1999-01-01' })).toBe(true);
    expect(matches(entry('c.md', { created: 20261210 as unknown as string }), { since: '2030-01-01' })).toBe(true);
    expect(matches(entry('d.md', { created: '' }), { since: '2030-01-01' })).toBe(true);
  });

  it(`directory keeps the paths under it and not paths that only start with its letters: "notebooks" keeps "notebooks/ezri/a.md" and drops "notebooks-old/a.md" and "captains-log/b.md"; "" keeps all`, () => {
    expect(matches(entry('notebooks/ezri/a.md'), { directory: 'notebooks' })).toBe(true);
    expect(matches(entry('notebooks-old/a.md'), { directory: 'notebooks' })).toBe(false);
    expect(matches(entry('captains-log/b.md'), { directory: 'notebooks' })).toBe(false);
    for (const path of ['notebooks/ezri/a.md', 'notebooks-old/a.md', 'captains-log/b.md']) {
      expect(matches(entry(path), { directory: '' }), path).toBe(true);
    }
  });

  it('every filter must hold, filterKnowledgeEntries keeps the order of what it keeps and does not change its input, and narrowsClientSide is true for each of author, department, classification, tags, since and until, and false for a directory alone and for none', () => {
    const all = filtersWith({
      author: 'Ezri', department: 'science', classification: 'ship', tags: 'trust', since: '2026-12-01', until: '2026-12-31', directory: 'notebooks',
    });
    const held = { author: 'Ezri', department: 'science', classification: 'ship', tags: ['trust'], created: '2026-12-10' };
    expect(matchesKnowledgeFilters(entry('notebooks/ezri/a.md', held), all)).toBe(true);
    const breaking: Array<[string, KnowledgeBrowserEntry]> = [
      ['author', entry('notebooks/ezri/a.md', { ...held, author: 'Kira' })],
      ['department', entry('notebooks/ezri/a.md', { ...held, department: 'engineering' })],
      ['classification', entry('notebooks/ezri/a.md', { ...held, classification: 'private' })],
      ['tags', entry('notebooks/ezri/a.md', { ...held, tags: ['routing'] })],
      ['since', entry('notebooks/ezri/a.md', { ...held, created: '2026-11-30' })],
      ['until', entry('notebooks/ezri/a.md', { ...held, created: '2027-01-01' })],
      ['directory', entry('captains-log/a.md', held)],
    ];
    for (const [filter, target] of breaking) expect(matchesKnowledgeFilters(target, all), `only ${filter} fails`).toBe(false);

    const input = [
      entry('c.md', { author: 'Ezri' }), entry('x.md', { author: 'Kira' }), entry('a.md', { author: 'Ezri' }), entry('y.md'), entry('b.md', { author: 'Ezri' }),
    ];
    const before = input.map(item => item.path);
    const kept = filterKnowledgeEntries(input, filtersWith({ author: 'Ezri' }));
    expect(kept.map(item => item.path)).toEqual(['c.md', 'a.md', 'b.md']);
    expect(input.map(item => item.path)).toEqual(before);
    expect(filterKnowledgeEntries(input, filtersWith({}))).not.toBe(input);

    const alone: Array<Partial<KnowledgeBrowserFilters>> = [
      { author: 'Ezri' }, { department: 'science' }, { classification: 'ship' }, { tags: 'trust' }, { since: '2026-12-01' }, { until: '2026-12-31' },
    ];
    for (const partial of alone) expect(narrowsClientSide(filtersWith(partial)), JSON.stringify(partial)).toBe(true);
    expect(narrowsClientSide(filtersWith({ directory: 'notebooks' }))).toBe(false);
    expect(narrowsClientSide(filtersWith({}))).toBe(false);
  });

  it(`snippetCut says how much of the body a snippet is: "200 of 1,251 characters" for a 200-character snippet of a 1,251-character body; "" when the snippet is the whole body; "the first 200 characters; the record may be longer" for a 200-character snippet with no total; "" for a shorter snippet with no total; a negative, fractional, boolean or string total counts as unknown`, () => {
    const cut = 'x'.repeat(KNOWLEDGE_SNIPPET_CHARS);
    expect(Array.from(cut)).toHaveLength(200);
    expect(snippetCut(cut, 1251)).toBe('200 of 1,251 characters');
    expect(snippetCut(cut, 200)).toBe('');
    expect(snippetCut('a whole short body', 18)).toBe('');
    expect(snippetCut(cut, undefined)).toBe('the first 200 characters; the record may be longer');
    expect(snippetCut(cut, null)).toBe('the first 200 characters; the record may be longer');
    expect(snippetCut('a short snippet', undefined)).toBe('');
    for (const unknown of [-1, 1.5, true, '1251']) {
      expect(snippetCut(cut, unknown), `${String(unknown)} is unknown for a 200-character snippet`).toBe('the first 200 characters; the record may be longer');
      expect(snippetCut('a short snippet', unknown), `${String(unknown)} is unknown for a short snippet`).toBe('');
    }
  });

  it('authorsOf counts entries by author, sorts by name, and skips a missing, empty or non-string author', () => {
    const entries = [
      entry('a.md', { author: 'Kira' }), entry('b.md', { author: 'Ezri' }), entry('c.md'), entry('d.md', { author: '' }),
      entry('e.md', { author: 'Ezri' }), entry('f.md', { author: 7 as unknown as string }), entry('g.md', { author: null as unknown as string }),
      entry('h.md', { author: 'Bashir' }),
    ];
    expect(authorsOf(entries)).toEqual([{ author: 'Bashir', count: 1 }, { author: 'Ezri', count: 2 }, { author: 'Kira', count: 1 }]);
    expect(authorsOf([])).toEqual([]);
  });

  it('newestFirst orders by updated, else created, newest first; entries with neither come last; ties keep their order; the input array is not changed', () => {
    const input = [
      entry('a.md', { updated: '2026-12-10', created: '2026-01-01' }),
      entry('b.md', { created: '2026-12-11' }),
      entry('c.md'),
      entry('d.md', { updated: '2026-12-12' }),
      entry('e.md', { updated: '2026-12-10' }),
      entry('f.md'),
    ];
    const before = input.map(item => item.path);
    const ordered = newestFirst(input);
    expect(ordered.map(item => item.path)).toEqual(['d.md', 'b.md', 'a.md', 'e.md', 'c.md', 'f.md']);
    expect(input.map(item => item.path)).toEqual(before);
    expect(ordered).not.toBe(input);
  });

  it('searchSummary reads "1 result for “drift”." and "5 results for “drift”."; the cap sentence is there at exactly 20 results and not at 19 or 21; narrowed it reads "2 of 5 results shown for “drift”." with the W4 sentence, and always "results": "1 of 1 results shown for “drift”." at total 1, and "0 of 1 results shown for “drift”." with shown 0; not narrowed it has none', () => {
    const plain = (total: number) => searchSummary({ query: 'drift', total, shown: total, narrowed: false });
    expect(plain(1).count).toBe('1 result for “drift”.');
    expect(plain(5).count).toBe('5 results for “drift”.');
    expect(plain(5).narrowing).toBeNull();
    expect(plain(19).cap).toBeNull();
    expect(plain(20).cap).toBe('This is the most the search returns, so there may be more.');
    expect(plain(21).cap).toBeNull();

    const narrowed = searchSummary({ query: 'drift', total: 5, shown: 2, narrowed: true });
    expect(narrowed.count).toBe('2 of 5 results shown for “drift”.');
    expect(narrowed.narrowing).toBe('Author, department, classification, tags and dates narrow these results after the search; they do not change which records the search finds.');
    expect(searchSummary({ query: 'drift', total: 1, shown: 1, narrowed: true }).count).toBe('1 of 1 results shown for “drift”.');
    expect(searchSummary({ query: 'drift', total: 1, shown: 0, narrowed: true }).count).toBe('0 of 1 results shown for “drift”.');
    expect(searchSummary({ query: 'drift', total: 20, shown: 3, narrowed: true }).cap).toBe('This is the most the search returns, so there may be more.');
  });

  it(`directory keeps an entry whose path is the directory itself: "notebooks" keeps "notebooks"`, () => {
    // The predicate entry.path === filters.directory is part of the helper's own contract (section 4.1 of prompts/ad-1312-s2-one-knowledge-place.md).
    // A .md record never has the bare directory as its path, so this input is synthetic.
    expect(matches(entry('notebooks'), { directory: 'notebooks' })).toBe(true);
    expect(matches(entry('captains-log'), { directory: 'notebooks' })).toBe(false);
  });

  it.each([
    { name: 'a 199-character snippet with no total is not a cut', snippet: 'x'.repeat(199), points: 199, total: undefined, expected: '' },
    { name: 'a 200-character snippet with a total of 201 reads 200 of 201 characters', snippet: 'x'.repeat(200), points: 200, total: 201, expected: '200 of 201 characters' },
    { name: 'a snippet of 200 astral characters counts code points, not UTF-16 units: 200 of 1,251 characters', snippet: '😀'.repeat(200), points: 200, total: 1251, expected: '200 of 1,251 characters' },
  ])('snippetCut boundary: $name', ({ snippet, points, total, expected }) => {
    expect(Array.from(snippet)).toHaveLength(points);
    expect(snippetCut(snippet, total)).toBe(expected);
  });
});
