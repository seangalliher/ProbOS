/**
 * AD-1312 S2: the results of a committed search, in the List slot. The six filters the search route cannot take narrow the (at
 * most 20) results it returned, and the count line says so; `directory` is the one filter the request carries, kept here as a
 * guard (BF-952 A1). The boundary around this view shows a failed or pending read as its own status and keeps this view beneath
 * it only while it holds a retained answer that had results; if the guard drops every result of such an answer, the empty text
 * sits beside that status (F190).
 */
import { useMemo } from 'react';

import { useStore } from '../../store/useStore';
import { Button } from '../ui/Button';
import { classColor } from './colors';
import { filterKnowledgeEntries, narrowsClientSide, searchSummary, snippetCut } from './knowledgeView';
import { DEFAULT_KNOWLEDGE_BROWSER_FILTERS } from './types';
import type { KnowledgeSearch } from './types';

const summaryStyle: React.CSSProperties = { padding: '8px 10px', display: 'flex', flexDirection: 'column', gap: 2 };

const countStyle: React.CSSProperties = { fontSize: 11, color: '#cccce0' };

const noteStyle: React.CSSProperties = { fontSize: 10, color: '#8888a0' };

const emptyStyle: React.CSSProperties = { padding: 16, fontSize: 12, color: '#8888a0', textAlign: 'center' };

// A button shrinks to its content, so the row asks for the width the list's rows have.
const rowStyle: React.CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  gap: 4,
  width: '100%',
  padding: '6px 10px',
  fontSize: 11,
  borderBottom: '1px solid rgba(240,176,96,0.06)',
  cursor: 'pointer',
};

const selectedRowStyle: React.CSSProperties = { background: 'rgba(240,176,96,0.08)' };

const metaStyle: React.CSSProperties = { display: 'flex', alignItems: 'center', gap: 8 };

const badgeStyle = (color: string): React.CSSProperties => ({
  fontSize: 9,
  color,
  border: `1px solid ${color}`,
  padding: '0 4px',
  borderRadius: 8,
  letterSpacing: 1,
  textTransform: 'uppercase',
});

const snippetStyle: React.CSSProperties = { fontSize: 10, color: '#8888a0', wordBreak: 'break-word' };

export default function SearchResultsView(): React.JSX.Element {
  const data = useStore(s => s.knowledgeBrowserResources.search.data) as KnowledgeSearch | null;
  const filters = useStore(s => s.knowledgeBrowserFilters);
  const query = useStore(s => s.knowledgeBrowserSearchQuery) ?? '';
  const selectedPath = useStore(s => s.knowledgeBrowserSelectedPath);
  const selectEntry = useStore(s => s.selectKnowledgeBrowserEntry);
  const inScope = useMemo(() => filterKnowledgeEntries(data?.results ?? [], { ...DEFAULT_KNOWLEDGE_BROWSER_FILTERS, directory: filters.directory }), [data, filters.directory]);
  const shown = useMemo(() => filterKnowledgeEntries(inScope, filters), [inScope, filters]);
  const total = inScope.length;
  const summary = searchSummary({ query, total, shown: shown.length, narrowed: narrowsClientSide(filters) });

  return (
    <div style={{ overflowY: 'auto', height: '100%' }}>
      <div aria-live="polite" style={summaryStyle}>
        {total === 0 ? (
          <div data-testid="knowledge-search-empty" style={emptyStyle}>{`No records matched “${query}”.`}</div>
        ) : (
          <>
            <div data-testid="knowledge-search-count" style={countStyle}>{summary.count}</div>
            {summary.cap && <div data-testid="knowledge-search-cap" style={noteStyle}>{summary.cap}</div>}
            {summary.narrowing && <div data-testid="knowledge-search-narrowing" style={noteStyle}>{summary.narrowing}</div>}
            {shown.length === 0 && <div data-testid="knowledge-search-filtered-out" style={noteStyle}>{`None of the ${total} results match the filters.`}</div>}
          </>
        )}
      </div>
      {shown.map(result => {
        const { frontmatter } = result;
        const classification = frontmatter.classification || 'ship';
        const cut = snippetCut(result.snippet, result.content_chars);
        const selected = result.path === selectedPath;
        return (
          <Button
            key={result.path}
            data-testid={`knowledge-search-row-${result.path}`}
            aria-current={selected ? 'true' : undefined}
            onClick={() => { void selectEntry(result.path); }}
            style={selected ? { ...rowStyle, ...selectedRowStyle } : rowStyle}
          >
            <span style={metaStyle}>
              <span style={badgeStyle(classColor(classification))}>{classification}</span>
              <span style={{ color: '#cccce0', flex: 1, wordBreak: 'break-all' }}>{result.path}</span>
              <span style={{ color: '#8888a0' }}>{`@${frontmatter.author ?? ''}`}</span>
              <span style={{ color: '#666680' }}>{(frontmatter.created ?? '').slice(0, 10)}</span>
              <span style={{ color: '#8888a0' }}>{`score ${result.score.toFixed(2)}`}</span>
            </span>
            <span style={snippetStyle}>
              {result.snippet}
              {cut && '…'}
              {cut && ` (${cut})`}
            </span>
          </Button>
        );
      })}
    </div>
  );
}
