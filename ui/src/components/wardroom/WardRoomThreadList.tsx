import { useEffect, useState } from 'react';
import { useStore } from '../../store/useStore';
import { jsonPost } from '../../utils/crewScopeFetch';
import { ListReadLine } from '../ui/ListReadLine';
import { UnsentLine } from './UnsentLine';
import { timeAgo } from './timeAgo';
import { handBack, newThreadDraft, postOutcome } from './wardRoomRefusal';
import { ArrowUp, Comment } from '../icons/Glyphs';

export function WardRoomThreadList() {
  const threads = useStore(s => s.wardRoomThreads);
  const read = useStore(s => s.wardRoomThreadsRead);
  const readAgain = useStore(s => s.refreshWardRoomThreads);
  const activeChannel = useStore(s => s.wardRoomActiveChannel);
  const channels = useStore(s => s.wardRoomChannels);
  const selectThread = useStore(s => s.selectWardRoomThread);

  const channelName = channels.find(c => c.id === activeChannel)?.name || '';

  // BF-1143 (#2034 F277, F279): the form is its channel's draft in the store, so a half-typed thread stays with its channel.
  const owner = newThreadDraft(activeChannel ?? '');
  const draft = useStore(s => s.composerDrafts.get(owner));
  const editDraft = useStore(s => s.updateComposerDraft);
  const [composing, setComposing] = useState(false);
  const held = Boolean(draft?.title || draft?.text || draft?.error);
  // Keyed on the channel too: two channels can both hold words, and Cancel closes the form without emptying it.
  useEffect(() => { if (held) setComposing(true); }, [owner, held]);

  // The form empties at once, so a second press posts nothing. What the vessel does not take comes back to it.
  const submitThread = async () => {
    const form = useStore.getState().composerDrafts.get(owner);
    const title = (form?.title ?? '').trim();
    const body = (form?.text ?? '').trim();
    if (!title || !activeChannel) return;
    editDraft(owner, current => ({ ...current, title: '', text: '', error: null }));
    const failed = await postOutcome(() => jsonPost(`/api/wardroom/channels/${activeChannel}/threads`, {
      author_id: 'captain',
      title,
      body,
      author_callsign: 'Captain',
    }));
    const state = useStore.getState();
    // The form on screen can be another channel's by now, and it stays open while it holds words.
    const shown = state.composerDrafts.get(newThreadDraft(state.wardRoomActiveChannel ?? ''));
    if (failed !== null) handBack(owner, { title, text: body }, failed);
    else if (!shown?.title && !shown?.text) setComposing(false);
    state.refreshWardRoomThreads();
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      <div style={{
        fontSize: 13, fontWeight: 600, color: '#f0b060', padding: '8px 12px',
        borderBottom: '1px solid rgba(255,255,255,0.06)',
      }}>
        # {channelName}
      </div>

      {/* BF-1151 (#2034 F388): above the scrolled rows, so scrolling them does not move it away. */}
      <ListReadLine label="Threads" read={read} onRetry={readAgain} />
      <div style={{ flex: 1, overflowY: 'auto' }}>
        {read.status === 'empty' && (
          <div style={{ padding: 16, color: '#666680', fontSize: 12, textAlign: 'center' as const }}>
            No threads yet
          </div>
        )}
        {threads.map(t => (
          <div key={t.id} onClick={() => selectThread(t.id)} style={{
            padding: '10px 12px',
            borderBottom: '1px solid rgba(255,255,255,0.06)',
            cursor: 'pointer',
          }}>
            {t.pinned && <span style={{ color: '#f0b060', fontSize: 10, fontWeight: 700 }}>PINNED</span>}
            {t.thread_mode === 'multi_agent' && (
              <span
                data-testid={`multi-agent-badge-${t.id}`}
                title="Multi-agent thread (AD-719a)"
                style={{
                  display: 'inline-flex', alignItems: 'center', gap: 4,
                  marginLeft: 6,
                  color: '#f0b060', fontSize: 10, fontWeight: 700,
                }}
              >
                {/* Two-circle bridge glyph — stroke-based, no emoji. */}
                <svg width="10" height="10" viewBox="0 0 16 16" fill="none" stroke="currentColor"
                     strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="4" cy="8" r="2" />
                  <circle cx="12" cy="8" r="2" />
                  <path d="M6 8h4" />
                </svg>
                MULTI
              </span>
            )}
            <div style={{ fontSize: 14, color: '#e0dcd4', fontWeight: 500 }}>
              {t.title}
            </div>
            <div style={{ fontSize: 11, color: '#8888a0', marginTop: 4 }}>
              by {t.author_callsign || 'unknown'} · {timeAgo(t.last_activity)}
            </div>
            <div style={{ fontSize: 11, color: '#666680', marginTop: 4, display: 'flex', gap: 12 }}>
              <span><ArrowUp size={10} /> {t.net_score}</span>
              <span><Comment size={10} /> {t.reply_count}</span>
            </div>
          </div>
        ))}
      </div>

      <div style={{ borderTop: '1px solid rgba(255,255,255,0.06)', padding: '8px 12px' }}>
        {draft?.error && (
          <div style={{ marginBottom: 6 }}><UnsentLine text={draft.error} testId="wardroom-new-thread-line" /></div>
        )}
        {!composing ? (
          <div onClick={() => setComposing(true)} style={{
            padding: '8px 12px',
            background: 'rgba(255,255,255,0.04)',
            border: '1px solid rgba(255,255,255,0.08)',
            borderRadius: 6,
            cursor: 'pointer',
            color: '#8888a0',
            fontSize: 12,
          }}>New Thread...</div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <input
              value={draft?.title ?? ''}
              onChange={e => { const title = e.target.value; editDraft(owner, current => ({ ...current, title })); }}
              placeholder="Thread title"
              autoFocus
              style={{
                background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)',
                borderRadius: 4, padding: '6px 8px', color: '#e0dcd4', fontSize: 13,
                fontFamily: "'Inter', sans-serif", outline: 'none',
              }}
            />
            <textarea
              value={draft?.text ?? ''}
              onChange={e => { const text = e.target.value; editDraft(owner, current => ({ ...current, text })); }}
              placeholder="Body (optional)"
              rows={3}
              style={{
                background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.08)',
                borderRadius: 4, padding: '6px 8px', color: '#e0dcd4', fontSize: 12,
                fontFamily: "'Inter', sans-serif", outline: 'none', resize: 'none',
              }}
            />
            <div style={{ display: 'flex', gap: 6, justifyContent: 'flex-end' }}>
              <button onClick={() => setComposing(false)} style={{
                background: 'transparent', border: '1px solid rgba(255,255,255,0.1)',
                borderRadius: 4, color: '#8888a0', fontSize: 11, cursor: 'pointer', padding: '4px 10px',
                fontFamily: "'JetBrains Mono', monospace",
              }}>Cancel</button>
              <button onClick={submitThread} style={{
                background: 'rgba(240,176,96,0.15)', border: '1px solid rgba(240,176,96,0.3)',
                borderRadius: 4, color: '#f0b060', fontSize: 11, cursor: 'pointer', padding: '4px 10px',
                fontFamily: "'JetBrains Mono', monospace",
              }}>Post</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
