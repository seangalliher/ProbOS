import type { KnowledgeBrowserEntry, KnowledgeBrowserFilters } from './types';

export const KNOWLEDGE_SEARCH_SCOPE = 'ship';   // the route's default (records.py:222); the notebooks search has always sent it
export const KNOWLEDGE_SEARCH_LIMIT = 20;       // records_store.py:274
export const KNOWLEDGE_SNIPPET_CHARS = 200;     // records_store.py:278
export type KnowledgeScope = 'records' | 'notebooks';

// The filters the search route cannot take: they narrow the results the search returned.
const CLIENT_SIDE_FILTERS = ['author', 'department', 'classification', 'tags', 'since', 'until'] as const;

const CAP_SENTENCE = 'This is the most the search returns, so there may be more.';
const NARROWING_SENTENCE = 'Author, department, classification, tags and dates narrow these results after the search; they do not change which records the search finds.';

export function knowledgeScope(filters: Pick<KnowledgeBrowserFilters, 'directory'>): KnowledgeScope {
  return filters.directory === 'notebooks' ? 'notebooks' : 'records';
}

// Mirrors the browse route's filters (records.py:299-309, records_store.py:1646,1650); an empty string is "unset".
export function matchesKnowledgeFilters(entry: KnowledgeBrowserEntry, filters: KnowledgeBrowserFilters): boolean {
  const frontmatter = entry.frontmatter;
  if (filters.author && frontmatter.author !== filters.author) return false;
  if (filters.classification && frontmatter.classification !== filters.classification) return false;
  if (filters.department && (frontmatter.department ?? '').toLowerCase() !== filters.department.toLowerCase()) return false;
  const wanted = filters.tags.split(',').map(tag => tag.trim().toLowerCase()).filter(Boolean);
  const held = (frontmatter.tags ?? []).map(tag => tag.toLowerCase());
  if (wanted.length > 0 && !wanted.every(tag => held.includes(tag))) return false;
  const created = frontmatter.created;
  if (filters.since && typeof created === 'string' && created && created.slice(0, 10) < filters.since) return false;
  if (filters.until && typeof created === 'string' && created && created.slice(0, 10) > filters.until) return false;
  if (filters.directory && entry.path !== filters.directory && !entry.path.startsWith(filters.directory + '/')) return false;
  return true;
}

export function filterKnowledgeEntries<T extends KnowledgeBrowserEntry>(entries: readonly T[], filters: KnowledgeBrowserFilters): T[] {
  return entries.filter(entry => matchesKnowledgeFilters(entry, filters));
}

export function narrowsClientSide(filters: KnowledgeBrowserFilters): boolean {
  return CLIENT_SIDE_FILTERS.some(key => Boolean(filters[key]));
}

export function knowledgeNarrowed(filters: KnowledgeBrowserFilters, searchQuery: string | null): boolean {
  return narrowsClientSide(filters) || Boolean(filters.directory) || searchQuery !== null;
}

// Mirrors snippet_cut_text (records_store.py:282-293): the server counts characters as code points, as Array.from does.
export function snippetCut(snippet: string, contentChars: unknown): string {
  const shown = Array.from(snippet).length;
  if (typeof contentChars === 'number' && Number.isInteger(contentChars) && contentChars >= 0) {
    return contentChars > shown ? `${shown.toLocaleString('en-US')} of ${contentChars.toLocaleString('en-US')} characters` : '';
  }
  return shown === KNOWLEDGE_SNIPPET_CHARS ? `the first ${shown} characters; the record may be longer` : '';
}

export function authorsOf(entries: readonly KnowledgeBrowserEntry[]): { author: string; count: number }[] {
  const counts = new Map<string, number>();
  for (const entry of entries) {
    const author = entry.frontmatter.author;
    if (typeof author === 'string' && author !== '') counts.set(author, (counts.get(author) ?? 0) + 1);
  }
  return Array.from(counts, ([author, count]) => ({ author, count })).sort((a, b) => a.author.localeCompare(b.author));
}

function stamp(entry: KnowledgeBrowserEntry): string {
  return entry.frontmatter.updated || entry.frontmatter.created || '';
}

export function newestFirst<T extends KnowledgeBrowserEntry>(entries: readonly T[]): T[] {
  return [...entries].sort((a, b) => stamp(b).localeCompare(stamp(a)));
}

export function searchSummary(input: { query: string; total: number; shown: number; narrowed: boolean }): { count: string; cap: string | null; narrowing: string | null } {
  const { query, total, shown, narrowed } = input;
  const count = narrowed
    ? `${shown} of ${total} results shown for “${query}”.`
    : `${total} ${total === 1 ? 'result' : 'results'} for “${query}”.`;
  return {
    count,
    cap: total === KNOWLEDGE_SEARCH_LIMIT ? CAP_SENTENCE : null,
    narrowing: narrowed ? NARROWING_SENTENCE : null,
  };
}
