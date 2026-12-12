/**
 * AD-513: Crew Roster Panel — Ship's Complement directory.
 *
 * Floating panel showing department-grouped crew with status and rank.
 * Click-to-profile navigation. Follows AgentProfilePanel floating pattern.
 */

import { useState, useCallback, useRef, useEffect } from 'react';
import { useStore } from '../store/useStore';
import { navigate } from '../navigation/navigate';
import type { CrewManifestEntry } from '../store/types';
import { searchCrew } from './crew/crewSearch';
import { RANK_LABELS, presenceOf } from './crew/crewTruth';
import type { PresenceDisplay } from './crew/crewTruth';
import { PresenceDot } from './presence/PresenceDot';
import { navFocusTarget } from './shell/navAnchors';
import { Button } from './ui/Button';
import { FIELD_SELECT_STYLE, Field } from './ui/Field';
import { IconButton } from './ui/IconButton';
import { useOverlayLifecycle } from './ui/overlay';
import { ResourceStatus } from './ui/ResourceStatus';

const DEPT_COLORS: Record<string, string> = {
  engineering: '#b0a050',
  science: '#50b0a0',
  medical: '#5090d0',
  security: '#d05050',
  bridge: '#d0a030',
};

const RANK_COLORS: Record<string, string> = {
  ensign: '#8888a0',
  lieutenant: '#88a4c8',
  commander: '#f0b060',
  senior_officer: '#e0c070',
};

const CREW_EMPTY_TEXT = 'No crew listed. Crew without a billet are listed in Personnel.';
const SEARCH_HELP = 'By name, post, department, rank or current work.';
const SEARCH_HELP_WITHOUT_WORK = 'By name, post, department or rank. Current work is not loaded, so it is not searched.';

const SEARCH_STYLE: React.CSSProperties = { ...FIELD_SELECT_STYLE, width: '100%', boxSizing: 'border-box' };

function deptColor(dept: string): string {
  return DEPT_COLORS[dept.toLowerCase()] || '#8888a0';
}

