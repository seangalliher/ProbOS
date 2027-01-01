/**
 * AD-562: Ship's Records Knowledge Browser — host panel.
 *
 * Floating panel (800×640 at most, fitted to the window: AD-1308 S3c, F74) hosting four sub-views (List/Reader/Graph/Timeline)
 * via a view-mode tab switcher, with a left FilterRail and right BacklinksRail
 * (rail visible only in reader view + selection).
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { useStore } from '../store/useStore';
import type { KnowledgeBrowserView, KnowledgeResource } from '../store/useStore';
import EntryListView from './knowledge/EntryListView';
import EntryReader from './knowledge/EntryReader';
import RecordsGraphView from './knowledge/RecordsGraphView';
import TimelineView from './knowledge/TimelineView';
import FilterRail from './knowledge/FilterRail';
import KnowledgeSearchBox from './knowledge/KnowledgeSearchBox';
import SearchResultsView from './knowledge/SearchResultsView';
import BacklinksRail from './knowledge/BacklinksRail';
import { knowledgeNarrowed } from './knowledge/knowledgeView';
import { recordsRect } from './knowledge/recordsRect';
import { navFocusTarget } from './shell/navAnchors';
import { Button } from './ui/Button';
import { useOverlayLifecycle } from './ui/overlay';
import { ResourceStatus } from './ui/ResourceStatus';

// `focusOnMount` is the reader's alone (a constant of its call site): a row press unmounts the list with the focused row and
// mounts the Document boundary in the same commit, so the boundary takes the fallen focus once, in a passive effect (a layout
// effect would run before the lifecycle's open effect and take the focus that effect must capture as the opener).
function ResourceBoundary({ resource, label, children, focusOnMount = false }: {
  resource: KnowledgeResource; label: string; children: ReactNode; focusOnMount?: boolean;
}) {
  const state = useStore(store => store.knowledgeBrowserResources[resource]);
  const retry = useStore(store => store.retryKnowledgeResource);
  const regionRef = useRef<HTMLElement>(null);
  const showStatus = state.status !== 'ready' && state.status !== 'empty';

  useEffect(() => {
    if (!focusOnMount) return;
    const active = document.activeElement;
    if (active === null || active === document.body) regionRef.current?.focus();
  }, []);

  // The retry publishes `loading`, which is not retryable, so the pressed button unmounts: focus moves to the region first.
  const onRetry = (): void => {
    void retry(resource);
    regionRef.current?.focus();
  };

  return (
    <section
      ref={regionRef} tabIndex={-1}
      data-hxi-focus=""
      aria-label={`${label} resource`}
      style={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: 0 }}
    >
      {showStatus && <ResourceStatus label={label} state={state} onRetry={onRetry} />}
      {state.data !== null && (!showStatus || state.lastSuccess === 'ready') && (
        <div style={{ flex: 1, minHeight: 0, overflow: 'auto' }}>{children}</div>
      )}
    </section>
  );
}

const VIEW_TABS: readonly KnowledgeBrowserView[] = ['list', 'reader', 'graph', 'timeline'];

const readViewport = (): { w: number; h: number } => ({
  w: Number.isFinite(window.innerWidth) ? window.innerWidth : 0,
  h: Number.isFinite(window.innerHeight) ? window.innerHeight : 0,
});

export default function KnowledgeBrowserPanel() {
  const open = useStore(s => s.knowledgeBrowserOpen);
  const close = useStore(s => s.closeKnowledgeBrowser);
  const view = useStore(s => s.knowledgeBrowserView);
  const setView = useStore(s => s.setKnowledgeBrowserView);
  const refresh = useStore(s => s.refreshKnowledgeBrowser);
  const selectedPath = useStore(s => s.knowledgeBrowserSelectedPath);
  const filters = useStore(s => s.knowledgeBrowserFilters);
  const searchQuery = useStore(s => s.knowledgeBrowserSearchQuery);
  const loading = useStore(s => s.knowledgeBrowserLoading);
  const resources = useStore(s => s.knowledgeBrowserResources);
  const resourceValues = Object.values(resources);
  // BF-1209 (#2034 F183): a view that is switched off in configuration is not degraded; the view says so itself.
  const degraded = resourceValues.some(state => state.status === 'ready' || state.status === 'empty')
    && resourceValues.some(state => ['unauthorized', 'unavailable', 'failed'].includes(state.status));

  const triggerRefresh = useCallback(() => { void refresh(); }, [refresh]);

  // The Search field's ref is the panel's: the field takes it as `inputRef`, and the Authors group takes focus to it when a read
  // that an author press started settles with no group to land on. Above the early return, like every hook here.
  const searchFieldRef = useRef<HTMLInputElement>(null);

  // AD-1308 S3a (S3a-D1, S3a-D2): the one overlay lifecycle. Escape closes Ship's Records only from inside it; no window listener.
  const rootRef = useRef<HTMLDivElement>(null);
  const lifecycle = useOverlayLifecycle({
    open,
    onClose: close,
    containerRef: rootRef,
    fallbackFocus: () => navFocusTarget('knowledge'),
  });

  // AD-1308 S3c (S3c-D13, F74): Ship's Records fits the window. Above the early return so the hook order does not change when it opens.
  const [viewport, setViewport] = useState(readViewport);
  useEffect(() => {
    const onResize = (): void => setViewport(readViewport());
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  if (!open) return null;

  const tabStyle = (active: boolean) => ({
    padding: '6px 12px',
    border: `1px solid ${active ? '#f0b060' : 'rgba(240,176,96,0.15)'}`,
    borderRadius: 4,
    cursor: 'pointer',
    fontSize: 10,
    letterSpacing: 1.5,
    fontFamily: "'JetBrains Mono', monospace",
    color: active ? '#f0b060' : '#8888a0',
    background: active ? 'rgba(240,176,96,0.08)' : 'transparent',
    userSelect: 'none' as const,
  });

  const iconBtnStyle = {
    padding: '4px 8px',
    border: '1px solid rgba(240,176,96,0.15)',
    borderRadius: 4,
    cursor: 'pointer',
    fontSize: 14,
    lineHeight: 1,
    fontFamily: "'JetBrains Mono', monospace",
    color: '#8888a0',
    background: 'transparent',
    userSelect: 'none' as const,
  };

  const showBacklinksRail = view === 'reader' && !!selectedPath;
  const gridTemplateColumns = showBacklinksRail ? '220px 1fr 240px' : '220px 1fr';
  const graphOrTimeline = view === 'graph' || view === 'timeline';

  return (
    <div
      data-testid="knowledge-browser-panel"
      ref={rootRef}
      tabIndex={-1}
      onKeyDown={lifecycle.onKeyDown}
      onFocus={lifecycle.onFocus}
      style={{
        position: 'fixed',
        ...recordsRect(viewport),
        zIndex: 30,
        background: 'rgba(10,10,18,0.85)',
        backdropFilter: 'blur(8px)',
        WebkitBackdropFilter: 'blur(8px)',
        border: '1px solid rgba(240,176,96,0.15)',
        borderRadius: 8,
        // takes focus so the next Tab starts inside; the controls inside keep their own ring (S3a R4)
        outline: 'none',
        display: 'flex', flexDirection: 'column',
        color: '#cccce0',
        fontFamily: "'JetBrains Mono', monospace",
      }}
    >
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        // The header wraps so Close stays inside a narrow window (S3c F74).
        flexWrap: 'wrap', rowGap: 6,
        padding: '10px 14px', borderBottom: '1px solid rgba(240,176,96,0.10)',
      }}>
        <div style={{ color: '#f0b060', fontWeight: 700, letterSpacing: 2, fontSize: 11 }}>
          KNOWLEDGE BROWSER
        </div>
        <div style={{ display: 'flex', gap: 6 }}>
          {VIEW_TABS.map(tab => (
            <Button key={tab} data-testid={`knowledge-tab-${tab}`} aria-pressed={view === tab} onClick={() => setView(tab)} style={tabStyle(view === tab)}>
              {tab.toUpperCase()}
            </Button>
          ))}
        </div>
        <div style={{ display: 'flex', gap: 6 }}>
          <button type="button"
            data-testid="knowledge-refresh"
            onClick={triggerRefresh}
            style={iconBtnStyle}
            role="button"
            aria-label="Refresh"
          >↻</button>
          <button type="button"
            data-testid="knowledge-close"
            onClick={close}
            style={iconBtnStyle}
            role="button"
            aria-label="Close"
          >×</button>
        </div>
      </div>
      {degraded && <div aria-label="Knowledge partial results" style={{ padding: '4px 14px', fontSize: 10, color: '#f0b060' }}>Degraded: some knowledge resources are unavailable or failed.</div>}
      <div style={{
        flex: 1, minHeight: 0,
        display: 'grid', gridTemplateColumns, gap: 0,
      }}>
        <div style={{
          borderRight: '1px solid rgba(240,176,96,0.10)', overflowY: 'auto', minHeight: 0,
          display: 'flex', flexDirection: 'column',
        }}>
          <KnowledgeSearchBox inputRef={searchFieldRef} />
          <FilterRail searchFieldRef={searchFieldRef} />
        </div>
        <div style={{ position: 'relative', minWidth: 0, overflow: 'hidden' }}>
          {loading && (
            <div data-testid="knowledge-loading" style={{
              position: 'absolute', top: 6, right: 10, fontSize: 10, color: '#666680',
            }}>loading…</div>
          )}
          {view === 'list' && (searchQuery !== null
            ? <ResourceBoundary resource="search" label="Search results"><SearchResultsView /></ResourceBoundary>
            : <ResourceBoundary resource="browse" label="Browse"><EntryListView /></ResourceBoundary>)}
          {view === 'reader' && (selectedPath
            ? <ResourceBoundary resource="document" label="Document" focusOnMount><EntryReader /></ResourceBoundary>
            : <EntryReader />)}
          {graphOrTimeline && (
            <div style={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: 0 }}>
              {knowledgeNarrowed(filters, searchQuery) && (
                <div data-testid="knowledge-view-note" style={{ padding: '6px 10px', fontSize: 10, color: '#8888a0' }}>
                  Filters and search do not change the Graph or the Timeline.
                </div>
              )}
              <div style={{ flex: 1, minHeight: 0 }}>
                {view === 'graph' && <ResourceBoundary resource="graph" label="Graph"><RecordsGraphView /></ResourceBoundary>}
                {view === 'timeline' && <ResourceBoundary resource="timeline" label="Timeline"><TimelineView /></ResourceBoundary>}
              </div>
            </div>
          )}
        </div>
        {showBacklinksRail && (
          <div style={{ overflow: 'hidden' }}>
            <ResourceBoundary resource="backlinks" label="Backlinks"><BacklinksRail /></ResourceBoundary>
          </div>
        )}
      </div>
    </div>
  );
}
