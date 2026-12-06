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
import type { KnowledgeResource } from '../store/useStore';
import { resourceMessage } from '../utils/resourceState';
import EntryListView from './knowledge/EntryListView';
import EntryReader from './knowledge/EntryReader';
import RecordsGraphView from './knowledge/RecordsGraphView';
import TimelineView from './knowledge/TimelineView';
import FilterRail from './knowledge/FilterRail';
import BacklinksRail from './knowledge/BacklinksRail';
import { recordsRect } from './knowledge/recordsRect';
import { navFocusTarget } from './shell/navAnchors';
import { useOverlayLifecycle } from './ui/overlay';

function ResourceBoundary({ resource, label, children }: { resource: KnowledgeResource; label: string; children: ReactNode }) {
  const state = useStore(store => store.knowledgeBrowserResources[resource]);
  const retry = useStore(store => store.retryKnowledgeResource);
  const showStatus = state.status !== 'ready' && state.status !== 'empty';
  return (
    <section aria-label={`${label} resource`} style={{ display: 'flex', flexDirection: 'column', height: '100%', minHeight: 0 }}>
      {showStatus && (
        <div role="status" aria-label={`${label} status`} style={{ padding: 10, fontSize: 11, color: '#cccce0' }}>
          {label}: {resourceMessage(state.status)}
          {state.refreshing && ' Refreshing last successful result.'}
          {state.stale && (state.lastSuccess === 'empty' ? ' Stale: last successful result was empty.' : ' Stale: showing last successful result.')}
          {state.observedAt !== null && (state.stale || state.refreshing) && (
            <time dateTime={new Date(state.observedAt).toISOString()}> {new Date(state.observedAt).toLocaleString()}</time>
          )}
          {state.retryable && (
            <button type="button" aria-label={`Retry ${label}`} title={`Retry ${label}`}
              onClick={() => { void retry(resource); }}
              style={{ marginLeft: 8, width: 28, height: 28, color: '#f0b060', background: 'transparent', border: '1px solid rgba(240,176,96,0.3)', borderRadius: 4 }}>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M20 7v5h-5M4 17v-5h5M6.1 7a7 7 0 0 1 11.6-1L20 9M4 15l2.3 3A7 7 0 0 0 17.9 17" />
              </svg>
            </button>
          )}
        </div>
      )}
      {state.data !== null && (!showStatus || state.lastSuccess === 'ready') && (
        <div style={{ flex: 1, minHeight: 0, overflow: 'auto' }}>{children}</div>
      )}
    </section>
  );
}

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
  const loading = useStore(s => s.knowledgeBrowserLoading);
  const resources = useStore(s => s.knowledgeBrowserResources);
  const resourceValues = Object.values(resources);
  const degraded = resourceValues.some(state => state.status === 'ready' || state.status === 'empty')
    && resourceValues.some(state => ['disabled', 'unauthorized', 'unavailable', 'failed'].includes(state.status));

  const triggerRefresh = useCallback(() => { void refresh(); }, [refresh]);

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
          <div data-testid="knowledge-tab-list" onClick={() => setView('list')} style={tabStyle(view === 'list')}>LIST</div>
          <div data-testid="knowledge-tab-reader" onClick={() => setView('reader')} style={tabStyle(view === 'reader')}>READER</div>
          <div data-testid="knowledge-tab-graph" onClick={() => setView('graph')} style={tabStyle(view === 'graph')}>GRAPH</div>
          <div data-testid="knowledge-tab-timeline" onClick={() => setView('timeline')} style={tabStyle(view === 'timeline')}>TIMELINE</div>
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
          borderRight: '1px solid rgba(240,176,96,0.10)', overflow: 'hidden',
          display: 'flex', flexDirection: 'column',
        }}>
          <FilterRail />
        </div>
        <div style={{ position: 'relative', minWidth: 0, overflow: 'hidden' }}>
          {loading && (
            <div data-testid="knowledge-loading" style={{
              position: 'absolute', top: 6, right: 10, fontSize: 10, color: '#666680',
            }}>loading…</div>
          )}
          {view === 'list' && <ResourceBoundary resource="browse" label="Browse"><EntryListView /></ResourceBoundary>}
          {view === 'reader' && (selectedPath
            ? <ResourceBoundary resource="document" label="Document"><EntryReader /></ResourceBoundary>
            : <EntryReader />)}
          {view === 'graph' && <ResourceBoundary resource="graph" label="Graph"><RecordsGraphView /></ResourceBoundary>}
          {view === 'timeline' && <ResourceBoundary resource="timeline" label="Timeline"><TimelineView /></ResourceBoundary>}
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