export default function CrewRosterPanel() {
  const open = useStore(s => s.crewManifestOpen);
  const manifest = useStore(s => s.crewManifest);
  const manifestResource = useStore(s => s.crewManifestResource);
  const openCrewManifest = useStore(s => s.openCrewManifest);
  const close = useStore(s => s.closeCrewManifest);
  // AD-930: ambient presence map, polled every 10s while the roster is open.
  const presence = useStore(s => s.presence);
  const presenceResource = useStore(s => s.presenceResource);
  const fetchPresence = useStore(s => s.fetchPresence);
  const workItems = useStore(s => s.workItems);

  useEffect(() => {
    if (!open) return;
    fetchPresence();
    // A read slower than the interval was cancelled by the next tick for ever: M2 review finding 1.
    const id = window.setInterval(() => {
      const held = useStore.getState().presenceResource;
      if (held.status === 'loading' || held.refreshing) return;
      fetchPresence();
    }, 10000);
    return () => window.clearInterval(id);
  }, [open, fetchPresence]);

  const [filter, setFilter] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [pos, setPos] = useState({ x: 60, y: 60 });
  const [isDragging, setIsDragging] = useState(false);
  const dragOffset = useRef({ x: 0, y: 0 });

  const onMouseDown = useCallback((e: React.MouseEvent) => {
    setIsDragging(true);
    dragOffset.current = { x: e.clientX - pos.x, y: e.clientY - pos.y };
  }, [pos]);

  useEffect(() => {
    if (!isDragging) return;
    const onMove = (e: MouseEvent) => {
      const newX = Math.max(0, Math.min(window.innerWidth - 360, e.clientX - dragOffset.current.x));
      const newY = Math.max(0, Math.min(window.innerHeight - 100, e.clientY - dragOffset.current.y));
      setPos({ x: newX, y: newY });
    };
    const onUp = () => setIsDragging(false);
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
    return () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };
  }, [isDragging]);

  // AD-1308 S3a (S3a-D1): the one overlay lifecycle. The root takes focus on open, Escape from inside closes, focus goes back to the opener or the band.
  const rootRef = useRef<HTMLDivElement>(null);
  const lifecycle = useOverlayLifecycle({
    open,
    onClose: close,
    containerRef: rootRef,
    fallbackFocus: () => navFocusTarget('crew'),
  });

  if (!open) return null;

  const search = searchCrew(manifest ?? [], query, workItems);
  const filtered = filter ? search.entries.filter(e => e.department === filter) : search.entries;
  const trimmedQuery = query.trim();
  // Only a list that had something to narrow can match nothing: an empty or unread manifest has its own status.
  const noMatch = manifest !== null && manifest.length > 0 && trimmedQuery !== '' && filtered.length === 0;

  // Group by department
  const departments: Record<string, CrewManifestEntry[]> = {};
  for (const entry of filtered) {
    const dept = entry.department || 'unassigned';
    if (!departments[dept]) departments[dept] = [];
    departments[dept].push(entry);
  }

  const deptNames = Object.keys(departments).sort();
  const uniqueDepts = manifest
    ? [...new Set(manifest.map(e => e.department || 'unassigned'))].sort()
    : [];

  return (
    <div ref={rootRef} tabIndex={-1} onKeyDown={lifecycle.onKeyDown} onFocus={lifecycle.onFocus} data-testid="crew-roster-panel" style={{
      position: 'fixed',
      left: pos.x,
      top: pos.y,
      width: 360,
      height: 520,
      zIndex: 25,
      background: 'rgba(10, 10, 18, 0.92)',
      backdropFilter: 'blur(16px)',
      WebkitBackdropFilter: 'blur(16px)',
      border: '1px solid rgba(240, 176, 96, 0.2)',
      borderRadius: 12,
      boxShadow: '0 8px 32px rgba(0,0,0,0.5)',
      // takes focus so the next Tab starts inside; the controls inside keep their own ring (S3a R4)
      outline: 'none',
      fontFamily: "'JetBrains Mono', monospace",
      color: '#e0dcd4',
      display: 'flex',
      flexDirection: 'column',
      overflow: 'hidden',
    }}>
      {/* Title bar */}
      <div
        onMouseDown={onMouseDown}
        style={{
          padding: '10px 14px',
          borderBottom: '1px solid rgba(240, 176, 96, 0.1)',
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          cursor: isDragging ? 'grabbing' : 'grab',
          userSelect: 'none',
        }}
      >
        <span style={{ fontSize: 11, fontWeight: 700, letterSpacing: 1.5, flex: 1 }}>
          SHIP'S COMPLEMENT
        </span>
        {manifest && (
          <span style={{
            background: 'rgba(240, 176, 96, 0.2)',
            color: '#f0b060',
            borderRadius: 8,
            padding: '1px 7px',
            fontSize: 9,
            fontWeight: 700,
          }}>{filtered.length}</span>
        )}
        <IconButton
          label="Close crew roster"
          onClick={close}
          style={{
            cursor: 'pointer',
            fontSize: 14,
            color: '#8888a0',
            lineHeight: 1,
          }}
        >x</IconButton>
      </div>

      {/* Filter chips */}
      <div style={{
        padding: '6px 12px',
        display: 'flex',
        flexWrap: 'wrap',
        gap: 4,
        borderBottom: '1px solid rgba(240, 176, 96, 0.06)',
      }}>
        <FilterChip label="ALL" active={!filter} onClick={() => setFilter(null)} color="#8888a0" />
        {uniqueDepts.map(d => (
          <FilterChip
            key={d}
            label={d.toUpperCase().slice(0, 4)}
            active={filter === d}
            onClick={() => setFilter(filter === d ? null : d)}
            color={deptColor(d)}
          />
        ))}
      </div>

      {/* Search */}
      <div style={{ padding: '6px 12px', borderBottom: '1px solid rgba(240, 176, 96, 0.06)' }}>
        <Field label="Find crew" description={search.workSearched ? SEARCH_HELP : SEARCH_HELP_WITHOUT_WORK}>
          {control => (
            <input
              {...control}
              type="search"
              value={query}
              onChange={e => setQuery(e.target.value)}
              style={SEARCH_STYLE}
            />
          )}
        </Field>
      </div>

      {/* Crew list */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '4px 0' }}>
        <ResourceStatus label="Crew list" state={manifestResource} onRetry={openCrewManifest} emptyText={CREW_EMPTY_TEXT} />
        <ResourceStatus label="Availability" state={presenceResource} onRetry={fetchPresence} />
        {noMatch && (
          <div role="status" style={{ padding: 20, textAlign: 'center', color: '#8888a0', fontSize: 11 }}>
            {`No crew match “${trimmedQuery}”.`}
          </div>
        )}
        {deptNames.map(dept => (
          <div key={dept}>
            <div style={{
              padding: '6px 14px 2px',
              fontSize: 9,
              fontWeight: 700,
              letterSpacing: 1.2,
              color: deptColor(dept),
              textTransform: 'uppercase',
            }}>{dept}</div>
            {departments[dept].map(entry => (
              <CrewRow
                key={entry.agentType}
                entry={entry}
                presenceState={presenceOf(presence, entry.agentId)}
                onClickProfile={() => {
                  if (entry.agentId) navigate({ kind: 'crew', agentId: entry.agentId });
                }}
              />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}

function FilterChip({ label, active, onClick, color }: {
  label: string;
  active: boolean;
  onClick: () => void;
  color: string;
}) {
  return (
    <Button
      aria-pressed={active}
      onClick={onClick}
      style={{
        padding: '2px 8px',
        fontSize: 8,
        fontWeight: 700,
        letterSpacing: 1,
        borderRadius: 4,
        cursor: 'pointer',
        userSelect: 'none',
        background: active ? `${color}33` : 'transparent',
        color: active ? color : '#666680',
        border: `1px solid ${active ? `${color}44` : 'rgba(136, 136, 160, 0.15)'}`,
      }}
    >{label}</Button>
  );
}

function CrewRow({ entry, presenceState, onClickProfile }: {
  entry: CrewManifestEntry;
  presenceState: PresenceDisplay | null;
  onClickProfile: () => void;
}) {
  const dept = entry.department || 'unassigned';
  const rankLabel = RANK_LABELS[entry.rank] || entry.rank?.toUpperCase()?.slice(0, 4) || '?';
  const rankColor = RANK_COLORS[entry.rank] || '#8888a0';

  return (
    <Button
      onClick={onClickProfile}
      disabled={!entry.agentId}
      style={{
        width: '100%',
        textAlign: 'left',
        padding: '5px 14px',
        display: 'flex',
        alignItems: 'center',
        gap: 8,
        cursor: entry.agentId ? 'pointer' : 'default',
        borderRadius: 4,
        transition: 'background 0.15s',
      }}
      onMouseEnter={e => (e.currentTarget.style.background = 'rgba(240, 176, 96, 0.06)')}
      onMouseLeave={e => (e.currentTarget.style.background = 'transparent')}
    >
      {/* Department dot */}
      <span style={{
        width: 6,
        height: 6,
        borderRadius: '50%',
        background: deptColor(dept),
        flexShrink: 0,
      }} />

      {/* Name + post */}
      <span style={{ flex: 1, minWidth: 0 }}>
        <span style={{ fontSize: 11, fontWeight: 600, color: '#e0dcd4', display: 'flex', alignItems: 'center', gap: 6 }}>
          {presenceState !== null && <PresenceDot state={presenceState} size={7} />}
          {entry.callsign}
        </span>
        <span style={{
          display: 'block',
          fontSize: 9,
          color: '#8888a0',
          overflow: 'hidden',
          textOverflow: 'ellipsis',
          whiteSpace: 'nowrap',
        }}>{entry.post}</span>
        {!entry.agentId && <span style={{ display: 'block', fontSize: 9, color: '#8888a0' }}>Not filled</span>}
      </span>

      {/* Rank badge */}
      {entry.rank !== '' && (
        <span data-testid="crew-row-rank" style={{
          fontSize: 8,
          fontWeight: 700,
          letterSpacing: 0.8,
          color: rankColor,
          padding: '1px 5px',
          border: `1px solid ${rankColor}44`,
          borderRadius: 3,
          flexShrink: 0,
        }}>{rankLabel}</span>
      )}
    </Button>
  );
}
