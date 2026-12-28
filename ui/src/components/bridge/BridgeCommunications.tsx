import { useStore } from '../../store/useStore';
import { useEffect, useState } from 'react';
import { Button } from '../ui/Button';
import { FIELD_SELECT_STYLE } from '../ui/Field';
import { Input } from '../ui/Input';
import { ListReadLine } from '../ui/ListReadLine';
import { Select } from '../ui/Select';
import { useField } from '../ui/useField';
import {
  RANK_OPTIONS, RANK_SETTING_LABELS, failedReadNote, type RankSetting, type VesselAnswer,
} from '../../store/communicationsSettings';
import { sendWrite } from './bridgeWrites';

const NOTE_STYLE: React.CSSProperties = { margin: '6px 0', fontSize: 10, color: '#bbb', overflowWrap: 'anywhere' };

/** One minimum-rank setting (BF-1123, #2034 F39). While a change runs the select shows the rank chosen last; a change the
 *  vessel did not confirm says so under the row. */
function RankRow({ setting }: { setting: RankSetting }): React.JSX.Element {
  const rank = useStore(s => s.communicationsSettings[setting]);
  const { asked, note } = useStore(s => s.communicationsRankChanges[setting]);
  const changeRank = useStore(s => s.updateCommunicationsSettings);
  const field = useField({ hasDescription: false, hasError: false });
  return (
    <>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <span id={field.labelId} style={{ fontSize: 11, color: '#c0bab0' }}>{RANK_SETTING_LABELS[setting]}</span>
        <Select {...field.controlProps}
          value={asked ?? rank}
          aria-busy={asked !== null || undefined}
          onChange={e => changeRank(setting, e.target.value)}
          style={{ ...FIELD_SELECT_STYLE, cursor: asked !== null ? 'progress' : undefined }}
        >
          {RANK_OPTIONS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
      </div>
      {note && <div role="status" data-testid={`comms-${setting}-status`} style={NOTE_STYLE}>{note}</div>}
    </>
  );
}

/** What the last search gave: the vessel's rows, or why there are none to show. */
interface SearchOutcome {
  results: any[];
  note: string | null;
}

const NO_SEARCH: SearchOutcome = { results: [], note: null };

/** BF-1123 (#2034 F43): the outcome of a search for `query` (`routers/wardroom.py:218-241` answers `{ results, count }`). */
function searchOutcome(answer: VesselAnswer, query: string): SearchOutcome {
  if (!answer.ok) return { results: [], note: failedReadNote(answer, `the search for "${query}"`) };
  const results = (answer.body as { results?: unknown } | null)?.results;
  if (!Array.isArray(results)) return { results: [], note: `The vessel's answer to the search for "${query}" could not be read.` };
  return { results, note: results.length === 0 ? `The vessel's search found nothing for "${query}".` : null };
}

/** AD-485: Communications admin panel in Bridge System area */
export function BridgeCommunications() {
  const readNote = useStore(s => s.communicationsReadNote);
  const refreshSettings = useStore(s => s.refreshCommunicationsSettings);
  const dmChannels = useStore(s => s.wardRoomDmChannels);
  const refreshDms = useStore(s => s.refreshWardRoomDmChannels);
  const dmRead = useStore(s => s.wardRoomDmRead);

  const [searchQuery, setSearchQuery] = useState('');
  const [found, setFound] = useState<SearchOutcome>(NO_SEARCH);
  const [searching, setSearching] = useState(false);

  const search = useField({ hasDescription: false, hasError: false });

  useEffect(() => { refreshSettings(); refreshDms(); }, [refreshSettings, refreshDms]);

  const handleSearch = async () => {
    if (searching || !searchQuery.trim()) return;
    // `encodeURIComponent` throws on an unpaired surrogate, so U+FFFD takes its place.
    const query = searchQuery.replace(/\p{Surrogate}/gu, '\ufffd');
    const url = `/api/wardroom/dms/archive?q=${encodeURIComponent(query)}`;
    setSearching(true);
    setFound(NO_SEARCH);
    setFound(searchOutcome(await sendWrite(url, {}), query));
    setSearching(false);
  };

  const sectionStyle = {
    marginBottom: 16,
    padding: '12px',
    background: 'rgba(255,255,255,0.02)',
    borderRadius: 6,
    border: '1px solid rgba(255,255,255,0.04)',
  };

  const labelStyle = {
    fontSize: 10, letterSpacing: 1, fontWeight: 700 as const,
    color: '#8888a0', textTransform: 'uppercase' as const,
    marginBottom: 8, display: 'block' as const,
  };

  return (
    <div style={{ padding: '8px 0' }}>
      {readNote && <div role="status" data-testid="comms-settings-status" style={NOTE_STYLE}>{readNote}</div>}

      {/* DM Settings */}
      <div style={sectionStyle}>
        <span style={labelStyle}>DM Settings</span>
        <RankRow setting="dm_min_rank" />
      </div>

      {/* AD-526a: Recreation Settings */}
      <div style={sectionStyle}>
        <span style={labelStyle}>Recreation Settings</span>
        <RankRow setting="recreation_min_rank" />
      </div>

      {/* Message History Search */}
      <div style={sectionStyle}>
        <span id={search.labelId} style={labelStyle}>Message History Search</span>
        <div style={{ display: 'flex', gap: 6 }}>
          <Input {...search.controlProps}
            type="text"
            placeholder="Search DM messages..."
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleSearch()}
            style={{
              flex: 1, background: 'rgba(255,255,255,0.06)',
              border: '1px solid rgba(255,255,255,0.1)', borderRadius: 4,
              padding: '4px 8px', color: '#e0dcd4', fontSize: 11,
              fontFamily: "'JetBrains Mono', monospace",
            }}
          />
          <Button
            onClick={handleSearch}
            pending={searching}
            style={{
              background: 'rgba(240,176,96,0.15)', border: '1px solid rgba(240,176,96,0.3)',
              borderRadius: 4, padding: '4px 10px', color: '#f0b060', fontSize: 10,
              cursor: 'pointer', fontFamily: "'JetBrains Mono', monospace",
            }}
          >
            {searching ? '...' : 'Search'}
          </Button>
        </div>
        {found.note && <div role="status" data-testid="comms-search-status" style={NOTE_STYLE}>{found.note}</div>}
        {found.results.length > 0 && (
          <div style={{ marginTop: 8, maxHeight: 200, overflowY: 'auto' }}>
            {found.results.map((r, i) => (
              <div key={i} style={{
                padding: '6px 8px', borderBottom: '1px solid rgba(255,255,255,0.04)',
                fontSize: 11,
              }}>
                <div style={{ color: '#6a6a7a', fontSize: 10 }}>{r.channel}</div>
                <div style={{ color: '#c0bab0' }}>
                  {(r.thread?.title || '').slice(0, 80)}
                </div>
                <div style={{ color: '#8888a0', fontSize: 10 }}>
                  {(r.thread?.body || '').slice(0, 120)}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* DM Activity Summary */}
      <div style={sectionStyle}>
        <span style={labelStyle}>DM Channels{dmRead.data !== null && ` (${dmChannels.length})`}</span>
        {/* BF-1151 (#2034 F321): a list that could not be read says so. */}
        <ListReadLine label="DM channels" read={dmRead} onRetry={refreshDms} />
        {dmRead.status === 'empty' && <div style={{ color: '#6a6a7a', fontSize: 11 }}>No DM activity yet.</div>}
        {dmChannels.length > 0 && (
          <div style={{ maxHeight: 150, overflowY: 'auto' }}>
            {dmChannels.map(dm => (
              <div key={dm.channel.id} style={{
                padding: '4px 0', fontSize: 11, color: '#c0bab0',
                borderBottom: '1px solid rgba(255,255,255,0.02)',
              }}>
                {dm.channel.description || dm.channel.name}
                <span style={{ color: '#6a6a7a', marginLeft: 8, fontSize: 10 }}>
                  {dm.thread_count} msg{dm.thread_count !== 1 ? 's' : ''}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
